"""Piloto real rastreado até a revisão humana, sem aprovação automática."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, trace

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier, Scope
from mapa_fornecedores.evaluation.coordination import assess_coordination
from mapa_fornecedores.presentation.export import export
from mapa_fornecedores.runtime import run_next, submit
from mapa_fornecedores.settings import Settings

load_config()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, default=Path("entregaveis/piloto-integrado"))
parser.add_argument("--include-public-sources", action="store_true")
parser.add_argument("--enrich-limit", type=int, default=3)
args = parser.parse_args()
settings = Settings(mode="integrated")
client = Client()
thread = "real-pilot-" + datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
scope = Scope(years=[2024, 2025], deputy_id=204534, limit=5, enrich_limit=args.enrich_limit)
instruction = (
    "Mapeie os cinco maiores fornecedores deste deputado em 2024 e 2025. "
    f"Para os {scope.enrich_limit} primeiros consulte cadastro, sanções e documentos da cota. "
    "Mostre evolução anual, categorias e pagamentos de outros deputados, com fontes e limitações. "
    "Formule perguntas de aprofundamento sem presumir irregularidade."
)
if args.include_public_sources:
    instruction += (
        " Consulte também autos de infração do Ibama e do ICMBio e dívida ativa da União na PGFN "
        "para os fornecedores enriquecidos. Mostre fontes, datas, situações e cobertura, "
        "sem tratar registros como condenação definitiva ou irregularidade na despesa parlamentar."
    )
submit(settings, thread, instruction, scope, request_id=thread)
start = perf_counter()
events = []
record = {"thread": thread, "mode": "integrated", "scope": scope.model_dump(), "instruction": instruction}
try:
    with trace(
        "mapa-integrated-pilot",
        inputs={"instruction": instruction, "scope": scope.model_dump()},
        tags=["integrated-pilot", "real-data", "human-decision-pending"],
        client=client,
    ) as root:
        record["trace_id"] = str(root.id)
        result = run_next(
            settings,
            thread,
            on_event=lambda event: (events.extend(event), print({"step": list(event)}, flush=True)),
        )
        record["status"] = result["status"]
        values = result.get("result", {})
        record["verdict"] = values.get("verdict")
        record["semantic_verdict"] = values.get("semantic_verdict")
        record["error"] = values.get("error")
        record["consensus"] = values.get("consensus")
        store = Store(settings.database)
        record["coordination_audit"] = assess_coordination(
            values, scope, store.evidence(values.get("evidence_ids", []))
        )
        record["research_status"] = {
            doc: {name: item[name]["status"] for name in ["company", "sanctions", "documents"]}
            for doc, item in (values.get("research") or {}).items()
        }
        if values.get("dossier"):
            dossier = Dossier.model_validate(values["dossier"])
            record["dossier_hash"] = dossier.content_hash()
            record["profiles"] = len(dossier.profiles)
            export(dossier, args.output)
        root.add_outputs(
            {
                "status": result["status"],
                "verdict": record["verdict"],
                "coordination_audit": record["coordination_audit"],
            }
        )
    record["trace_url"] = client.get_run_url(run=root)
except Exception as exc:
    record["status"] = "error"
    record["error_type"] = type(exc).__name__
finally:
    record["elapsed_seconds"] = perf_counter() - start
    record["events"] = events
    record["human_decision_recorded"] = False
    record["deployment"] = "integrated_local_not_production"
    args.output.mkdir(exist_ok=True, parents=True)
    (args.output / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    wait_for_all_tracers()
    client.flush()
print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if record["status"] != "awaiting_review":
    raise SystemExit(1)
