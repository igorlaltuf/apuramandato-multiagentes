from mapa_fornecedores.contracts import Scope, SourceCheck
from mapa_fornecedores.domain.dossier import compose
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.presentation.findings import agent_findings, final_summary


def example(store):
    scope = Scope(years=[2024, 2025], deputy_id=101)
    analysis = analyze(store, scope)
    dossier = compose(store, "Mapeie fornecedores", scope, analysis["analysis"], {}, analysis["evidence_ids"])
    dossier.profiles[0].source_checks = [
        SourceCheck(
            base="pgfn", source="PGFN", status="records_found", record_count=2, reference_dates=["2026-09-30"]
        ),
        SourceCheck(base="ibama", source="Ibama", status="no_records", record_count=0),
        SourceCheck(base="icmbio", source="ICMBio", status="unavailable", reason="Fonte indisponível"),
    ]
    return dossier, {
        "dossier": dossier.model_dump(),
        "analysis": analysis["analysis"],
        "research": {},
        "status": "awaiting_review",
        "verdict": {"outcome": "PASS"},
        "semantic_verdict": {"outcome": "PASS"},
    }


def test_findings_exclude_absence_and_outages_but_preserve_coverage_details(store):
    dossier, values = example(store)
    before = dossier.model_dump_json()
    research = next(section for section in agent_findings(values) if section.agent == "researcher")
    content = " ".join(research.items)
    assert "2 inscrições em dívida ativa" in content and "2026-09-30" in content
    assert "Ibama" not in content and "ICMBio" not in content and "indisponível" not in content
    assert len(values["dossier"]["profiles"][0]["source_checks"]) == 3
    assert dossier.model_dump_json() == before


def test_summary_counts_cnpjs_and_does_not_confuse_automatic_and_human_approval(store):
    dossier, values = example(store)
    points, status = final_summary(values)
    assert str(len(dossier.profiles)) + " CNPJs mapeados" in points[0]
    assert "estrutural e semântica aprovadas" in status
    assert "humana desta versão está pendente" in status
    assert not any("sem registros" in p.lower() for p in points)


def test_summary_honors_human_approval_only_for_matching_version(store):
    dossier, values = example(store)
    dossier.status = "approved"
    values.update(
        dossier=dossier.model_dump(),
        status="approved",
        human_decision={"action": "approve", "dossier_hash": "outro-dossie"},
    )
    assert "pendente" in final_summary(values)[1]
    values["human_decision"]["dossier_hash"] = dossier.content_hash()
    assert "aprovada na revisão humana registrada" in final_summary(values)[1]


def test_blocking_audit_issues_remain_visible_and_summary_is_provisional(store):
    _, values = example(store)
    values["verdict"] = {"outcome": "CORRECT", "issues": ["Valor diverge da evidência"]}
    auditor = next(section for section in agent_findings(values) if section.agent == "auditor")
    assert any("Valor diverge" in item for item in auditor.items)
    assert "provisório" in final_summary(values)[1]
    values["semantic_verdict"] = {
        "outcome": "CORRECT",
        "issues": [{"explanation": "Pergunta pressupõe serviço comprovado"}],
    }
    auditor = next(section for section in agent_findings(values) if section.agent == "auditor")
    assert any("Pergunta pressupõe" in item for item in auditor.items)
