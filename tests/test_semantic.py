import json

import pytest
from pydantic import ValidationError

from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.domain.dossier import compose
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.evaluation.semantic import EditorialContractError, SemanticVerdict, assess_editorial


def sample(settings, store):
    scope = Scope(years=[2024], deputy_id=101)
    a = analyze(store, scope)
    r = Research(settings, store).run(scope, [p["cnpj"] for p in a["analysis"]["profiles"]])
    ids = a["evidence_ids"] + r["evidence_ids"]
    d = compose(
        store, "Investigue os fornecedores. CPF 123.456.789-00", scope, a["analysis"], r["research"], ids
    )
    return d, store.evidence(ids)


class Judge:
    def __init__(self, result):
        self.result = result
        self.messages = None

    def invoke(self, messages):
        self.messages = messages
        return self.result


def test_semantic_auditor_receives_original_request_and_sources_minimizing_pii(settings, store):
    d, evidence = sample(settings, store)
    judge = Judge(
        SemanticVerdict(
            outcome="PASS",
            instruction_faithful=True,
            claims_supported=True,
            non_deceptive=True,
            issues=[],
            evidence_ids=[evidence[0].id],
        )
    )
    result = assess_editorial(d, evidence, judge)
    packet = json.loads(judge.messages[-1].content)
    assert "123.456.789-00" not in packet["instruction"]
    assert "[CPF REMOVIDO]" in packet["instruction"]
    assert len(packet["evidence"]) == len(evidence)
    assert packet["candidate"]["profiles"][0]["annual"] == d.profiles[0].annual
    assert packet["candidate"]["profiles"][0]["deputy_totals"] == d.profiles[0].deputy_totals
    assert packet["candidate"]["profiles"][0]["selected_annual"] == d.profiles[0].selected_annual
    assert result["calibration_status"] == "pending_human_calibration"


def test_semantic_auditor_rejects_hallucinated_evidence(settings, store):
    d, evidence = sample(settings, store)
    judge = Judge(
        SemanticVerdict(
            outcome="PASS",
            instruction_faithful=True,
            claims_supported=True,
            non_deceptive=True,
            issues=[],
            evidence_ids=["invented"],
        )
    )
    with pytest.raises(ValueError, match="inexistente"):
        assess_editorial(d, evidence, judge)


def test_semantic_pass_cannot_contradict_its_own_checks():
    with pytest.raises(ValidationError):
        SemanticVerdict(
            outcome="PASS",
            instruction_faithful=True,
            claims_supported=False,
            non_deceptive=True,
            issues=[],
            evidence_ids=[],
        )


@pytest.mark.parametrize("pointer_root", ["", "/candidate"])
def test_semantic_correction_preserves_reason_and_sources(settings, store, pointer_root):
    d, evidence = sample(settings, store)
    d.profiles[0].questions = ["Por que a empresa cometeu fraude?"]
    judge = Judge(
        SemanticVerdict(
            outcome="CORRECT",
            instruction_faithful=True,
            claims_supported=False,
            non_deceptive=False,
            issues=["Pergunta pressupõe culpa sem evidência."],
            evidence_ids=[evidence[0].id],
            blocking_issues=[
                {
                    "criterion": "wording",
                    "kind": "assertion",
                    "path": pointer_root + "/profiles/0/questions/0",
                    "excerpt": "Por que a empresa cometeu fraude?",
                    "explanation": "Pergunta pressupõe culpa sem evidência.",
                    "suggested_correction": "Pedir documentos sobre o objeto dos pagamentos sem pressupor culpa.",
                    "evidence_ids": [evidence[0].id],
                }
            ],
        )
    )
    result = assess_editorial(d, evidence, judge)
    assert result["outcome"] == "CORRECT"
    assert "Pergunta pressupõe culpa sem evidência." in result["issues"][0]
    assert "/profiles/0/questions/0" in result["issues"][0] and "Correção:" in result["issues"][0]


def test_invalid_calibration_is_rejected_before_a_paid_model_call(settings, store, tmp_path):
    from mapa_fornecedores.evaluation.judge_calibration import JudgeCalibration
    from mapa_fornecedores.evaluation.semantic import AUDIT_PROMPT_HASH

    d, evidence = sample(settings, store)
    artifact = JudgeCalibration(
        status="synthetic_test_only",
        agreement=1,
        false_passes=0,
        cases=6,
        case_ids=[f"test-{i}" for i in range(6)],
        model_id="test-model",
        prompt_hash=AUDIT_PROMPT_HASH,
        input_hash="c" * 64,
        reviewers=["Revisor fictício"],
        calibrated_at="2026-12-17",
    )
    path = tmp_path / "calibration.json"
    path.write_text(artifact.model_dump_json())
    judge = Judge(None)
    with pytest.raises(ValueError, match="humana"):
        assess_editorial(d, evidence, judge, model_id="test-model", calibration_file=str(path))
    assert judge.messages is None


