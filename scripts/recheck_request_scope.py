"""Repete o pedido real do INC-008 com escopo original, preservando a execução incorreta."""

import json
from pathlib import Path
from uuid import uuid4

from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, trace

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier, Scope, now
from mapa_fornecedores.evaluation.coordination import assess_coordination
from mapa_fornecedores.presentation.export import export
from mapa_fornecedores.runtime import run_next, submit
from mapa_fornecedores.settings import Settings


def main():
    load_config()
    settings = Settings(mode="integrated")
    store = Store(settings.database)
    client = Client()
    original_id = "565d329e-ae31-4eff-9ab8-a97231c3d3a7"
    with store.connect(readonly=True) as connection:
        original = dict(
            connection.execute("SELECT * FROM requests WHERE request_id=?", (original_id,)).fetchone()
        )
    body = json.loads(original["body"])
    scope = Scope.model_validate(body["scope"])
    thread = "inc008-fixed-" + uuid4().hex[:12]
    output = Path("entregaveis/correcao-inc008")
    output.mkdir(exist_ok=True)
    record = {
        "created_at": now(),
        "original_request_id": original_id,
        "thread_id": thread,
        "question": body["instruction"],
        "original_scope": scope.model_dump(),
        "environment": "integrated_local",
        "human_approval_generated": False,
    }
    with trace(
        "INC-008-request-scope-fixed",
        client=client,
        inputs={"instruction": body["instruction"], "scope": scope.model_dump()},
        tags=["inc008", "real-models", "regression-development"],
    ) as root:
        submit(settings, thread, body["instruction"], scope, request_id=thread)
        result = run_next(settings, thread)
        values = result["result"]
        dossier = Dossier.model_validate(values["dossier"])
        actual = Scope.model_validate(values["scope"])
        record.update(
            status=result["status"],
            resolved_scope=actual.model_dump(),
            request_resolution=values["request_resolution"],
            verdict=values["verdict"],
            semantic_verdict=values["semantic_verdict"],
            dossier_hash=dossier.content_hash(),
            profiles=[
                {
                    "name": p.name,
                    "cnpj": p.cnpj,
                    "selected_deputy_cents": p.selected_deputy_cents,
                    "pgfn": next(c.model_dump() for c in p.source_checks if c.base == "pgfn"),
                }
                for p in dossier.profiles
            ],
            direct_answers=[f for f in dossier.findings if f.startswith("PGFN — ")],
        )
        record["coordination"] = assess_coordination(values, actual, store.evidence(dossier.evidence_ids))
        export(dossier, output)
        (output / "state.json").write_text(json.dumps(values, ensure_ascii=False, indent=2))
        root.add_outputs(
            {
                "status": result["status"],
                "scope": actual.model_dump(),
                "verdict": values["verdict"],
                "semantic_verdict": values["semantic_verdict"],
                "coordination": record["coordination"],
            }
        )
    record["trace_url"] = client.get_run_url(run=root)
    (output / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    wait_for_all_tracers()
    client.flush()
    assert scope.deputy_id is None and scope.enrich_limit == 3
    assert actual.deputy_id == 204534 and actual.limit == actual.enrich_limit == 5
    assert len(dossier.profiles) == len(record["direct_answers"]) == 5
    assert record["coordination"]["step"] == record["coordination"]["trajectory"] == 1
    assert values["verdict"]["outcome"] == values["semantic_verdict"]["outcome"] == "PASS"
    assert all(p["pgfn"]["status"] in {"records_found", "no_records"} for p in record["profiles"])
    print(
        {
            "thread": thread,
            "status": result["status"],
            "deputy_id": actual.deputy_id,
            "companies_researched": len(dossier.profiles),
            "direct_answers": len(record["direct_answers"]),
            "trace_url": record["trace_url"],
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
