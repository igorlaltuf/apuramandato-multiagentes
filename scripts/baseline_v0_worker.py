"""Executado no Python original com o snapshot V0 como cwd; não importa o sistema novo."""

import argparse
import json
import re
from pathlib import Path
from time import perf_counter

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import HumanMessage
from langsmith import Client, trace


class Meter(BaseCallbackHandler):
    def __init__(self):
        self.calls = []

    def on_llm_end(self, response, **kwargs):
        for group in response.generations:
            for generation in group:
                value = getattr(getattr(generation, "message", None), "usage_metadata", None)
                if value:
                    self.calls.append(value)


def sanitized(value):
    return re.sub(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b", "[CPF REMOVIDO]", str(value))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    import sys

    sys.path.insert(0, str(Path.cwd()))
    from src.agent import montar_agente, trajetoria
    from src.data import construir_sqlite

    from src import config

    db = config.SQLITE_CEAP
    if not db.exists():
        for year in [2024, 2025]:
            construir_sqlite(config.DATA_DIR / f"ceap_{year}.csv", db, year)
    client = Client()
    cases = json.loads(args.cases.read_text())
    records = []
    args.output.mkdir(exist_ok=True, parents=True)
    for case in cases:
        scope = case["scope"]
        meter = Meter()
        started = perf_counter()
        record = {
            "case": case["id"],
            "version": "v0",
            "mode": "integrated",
            "model": config.MODELO_AGENTE,
            "judge_model": config.MODELO_JUIZ,
            "optional_rag": False,
            "optional_episodic_memory": False,
            "scope": scope,
            "comparison_slice": "CEAP ranking and registry/sanctions; no claim of full feature parity",
        }
        with trace(
            "baseline-v0-heldout",
            client=client,
            inputs={"question": case["question"], "scope": scope},
            tags=["v0", "frozen-baseline", "heldout-first-pass"],
        ) as root:
            try:
                agent = montar_agente(com_sql=True, com_rag=False, com_memoria_episodica=False)
                state = agent.invoke(
                    {"messages": [HumanMessage(content=case["question"])]},
                    {
                        "configurable": {"thread_id": "baseline-" + case["id"]},
                        "callbacks": [meter],
                        "recursion_limit": 40,
                    },
                )
                trajectory = trajetoria(state)
                rankings = []
                for step in trajectory:
                    if step.get("tipo") != "retorno":
                        continue
                    try:
                        payload = json.loads(step["conteudo"])
                    except (ValueError, TypeError):
                        continue
                    if isinstance(payload, dict) and payload.get("ranking"):
                        rankings.extend(payload["ranking"])
                expected = {
                    cnpj: value["selected_deputy_cents"]
                    for cnpj, value in case["reference"]["profiles"].items()
                }
                found = {
                    row["cnpj"]: row.get("valor_centavos", round(row["valor"] * 100)) for row in rankings
                }
                record.update(
                    common_ranking_passed=all(found.get(cnpj) == value for cnpj, value in expected.items())
                    and bool(expected),
                    expected_selected_deputy_cents=expected,
                    found_ranking=found,
                    final_response=sanitized(state["messages"][-1].content),
                    trajectory=[
                        {k: sanitized(v) if k == "conteudo" else v for k, v in step.items()}
                        for step in trajectory
                    ],
                    verification=state.get("verificacao"),
                    error=None,
                )
            except Exception as exc:
                record.update(
                    error=type(exc).__name__,
                    error_message=str(exc).splitlines()[0][:400],
                    common_ranking_passed=False,
                )
            record["elapsed_seconds"] = perf_counter() - started
            record["usage"] = {
                "model_calls": len(meter.calls),
                "input_tokens": sum(v.get("input_tokens", 0) for v in meter.calls),
                "output_tokens": sum(v.get("output_tokens", 0) for v in meter.calls),
                "cost": None,
            }
            root.add_outputs({k: record[k] for k in ["case", "error", "common_ranking_passed", "usage"]})
        record["trace_url"] = client.get_run_url(run=root)
        records.append(record)
        (args.output / "records.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
        print(
            {
                "case": case["id"],
                "passed": record["common_ranking_passed"],
                "calls": len(meter.calls),
                "error": record["error"],
            },
            flush=True,
        )
    (args.output / "result.json").write_text(
        json.dumps(
            {
                "version": "v0",
                "code_source": "verified frozen baseline snapshot",
                "records": records,
                "cases": len(cases),
                "common_ranking_passed": sum(r["common_ranking_passed"] for r in records),
                "limits": [
                    "Code preserved; optional RAG and episodic memory disabled for shared numerical slice.",
                    "Original raw-row amounts reused; personal document identifiers omitted without removing denominator values.",
                    "Zero model calls, if observed, are original deterministic middleware, not fabricated LLM execution.",
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
