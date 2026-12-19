from copy import deepcopy

import pytest

from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.evaluation.coordination import assess_coordination
from mapa_fornecedores.runtime import run_next, submit


@pytest.fixture
def observation(settings, store):
    scope = Scope(years=[2024], deputy_id=101)
    submit(settings, "evaluation", "Mapeie fornecedores", scope)
    out = run_next(settings, "evaluation")["result"]
    return out, scope, store.evidence(out["evidence_ids"])


def test_protocol_checks_real_handoffs(observation):
    assert assess_coordination(*observation) == {
        "step": 1,
        "trajectory": 1,
        "issues": [],
        "trajectory_issues": [],
    }


def test_scope_hash_alone_cannot_hide_wrong_delegation_arguments(observation):
    out, scope, evidence = deepcopy(observation)
    event = next(e for e in out["events"] if e.get("recipient") == "researcher")
    event["payload"]["scope"]["years"] = [2025]
    result = assess_coordination(out, scope, evidence)
    assert result["step"] == 0
    assert "Argumentos de delegação fora do recorte" in result["issues"]


def test_worker_presence_does_not_prove_delegation(observation):
    out, scope, evidence = deepcopy(observation)
    out["events"] = [
        e for e in out["events"] if not (e.get("recipient") == "editor" and e.get("status") == "pending")
    ]
    assert assess_coordination(out, scope, evidence)["step"] == 0


def test_editor_must_receive_sources_before_writing(observation):
    out, scope, evidence = deepcopy(observation)
    events = out["events"]
    early = [e for e in events if e.get("sender") == "editor" or e.get("recipient") == "editor"]
    out["events"] = early + [e for e in events if e not in early]
    result = assess_coordination(out, scope, evidence)
    assert result["step"] == 1
    assert result["trajectory"] == 0
    assert result["trajectory_issues"]


def test_consensus_is_skipped_only_for_explicit_blocking_review(observation):
    out, scope, evidence = deepcopy(observation)
    out.pop("consensus", None)
    assert assess_coordination(out, scope, evidence)["trajectory"] == 0
    out["verdict"]["outcome"] = "HUMAN_REVIEW"
    out["status"] = "awaiting_review"
    assert assess_coordination(out, scope, evidence)["trajectory"] == 1
    out["error"] = "Falha de execução"
    assert assess_coordination(out, scope, evidence)["trajectory"] == 0