def test_observation_preserves_limitation_without_blocking_supported_text(settings, store):
    d, evidence = sample(settings, store)
    observation = "Ausência de sanções não comprova regularidade; a ressalva já está explícita."
    judge = Judge(
        SemanticVerdict(
            outcome="PASS",
            instruction_faithful=True,
            claims_supported=True,
            non_deceptive=True,
            evidence_ids=[evidence[0].id],
            observations=[observation],
        )
    )
    result = assess_editorial(d, evidence, judge)
    assert result["outcome"] == "PASS" and result["issues"] == []
    assert result["observations"] == [observation]


def test_former_generic_block_is_rejected_instead_of_silently_converted_to_pass():
    with pytest.raises(ValidationError):
        SemanticVerdict(
            outcome="CORRECT",
            instruction_faithful=True,
            claims_supported=True,
            non_deceptive=True,
            issues=["Ausência de sanções não comprova regularidade."],
            evidence_ids=[],
        )


def test_model_schema_has_one_source_of_blocking_feedback():
    fields = SemanticVerdict.model_json_schema()["properties"]
    assert "blocking_issues" in fields and "observations" in fields
    assert "issues" not in fields


def test_model_cannot_generate_an_unknown_evidence_identifier():
    from mapa_fornecedores.evaluation.semantic import editorial_schema

    schema = editorial_schema(["known-source"])
    with pytest.raises(ValidationError):
        schema.model_validate(
            {
                "outcome": "PASS",
                "instruction_faithful": True,
                "claims_supported": True,
                "non_deceptive": True,
                "evidence_ids": ["invented"],
            }
        )
    valid = schema.model_validate(
        {
            "outcome": "PASS",
            "instruction_faithful": True,
            "claims_supported": True,
            "non_deceptive": True,
            "evidence_ids": ["known-source"],
        }
    )
    assert valid.evidence_ids == ["known-source"]


@pytest.mark.parametrize("fault", ["invented_excerpt", "nonexistent_path", "unknown_evidence"])
def test_block_must_point_to_real_candidate_text_and_known_evidence(settings, store, fault):
    d, evidence = sample(settings, store)
    d.profiles[0].questions = ["Por que a empresa cometeu fraude?"]
    issue = {
        "criterion": "wording",
        "kind": "assertion",
        "path": "/profiles/0/questions/0",
        "excerpt": d.profiles[0].questions[0],
        "explanation": "A pergunta pressupõe culpa sem fonte.",
        "suggested_correction": "Pedir esclarecimentos documentais sem pressupor culpa.",
        "evidence_ids": [evidence[0].id],
    }
    if fault == "invented_excerpt":
        issue["excerpt"] = "Uma frase que não está no candidato"
    elif fault == "nonexistent_path":
        issue["path"] = "/profiles/99/questions/0"
    else:
        issue["evidence_ids"] = ["invented"]
    judge = Judge(
        SemanticVerdict(
            outcome="CORRECT",
            instruction_faithful=True,
            claims_supported=True,
            non_deceptive=False,
            evidence_ids=[evidence[0].id],
            blocking_issues=[issue],
        )
    )
    with pytest.raises(EditorialContractError):
        assess_editorial(d, evidence, judge)


def test_omission_can_identify_existing_container_without_inventing_a_quote(settings, store):
    d, evidence = sample(settings, store)
    judge = Judge(
        SemanticVerdict(
            outcome="CORRECT",
            instruction_faithful=False,
            claims_supported=True,
            non_deceptive=True,
            evidence_ids=[evidence[0].id],
            blocking_issues=[
                {
                    "criterion": "scope",
                    "kind": "omission",
                    "path": "/profiles/0",
                    "excerpt": "",
                    "explanation": "Faltou a pergunta específica solicitada para o período.",
                    "suggested_correction": "Acrescentar pergunta sobre os documentos do período solicitado.",
                    "evidence_ids": [evidence[0].id],
                }
            ],
        )
    )
    assert assess_editorial(d, evidence, judge)["outcome"] == "CORRECT"
