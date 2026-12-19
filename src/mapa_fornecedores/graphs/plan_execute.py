"""Alternativa ao ReAct: plano explícito, executor e replanejamento com término limitado."""

from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from mapa_fornecedores.adapters.models import model
from mapa_fornecedores.adapters.structured import reliable_structured
from mapa_fornecedores.settings import Settings


class Plan(BaseModel):
    steps: list[Literal["analyze", "research"]] = Field(min_length=1, max_length=2)
    rationale: str


class Replan(BaseModel):
    complete: bool
    remaining: list[Literal["analyze", "research"]] = Field(max_length=2)
    rationale: str


class PlanState(TypedDict, total=False):
    instruction: str
    plan: list[str]
    completed: list[str]
    outputs: list[dict]
    round: int
    finish_reason: str


def build_plan_execute(settings: Settings, executors: dict):
    def planner(s):
        if settings.mode == "dummy":
            steps = ["analyze", "research"] if "research" in executors else ["analyze"]
        else:
            plan = reliable_structured(model(settings), Plan).invoke(
                f"Planeje a tarefa {s['instruction']}. Etapas disponíveis: {list(executors)}. "
                "Analise antes de pesquisar quando depender do ranking."
            )
            steps = plan.steps
        if any(step not in executors for step in steps):
            raise ValueError("Plano solicita executor indisponível")
        return {"plan": steps, "completed": [], "outputs": [], "round": 0}

    def execute(s):
        step = s["plan"][0]
        out = executors[step](s)
        return {
            "plan": s["plan"][1:],
            "completed": s["completed"] + [step],
            "outputs": s["outputs"] + [out],
            "round": s["round"] + 1,
        }

    def replanner(s):
        if settings.mode == "dummy":
            return {"finish_reason": "completed" if not s["plan"] else "continue"}
        decision = reliable_structured(model(settings), Replan).invoke(
            f"Pedido: {s['instruction']}. Realizado: {s['completed']}. "
            f"Resultados: {s['outputs']}. Restante: {s['plan']}. "
            "Confirme completude ou revise as etapas; não reexecute uma etapa concluída sem necessidade."
        )
        if any(step not in executors for step in decision.remaining):
            raise ValueError("Replanejamento solicita executor indisponível")
        return {"plan": decision.remaining, "finish_reason": "completed" if decision.complete else "continue"}

    def route(s):
        if s["round"] >= 4 and s["finish_reason"] != "completed":
            return "budget"
        return END if s["finish_reason"] == "completed" else "executor" if s["plan"] else "budget"

    g = StateGraph(PlanState)
    g.add_node("planner", planner)
    g.add_node("executor", execute)
    g.add_node("replanner", replanner)
    g.add_node("budget", lambda s: {"finish_reason": "incomplete_budget"})
    g.add_edge(START, "planner")
    g.add_edge("planner", "executor")
    g.add_edge("executor", "replanner")
    g.add_conditional_edges("replanner", route, {"executor": "executor", "budget": "budget", END: END})
    g.add_edge("budget", END)
    return g.compile()
