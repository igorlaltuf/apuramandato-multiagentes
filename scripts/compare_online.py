"""Compara fatias de frameworks/raciocínio/versões em casos novos com fontes reais congeladas."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, trace

from comparisons.agents_sdk.component import langgraph_component, sdk_component
from comparisons.metrics import UsageMeter
from comparisons.online import RecordedResearch, check_reference, reasoning, signature, workflow_version
from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier, Scope, stable_id
from mapa_fornecedores.evaluation.coordination import assess_coordination
from mapa_fornecedores.presentation.export import export
from mapa_fornecedores.settings import Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=["frameworks", "reasoning", "versions"])
    parser.add_argument("--cases", type=Path, default=Path("entregaveis/holdout/cases.json"))
    args = parser.parse_args()
    load_config()
    settings = Settings(mode="integrated")
    store = Store(settings.database)
    client = Client()
    output = Path("entregaveis") / f"comparacao-online-{args.suite}"
    output.mkdir(exist_ok=True)
    cases = json.loads(args.cases.read_text())
    variants = {
        "frameworks": ["langgraph", "openai_agents_sdk"],
        "reasoning": ["react", "plan_execute"],
        "versions": ["v2", "v3"],
    }[args.suite]
    records = []
    for case in cases:
        scope = Scope.model_validate(case["scope"])
        source = json.loads((args.cases.parent / f"sources-{case['id']}.json").read_text())
        service = RecordedResearch(source, store)
        for variant in variants:
            meter = UsageMeter()
            started = perf_counter()
            record = {
                "case": case["id"],
                "suite": args.suite,
                "variant": variant,
                "model_mode": "integrated",
                "source_mode": source["source_mode"],
                "source_hash": stable_id(source),
                "source_preparation_seconds": source["preparation_seconds"],
                "split": case["split"],
                "scope": scope.model_dump(),
            }
            with trace(
                f"compare-{args.suite}-{variant}",
                client=client,
                inputs={"case_id": case["id"], "question": case["question"], "scope": scope.model_dump()},
                tags=["online-comparison", args.suite, variant, "heldout-first-pass"],
            ) as root:
                try:
                    if args.suite == "frameworks":
                        function = langgraph_component if variant == "langgraph" else sdk_component
                        result = function(settings, store, scope, source["documents"], meter, service)
                        record["contract_passed"] = signature(result) == signature(source["result"])
                        record["source_signature"] = signature(result)
                        record["evidence_ids"] = result["evidence_ids"]
                    else:
                        result = (
                            reasoning(settings, store, case, variant, service, meter)
                            if args.suite == "reasoning"
                            else workflow_version(settings, store, case, variant, service, meter)
                        )
                        record["reference_passed"] = check_reference(result, case["reference"])
                        record["verdict"] = result.get("verdict")
                        record["semantic_outcome"] = (result.get("semantic_verdict") or {}).get("outcome")
                        record["status"] = result.get("status", result.get("finish_reason"))
                        record["contract_passed"] = (
                            record["reference_passed"] and result["verdict"]["outcome"] == "PASS"
                        )
                        if args.suite == "versions":
                            record["coordination"] = assess_coordination(
                                result, scope, store.evidence(result.get("evidence_ids", []))
                            )
                        directory = output / f"{case['id']}-{variant}"
                        export(Dossier.model_validate(result["dossier"]), directory)
                        (directory / "state.json").write_text(
                            json.dumps(result, ensure_ascii=False, indent=2)
                        )
                    record["error"] = None
                except Exception as exc:
                    record.update(
                        contract_passed=False,
                        error=type(exc).__name__,
                        error_message=str(exc).splitlines()[0][:500],
                    )
                record["elapsed_seconds"] = perf_counter() - started
                record["usage"] = meter.report()
                root.add_outputs(record)
            record["trace_url"] = client.get_run_url(run=root)
            records.append(record)
            (output / "records.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
            print(
                {
                    "case": case["id"],
                    "variant": variant,
                    "passed": record["contract_passed"],
                    "error": record["error"],
                },
                flush=True,
            )
    summary = {
        "suite": args.suite,
        "split": "test",
        "dataset_hash": stable_id(cases),
        "mode": "integrated_models_recorded_real_sources",
        "records": records,
        "variants": {
            v: {
                "executions": sum(r["variant"] == v for r in records),
                "contract_passed": sum(r["variant"] == v and r["contract_passed"] for r in records),
                "mean_seconds": sum(r["elapsed_seconds"] for r in records if r["variant"] == v) / len(cases),
                "input_tokens": sum(r["usage"]["input_tokens"] for r in records if r["variant"] == v),
                "output_tokens": sum(r["usage"]["output_tokens"] for r in records if r["variant"] == v),
            }
            for v in variants
        },
        "limits": [
            "Uma execução por caso/variante; não estima significância estatística.",
            "Fontes reais coletadas uma vez por caso; preparo de fontes excluído da latência pareada.",
            "Tokens observados; custo monetário não inventado; qualidade humana não rotulada.",
            "Frameworks comparam componente de pesquisa; raciocínios comparam análise+pesquisa; versões comparam fluxo completo.",
        ],
    }
    (output / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    wait_for_all_tracers()
    client.flush()
    print(summary["variants"], flush=True)


if __name__ == "__main__":
    main()
