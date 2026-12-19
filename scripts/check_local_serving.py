"""Aceitação HTTP real do serviço local, sem aprovar dossiê em nome de uma pessoa."""

import argparse
import json
import subprocess
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from langsmith import Client

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.contracts import Dossier, now
from mapa_fornecedores.presentation.export import export


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("entregaveis/langserve-local"))
    parser.add_argument("--restart", action="store_true")
    parser.add_argument(
        "--existing-thread", help="Retoma conferência de uma coleta HTTP já registrada, sem repetir modelos"
    )
    args = parser.parse_args()
    load_config()
    values = dotenv_values(Path.home() / ".config/mapa-fornecedores/serve.env")
    headers = {"Authorization": "Bearer " + values["MAPA_SERVE_TOKEN"]}
    base = "http://127.0.0.1:8123"
    args.output.mkdir(parents=True, exist_ok=True)
    thread = args.existing_thread or "serving-local-" + uuid4().hex[:12]
    scope = {"years": [2024], "deputy_id": 62881, "limit": 2, "enrich_limit": 2}
    record = {
        "environment": "local_single_operator",
        "serving": "langserve",
        "subscription_purchased": False,
        "production_claim": False,
        "thread_id": thread,
        "checked_at": now(),
        "scope": scope,
        "human_approval_generated": False,
        "existing_execution_reused": bool(args.existing_thread),
    }
    started = perf_counter()
    with httpx.Client(base_url=base, timeout=240) as client:
        record["health"] = client.get("/healthz").json()
        assert record["health"]["mode"] == "integrated"
        assert client.get("/threads/" + thread).status_code == 401
        assert client.post("/investigate/invoke", json={}).status_code == 401
        record["unauthenticated_rejected"] = True
        schema = client.get("/investigate/input_schema", headers=headers)
        schema.raise_for_status()
        record["input_schema_available"] = "scope" in schema.json()["properties"]
        body = {
            "input": {
                "thread_id": thread,
                "request_id": thread,
                "scope": scope,
                "instruction": "Apure os dois maiores fornecedores de Danilo Forte, ID 62881, em 2024. "
                "Mostre pagamentos, categorias, outros deputados, fontes e limitações. "
                "Consulte cadastro, sanções, normas, Ibama, ICMBio e PGFN, sem presumir irregularidade.",
            }
        }
        if args.existing_thread:
            events = json.loads((args.output / "events.json").read_text())
            assert all(e.get("thread_id", thread) == thread for e in events)
        else:
            events = []
            with client.stream("POST", "/investigate/stream", headers=headers, json=body) as stream:
                stream.raise_for_status()
                for line in stream.iter_lines():
                    if line.startswith("data: {"):
                        events.append(json.loads(line[6:]))
        result = next(e for e in reversed(events) if e.get("dossier"))
        assert result["status"] == "awaiting_review", result["status"]
        assert result["verdict"]["outcome"] == "PASS"
        record.update(
            status=result["status"],
            nodes=[e["node"] for e in events if e.get("node")],
            dossier_hash=result["dossier_hash"],
            verdict=result["verdict"],
            semantic_verdict=result["semantic_verdict"],
        )
        assert {"analyst", "researcher", "editor", "auditor"}.issubset(record["nodes"])
        export(Dossier.model_validate(result["dossier"]), args.output)
        (args.output / "events.json").write_text(json.dumps(events, ensure_ascii=False, indent=2))
        invalid = client.post(
            f"/threads/{thread}/decision",
            headers=headers,
            json={
                "action": "approve",
                "reviewer": "Teste automático de bloqueio; não é aprovação humana",
                "dossier_hash": "invalid-version",
            },
        )
        assert invalid.status_code == 409
        record["stale_decision_rejected"] = True
        if args.restart:
            subprocess.run(["systemctl", "--user", "restart", "mapa-langserve.service"], check=True)
            # systemd startup is asynchronous; bounded readiness polling without hiding errors.
            import time

            for _ in range(40):
                try:
                    check = client.get("/healthz")
                    if check.status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.25)
            restored = client.get("/threads/" + thread, headers=headers)
            restored.raise_for_status()
            assert restored.json()["dossier_hash"] == result["dossier_hash"]
            assert restored.json()["next"] == ["human"]
            record["process_restart_preserved_checkpoint"] = True
        # Read the previously approved dossier; do not submit a second approval.
        previous = client.get("/requests/real-pilot-20261217-180511", headers=headers)
        previous.raise_for_status()
        assert previous.json()["status"] == "approved"
        assert (
            previous.json()["dossier_hash"]
            == "9c9574d44e1901acc8c7c0cf540063b7518580d1632a809a2730ac5f8e2e227e"
        )
        record["original_approval_preserved"] = True
    tracing = Client()
    # Preserve HTTP evidence even if observability lookup is temporarily unavailable.
    (args.output / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    runs = list(
        tracing.list_runs(
            project_name="mapa-local-serving",
            filter='and(eq(name, "langserve-investigation"), has(tags, "local-serving"))',
            limit=20,
        )
    )
    runs = [run for run in runs if (run.inputs or {}).get("thread_id") == thread]
    record["trace_urls"] = [tracing.get_run_url(run=run) for run in runs]
    record["remote_trace_verified"] = bool(runs)
    assert runs and all(not run.error for run in runs), "Trace remoto ausente ou com falha"
    spans = list(tracing.list_runs(project_name="mapa-local-serving", trace_id=runs[0].trace_id, limit=100))
    record["trace_span_counts"] = {
        kind: sum(span.run_type == kind for span in spans) for kind in ["chain", "llm", "tool"]
    }
    record["trace_spans_observed_limit"] = 100
    record["trace_counts_exhaustive"] = len(spans) < 100
    assert record["trace_span_counts"]["llm"] > 0 and record["trace_span_counts"]["tool"] > 0
    record["elapsed_seconds"] = perf_counter() - started
    (args.output / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print(
        {
            k: record[k]
            for k in ["environment", "status", "remote_trace_verified", "original_approval_preserved"]
        }
    )


if __name__ == "__main__":
    main()
