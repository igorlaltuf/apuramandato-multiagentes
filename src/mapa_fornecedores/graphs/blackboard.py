"""Blackboard: fontes elegíveis lêem fatos e lacunas acumuladas, sem mensagens diretas."""

from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from mapa_fornecedores.contracts import stable_id


def merge_facts(old, new):
    values = {f["id"]: f for f in old or []}
    for fact in new or []:
        if fact["id"] in values and fact != values[fact["id"]]:
            raise ValueError("Blackboard append-only: fato não pode ser sobrescrito")
        values[fact["id"]] = fact
    return list(values.values())


class BoardState(TypedDict, total=False):
    facts: Annotated[list[dict], merge_facts]
    gaps: list[str]
    attempted: list[str]
    next: str
    round: int
    status: str


def publish(kind: str, payload: dict, evidence_ids: list[str], agent: str, confidence=1.0):
    value = {
        "kind": kind,
        "payload": payload,
        "evidence_ids": sorted(evidence_ids),
        "agent": agent,
        "confidence": confidence,
    }
    return {"id": stable_id(value), **value}


def build_blackboard(sources: dict[str, tuple[set[str], object]], *, max_rounds=6):
    """Each source declares which missing fact kinds it can address.

    A source reads the entire board and can publish new gaps, enabling a different source.
    Controller selects by current gaps, not a prewritten pipeline.
    """

    def controller(s):
        facts = s.get("facts", [])
        known = {f["kind"] for f in facts if f["confidence"] >= 0.8}
        gaps = [gap for gap in s.get("gaps", []) if gap not in known]
        if not gaps:
            return {"next": END, "status": "resolved", "gaps": []}
        if s.get("round", 0) >= max_rounds:
            return {"next": END, "status": "human_review", "gaps": gaps}
        eligible = [
            name
            for name, (capabilities, _) in sources.items()
            if capabilities.intersection(gaps) and name not in s.get("attempted", [])
        ]
        if not eligible:
            return {"next": END, "status": "human_review", "gaps": gaps}
        return {"next": eligible[0], "status": "working", "gaps": gaps}

    def wrapper(name, source):
        def run(s):
            contribution = source(s)
            return {
                "facts": contribution.get("facts", []),
                "gaps": list(dict.fromkeys(s.get("gaps", []) + contribution.get("gaps", []))),
                "attempted": s.get("attempted", []) + [name],
                "round": s.get("round", 0) + 1,
            }

        return run

    g = StateGraph(BoardState)
    g.add_node("controller", controller)
    g.add_edge(START, "controller")
    for name, (_, fn) in sources.items():
        g.add_node(name, wrapper(name, fn))
        g.add_edge(name, "controller")
    g.add_conditional_edges("controller", lambda s: s["next"], {n: n for n in [*sources, END]})
    return g.compile()
