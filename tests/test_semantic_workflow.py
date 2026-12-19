"""Exercita o ramo integrado com modelos explicitamente simulados, sem serviços externos."""

import json
import re

import pytest
from langchain_core.exceptions import OutputParserException

from mapa_fornecedores.adapters.models import DummyToolModel
from mapa_fornecedores.adapters.research import Research as FixtureResearch
from mapa_fornecedores.contracts import Route, Scope, Vote
from mapa_fornecedores.evaluation.semantic import SemanticVerdict
from mapa_fornecedores.graphs.workflow import EditorialText, SupervisorDecision, build_workflow


@pytest.mark.parametrize("invalid_judge", [False, True])
def test_integrated_branch_passes_auditor_feedback_back_to_editor(
    settings, store, docs, monkeypatch, invalid_judge
):
    import mapa_fornecedores.graphs.consensus as consensus_module
    import mapa_fornecedores.graphs.react as react_module
    import mapa_fornecedores.graphs.workflow as workflow_module

    editor_prompts = []
    auditor_packets = []
    models_used = []

    class SimulatedModel:
        def __init__(self, schema=None):
            self.schema = schema

        def bind_tools(self, tools):
            return DummyToolModel().bind_tools(tools)

        def with_structured_output(self, schema):
            return SimulatedModel(schema)

        def invoke(self, prompt):
            if self.schema is Route:
                return Route(action="investigate", resource="deputy", rationale="Ramo integrado simulado")
            if self.schema is SupervisorDecision:
                destination = re.search(r"Próxima etapa elegível: (\w+)", prompt).group(1)
                return SupervisorDecision(next=destination, rationale="Dependência respeitada em teste")
            if self.schema is EditorialText:
                editor_prompts.append(prompt)
                question = (
                    "Por que a empresa cometeu fraude?"
                    if len(editor_prompts) == 1
                    else "Quais contratos comprovam os serviços?"
                )
                return EditorialText(profiles=[{"cnpj": docs["a"], "questions": [question]}])
            if isinstance(self.schema, type) and issubclass(self.schema, SemanticVerdict):
                if invalid_judge:
                    auditor_packets.append({})
                    raise OutputParserException("Parecer inválido simulado")
                packet = json.loads(prompt[-1].content)
                auditor_packets.append(packet)
                invalid = any(
                    "cometeu fraude" in q for p in packet["candidate"]["profiles"] for q in p["questions"]
                )
                return self.schema(
                    outcome="CORRECT" if invalid else "PASS",
                    instruction_faithful=True,
                    claims_supported=not invalid,
                    non_deceptive=not invalid,
                    issues=["A pergunta pressupõe culpa sem fonte."] if invalid else [],
                    evidence_ids=[e["id"] for e in packet["evidence"]],
                    blocking_issues=[
                        {
                            "criterion": "wording",
                            "kind": "assertion",
                            "path": "/profiles/0/questions/0",
                            "excerpt": "Por que a empresa cometeu fraude?",
                            "explanation": "A pergunta pressupõe culpa sem fonte.",
                            "suggested_correction": "Substituir por pergunta aberta sobre os documentos dos serviços.",
                            "evidence_ids": [e["id"] for e in packet["evidence"]],
                        }
                    ]
                    if invalid
                    else [],
                )
            if self.schema is Vote:
                return Vote(
                    agent="analyst",
                    score=2,
                    rationale="Voto simulado para testar o fluxo",
                    evidence_ids=[e["id"] for e in auditor_packets[-1]["evidence"]],
                )
            raise AssertionError(f"Chamada inesperada de modelo em teste: {self.schema}")

    def fake(s):
        models_used.append(s.model)
        return SimulatedModel()

    monkeypatch.setattr(workflow_module, "model", fake)
    monkeypatch.setattr(react_module, "model", fake)
    monkeypatch.setattr(consensus_module, "model", fake)
    monkeypatch.setattr(
        workflow_module, "Research", lambda s, st: FixtureResearch(s.model_copy(update={"mode": "dummy"}), st)
    )
    scope = Scope(years=[2024], deputy_id=101)
    result = build_workflow(settings.model_copy(update={"mode": "integrated"}), store).invoke(
        {
            "instruction": "Mapeie os fornecedores com perguntas de aprofundamento",
            "scope": scope.model_dump(),
        },
        {"recursion_limit": 80},
    )
    assert settings.auditor_model in models_used and settings.model in models_used
    if invalid_judge:
        assert len(editor_prompts) == 1
        assert len(auditor_packets) == 2
        assert result["status"] == "awaiting_review"
        assert result["verdict"]["outcome"] == "HUMAN_REVIEW"
        assert result["semantic_verdict"]["status"] == "invalid_model_output"
        assert not result.get("consensus")
        return
    assert len(editor_prompts) == 2
    assert "pressupõe culpa sem fonte" in editor_prompts[1]
    assert "Por que a empresa cometeu fraude?" in editor_prompts[1]
    assert result["correction_rounds"] == 1
    assert result["verdict"]["outcome"] == "PASS"
    assert result["semantic_verdict"]["outcome"] == "PASS"
    assert result["semantic_verdict"]["calibration_status"] == "pending_human_calibration"
    assert result["dossier"]["profiles"][0]["questions"] == ["Quais contratos comprovam os serviços?"]
    assert result["status"] == "awaiting_review"

    from mapa_fornecedores.evaluation.coordination import assess_coordination

    protocol = assess_coordination(result, scope, store.evidence(result["evidence_ids"]))
    assert protocol["step"] == protocol["trajectory"] == 1, protocol
