from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest

from comparisons.metrics import UsageMeter
from comparisons.online import RecordedResearch
from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.contracts import Scope, Vote, stable_id
from mapa_fornecedores.domain.priority import money, priority_summary
from mapa_fornecedores.graphs.consensus import decision_status


def test_recorded_source_rejects_scope_and_document_changes(settings, store, docs):
    scope = Scope(years=[2024], cnpjs=[docs["a"]])
    result = Research(settings, store).run(scope, [docs["a"]])
    record = {"scope_hash": stable_id(scope.model_dump()), "documents": [docs["a"]], "result": result}
    service = RecordedResearch(record, store)
    copied = service.run(scope, [docs["a"]])
    copied["research"].clear()
    assert result["research"]
    with pytest.raises(ValueError, match="outro recorte"):
        service.run(scope.model_copy(update={"years": [2025]}), [docs["a"]])
    with pytest.raises(ValueError, match="CNPJs"):
        service.run(scope, [docs["b"]])
    changed = deepcopy(record)
    changed["scope_hash"] = stable_id(scope.model_copy(update={"years": [2025]}).model_dump())
    with pytest.raises(ValueError, match="fora do recorte"):
        RecordedResearch(changed, store).run(scope.model_copy(update={"years": [2025]}), [docs["a"]])


def test_usage_deduplicates_repeated_callback_but_counts_separate_calls():
    meter = UsageMeter()
    response = SimpleNamespace(
        generations=[
            [
                SimpleNamespace(
                    message=SimpleNamespace(usage_metadata={"input_tokens": 100, "output_tokens": 9})
                )
            ]
        ]
    )
    run_id = uuid4()
    meter.on_llm_end(response, run_id=run_id)
    meter.on_llm_end(response, run_id=run_id)
    meter.on_llm_end(response, run_id=uuid4())
    assert meter.report()["input_tokens"] == 200
    assert meter.report()["output_tokens"] == 18
    assert meter.report()["cost"] is None


def test_priority_projection_expresses_centavos_as_brl_without_altering_source():
    profile = {
        "cnpj": "company",
        "name": "name",
        "total_cents": 12531790,
        "annual": {"2025": 12531790},
        "categories": {"category": 12531790},
        "selected_deputy_cents": 500,
        "deputy_denominator_cents": 2000,
        "deputy_totals": {"123": 500},
        "evidence_ids": ["e1"],
        "source_checks": [{"base": "ibama", "status": "not_consulted"}],
    }
    snapshot = deepcopy(profile)
    projected = priority_summary([profile], ["e1"])["profiles"][0]
    assert projected["total_ceap_brl"] == "R$ 125.317,90"
    assert projected["selected_share_of_deputy_ceap"] == "25.00%"
    assert projected["source_checks"][0]["status"] == "not_consulted"
    assert profile == snapshot
    assert money(-1) == "R$ -0,01"
    assert money(300) == "R$ 3,00"


def test_priority_boundary_triggers_real_debate_even_for_adjacent_scores():
    votes = [Vote(agent=agent, score=score, rationale="evidence-based", evidence_ids=[])
             for agent, score in [("analyst", 2), ("researcher", 3), ("editor", 2)]]
    assert decision_status(votes, 1, 1) == "debate"
    assert decision_status(votes, 1, 3) == "no_consensus"
    votes[1].score = 2
    assert decision_status(votes, 0, 1) == "consensus"
