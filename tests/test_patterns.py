import pytest
from langchain_core.tools import tool

from mapa_fornecedores.contracts import Vote
from mapa_fornecedores.graphs.blackboard import build_blackboard, publish
from mapa_fornecedores.graphs.consensus import aggregate
from mapa_fornecedores.graphs.plan_execute import build_plan_execute
from mapa_fornecedores.graphs.react import build_react, run_agent


def test_blackboard_new_evidence_opens_different_source():
    def registry(s):
        return {
            "facts": [publish("cadastro", {"same_name": True}, ["e1"], "registry")],
            "gaps": ["identidade"],
        }

    def identity(s):
        assert any(f["payload"].get("same_name") for f in s["facts"])
        return {"facts": [publish("identidade", {"merge": False}, ["e1"], "auditor")]}

    graph = build_blackboard({"registry": ({"cadastro"}, registry), "identity": ({"identidade"}, identity)})
    out = graph.invoke({"gaps": ["cadastro"], "facts": []})
    assert out["attempted"] == ["registry", "identity"]
    assert out["status"] == "resolved"
    out2 = graph.invoke(
        {"gaps": ["identidade"], "facts": [publish("cadastro", {"same_name": True}, ["e1"], "registry")]}
    )
    assert out2["attempted"] == ["identity"]  # topology responds to board contents


def test_weighted_consensus_cannot_ignore_missing_weights():
    votes = [
        Vote(agent="analyst", score=4, rationale="dados", evidence_ids=["e1"]),
        Vote(agent="editor", score=0, rationale="escopo", evidence_ids=["e1"]),
    ]
    assert aggregate(votes, {"analyst": 3, "editor": 1}) == (3, 4)
    with pytest.raises(ValueError):
        aggregate(votes, {"analyst": 3})


def test_react_and_plan_execute_run_actual_tools(settings):
    calls = []

    @tool
    def consult() -> dict:
        """Executa consulta de teste, sem LLM real."""
        calls.append("consult")
        return {"value": 42}

    react = build_react(settings, [consult])
    r = run_agent(react, "Consulte o valor")
    assert r["outputs"] == [{"value": 42}]
    plan = build_plan_execute(
        settings, {"analyze": lambda s: run_agent(react, s["instruction"])["outputs"][0]}
    )
    result = plan.invoke({"instruction": "Consulte o valor"})
    assert result["completed"] == ["analyze"]
    assert result["outputs"] == [{"value": 42}]
    assert result["finish_reason"] == "completed"
    assert calls == ["consult", "consult"]


def test_agenttool_contains_specialist_failure_in_v3(settings, store, monkeypatch):
    from mapa_fornecedores.adapters.research import Research
    from mapa_fornecedores.contracts import Scope
    from mapa_fornecedores.graphs.workflow import build_workflow

    def fail(*args, **kwargs):
        raise ConnectionError("Falha controlada para comparar arquiteturas")

    monkeypatch.setattr(Research, "run", fail)
    # ReAct converts tool exceptions into ToolMessage; the missing result violates the worker contract.
    initial = {
        "instruction": "Pesquise fornecedores",
        "scope": Scope(years=[2024], deputy_id=101).model_dump(),
    }
    with pytest.raises(ValueError):
        build_workflow(settings, store, version="v2").invoke(initial, {"recursion_limit": 80})
    result = build_workflow(settings, store, version="v3").invoke(initial, {"recursion_limit": 80})
    assert result["status"] == "failed"
    assert any(e.get("type") == "human_fallback" for e in result["events"])


def test_persistent_react_does_not_return_previous_turn_tools(settings):
    import sqlite3

    from langgraph.checkpoint.sqlite import SqliteSaver

    values = []

    @tool
    def consult_counter() -> dict:
        """Retorna um contador de chamadas para verificar isolamento por turno."""
        values.append(1)
        return {"counter": len(values)}

    cfg = {"configurable": {"thread_id": "history"}}
    with sqlite3.connect(settings.checkpoints, check_same_thread=False) as c:
        graph = build_react(settings, [consult_counter], checkpointer=SqliteSaver(c))
        first = run_agent(graph, "Primeira consulta", config=cfg)
        second = run_agent(graph, "Consulte de novo", config=cfg)
        assert first["outputs"] == [{"counter": 1}]
        assert second["outputs"] == [{"counter": 2}]
        assert len(second["messages"]) > len(first["messages"])


def test_context_summary_does_not_destroy_tool_artifact(settings, monkeypatch):
    from langchain_core.messages import ToolMessage

    import mapa_fornecedores.graphs.react as module
    from mapa_fornecedores.adapters.models import DummyToolModel

    observed = []

    class Spy(DummyToolModel):
        def _generate(self, messages, *args, **kwargs):
            observed.extend(len(m.content) for m in messages if isinstance(m, ToolMessage))
            return super()._generate(messages, *args, **kwargs)

    monkeypatch.setattr(module, "model", lambda s: Spy())

    @tool
    def large_artifact() -> dict:
        """Retorna um artefato grande para verificar a engenharia de contexto."""
        return {"document": "x" * 100000}

    result = run_agent(build_react(settings, [large_artifact]), "Consulte o documento")
    assert result["outputs"][0]["document"] == "x" * 100000
    assert observed and max(observed) < 6000
    assert any(isinstance(m, ToolMessage) and len(m.content) > 100000 for m in result["messages"])
