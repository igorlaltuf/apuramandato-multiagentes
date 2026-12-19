"""Aplica perguntas editadas pela assistência e retoma auditoria; não aprova o dossiê."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, trace

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier
from mapa_fornecedores.domain.dossier import verify
from mapa_fornecedores.evaluation.coordination import assess_coordination
from mapa_fornecedores.presentation.export import export
from mapa_fornecedores.runtime import revise_editorial, state
from mapa_fornecedores.settings import Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edit", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reaudit-only", action="store_true")
    args = parser.parse_args()
    load_config()
    settings = Settings(mode="integrated")
    proposal = json.loads(args.edit.read_text())
    thread = proposal["source_thread"]
    before = state(settings, thread)
    original = Dossier.model_validate(before["values"]["dossier"])
    args.output.mkdir(exist_ok=True, parents=True)
    (args.output / "estado-anterior.json").write_text(json.dumps(before, ensure_ascii=False, indent=2))
    client = Client()
    started = perf_counter()
    record = {
        "thread": thread,
        "mode": "integrated",
        "actor": "assistant",
        "previous_hash": original.content_hash(),
        "human_decision_recorded": False,
        "deployment": "integrated_local_not_production",
    }
    try:
        with trace(
            "mapa-assisted-editorial-revision",
            client=client,
            inputs={"thread": thread, "previous_hash": original.content_hash(), "reason": proposal["reason"]},
            tags=["assisted-edit", "real-data", "human-decision-pending"],
        ) as root:
            record["trace_id"] = str(root.id)
            result = revise_editorial(
                settings,
                thread,
                expected_hash=original.content_hash(),
                edited_questions={} if args.reaudit_only else proposal["edited_questions"],
                reason=proposal["reason"],
                reaudit_only=args.reaudit_only,
            )
            after = state(settings, thread)
            dossier = Dossier.model_validate(after["values"]["dossier"])
            export(dossier, args.output)
            store = Store(settings.database)
            record.update(
                status=result["status"],
                revision=result["revision"],
                dossier_hash=dossier.content_hash(),
                checkpoint_next=after["next"],
                verdict=after["values"].get("verdict"),
                semantic_verdict=after["values"].get("semantic_verdict"),
                consensus=after["values"].get("consensus"),
                deterministic_verdict=verify(store, dossier, dossier.scope, dossier.instruction).model_dump(),
                coordination_audit=assess_coordination(
                    after["values"], dossier.scope, store.evidence(dossier.evidence_ids)
                ),
            )
            (args.output / "estado-depois.json").write_text(json.dumps(after, ensure_ascii=False, indent=2))
            root.add_outputs({k: record[k] for k in ["status", "verdict", "coordination_audit"]})
        record["trace_url"] = client.get_run_url(run=root)
    except Exception as exc:
        record.update(status="error", error_type=type(exc).__name__)
        raise
    finally:
        record["elapsed_seconds"] = perf_counter() - started
        (args.output / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
        wait_for_all_tracers()
        client.flush()
        print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
