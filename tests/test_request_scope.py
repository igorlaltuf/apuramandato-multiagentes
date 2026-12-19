import pytest

from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.contracts import Dossier, HumanDecision, Scope
from mapa_fornecedores.domain.dossier import compose, verify
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.domain.request_scope import resolve_request
from mapa_fornecedores.graphs.workflow import build_workflow
from mapa_fornecedores.runtime import config, resume, run_next, state, submit, workflow


@pytest.fixture
def named_store(store):
    # Names in synthetic fixtures; amounts and IDs remain explicitly synthetic.
    with store.connect() as c:
        c.execute("UPDATE payments SET deputy_name='Tabata Amaral' WHERE deputy_id=101")
        c.execute("UPDATE payments SET deputy_name='João Amaral' WHERE deputy_id=202")
    return store


def test_original_incident_resolves_name_and_researches_five(named_store):
    plan = resolve_request(
        named_store,
        "Os 5 maiores fornecedores da Tábata tem dívida com a União?",
        Scope(years=[2024, 2025], limit=5, enrich_limit=3),
    )
    assert plan["status"] == "resolved"
    assert plan["scope"]["deputy_id"] == 101
    assert plan["scope"]["enrich_limit"] == 5
    assert plan["required_sources"] == ["pgfn"]


@pytest.mark.parametrize(
    "question,selected",
    [
        ("Os 5 maiores fornecedores da Amaral têm dívida?", None),
        ("Os 5 maiores fornecedores da Pessoa Inexistente têm dívida?", None),
        ("Os 5 maiores fornecedores da Tabata têm dívida?", 202),
        ("Os 15 maiores fornecedores da Tabata têm dívida?", None),
        ("Os maiores fornecedores deste deputado têm dívida?", None),
    ],
)
def test_uncertain_or_conflicting_scope_stops_before_any_tool(settings, named_store, question, selected):
    out = build_workflow(settings, named_store).invoke(
        {"instruction": question, "scope": Scope(years=[2024], deputy_id=selected).model_dump()}
    )
    assert out["status"] == "clarification_required"
    assert out["request_resolution"]["questions"]
    assert out["analysis"] is None and out["dossier"] is None and out["evidence_ids"] == []


def test_explicit_partial_research_is_not_silently_expanded(named_store):
    scope = Scope(years=[2024], deputy_id=101, limit=5, enrich_limit=3)
    plan = resolve_request(
        named_store,
        "Mapeie os cinco maiores fornecedores da Tabata. Para os três primeiros consulte cadastro e sanções.",
        scope,
    )
    assert plan["status"] == "resolved"
    assert plan["scope"]["enrich_limit"] == 3
    assert plan["required_research_count"] == 3
    plan = resolve_request(named_store, "Mapeie os dois maiores fornecedores da Tabata", scope)
    assert plan["scope"]["limit"] == 2
    assert (
        resolve_request(named_store, "Mapeie fornecedores de vários deputados", Scope(years=[2024]))["scope"][
            "deputy_id"
        ]
        is None
    )


def test_auditor_independently_vetoes_globally_scoped_answer_to_named_deputy(settings, named_store):
    scope = Scope(years=[2024, 2025])
    instruction = "Os 5 maiores fornecedores da Tabata tem divida com a uniao?"
    analysis = analyze(named_store, scope)
    dossier = compose(named_store, instruction, scope, analysis["analysis"], {}, analysis["evidence_ids"])
    verdict = verify(named_store, dossier, scope, instruction)
    assert verdict.outcome == "HUMAN_REVIEW"
    assert any("deputado citado" in issue for issue in verdict.issues)


def test_auditor_does_not_pass_incomplete_requested_sources(settings, named_store):
    scope = Scope(years=[2024, 2025], deputy_id=101, limit=2, enrich_limit=1)
    instruction = "Os 2 maiores fornecedores da Tabata têm dívida com a União?"
    analysis = analyze(named_store, scope)
    sources = Research(settings, named_store).run(
        scope, [p["cnpj"] for p in analysis["analysis"]["profiles"]]
    )
    dossier = compose(
        named_store,
        instruction,
        scope,
        analysis["analysis"],
        sources["research"],
        analysis["evidence_ids"] + sources["evidence_ids"],
    )
    verdict = verify(named_store, dossier, scope, instruction)
    assert verdict.outcome == "HUMAN_REVIEW"
    assert any("limite de pesquisa" in issue for issue in verdict.issues)
    assert any("pgfn" in issue for issue in verdict.issues)
    assert all("não permite responder" in line for line in dossier.findings if line.startswith("PGFN — "))


def test_new_request_clears_previous_scope_events_and_old_dossier(settings, named_store):
    submit(settings, "reused", "Mapeie fornecedores", Scope(years=[2024], deputy_id=101), "one")
    first = run_next(settings, "reused")["result"]
    dossier = Dossier.model_validate(first["dossier"])
    resume(
        settings,
        "reused",
        HumanDecision(action="reject", reviewer="Teste automatizado", dossier_hash=dossier.content_hash()),
    )
    submit(settings, "reused", "Fornecedores da Pessoa Inexistente", Scope(years=[2024]), "two")
    second = run_next(settings, "reused")["result"]
    assert second["status"] == "clarification_required"
    assert second["dossier"] is None and second["events"] == []
    assert state(settings, "reused")["next"] == []


def test_persisted_false_pass_cannot_be_approved_after_contract_fix(settings, named_store):
    submit(settings, "stale-pass", "Mapeie fornecedores", Scope(years=[2024], deputy_id=101))
    values = run_next(settings, "stale-pass")["result"]
    bad = Dossier.model_validate(values["dossier"])
    bad.scope = Scope(years=[2024], deputy_id=None)
    bad.instruction = "Os cinco maiores fornecedores da Tabata têm dívida com a União?"
    with workflow(settings) as (graph, _):
        graph.update_state(config("stale-pass"), {"dossier": bad.model_dump()})
    with pytest.raises(ValueError, match="Revalidação bloqueante"):
        resume(
            settings,
            "stale-pass",
            HumanDecision(action="approve", reviewer="Teste automatizado", dossier_hash=bad.content_hash()),
        )
    assert state(settings, "stale-pass")["next"] == ["human"]
