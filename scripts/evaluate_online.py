"""Avaliação integrada com LangSmith; falha explícita se credenciais/serviços não funcionarem.

Exige dataset JSON de recortes reais. Não substitui modelo ou Supabase por fixtures.
"""

import argparse
import json
import os
import re
from pathlib import Path

from langsmith import Client
from langsmith.evaluation import evaluate

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier, Scope, stable_id
from mapa_fornecedores.domain.dossier import verify
from mapa_fornecedores.evaluation.coordination import assess_coordination
from mapa_fornecedores.evaluation.semantic import AUDIT_PROMPT_HASH
from mapa_fornecedores.graphs.workflow import build_workflow
from mapa_fornecedores.settings import Settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--config-file", type=Path)
    parser.add_argument("--output", type=Path, default=Path("entregaveis/avaliacao-online"))
    args = parser.parse_args()
    if args.config_file:
        os.environ["MAPA_CONFIG_FILE"] = str(args.config_file)
    load_config()
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_PROJECT"] = "mapa-fornecedores-online"
    settings = Settings(mode="integrated", data_dir=Path(os.getenv("MAPA_DATA_DIR", "data/integrated")))
    store = Store(settings.database)
    client = Client()
    # A successful read is required before recording an experiment; no mock fallback.
    list(client.list_projects(limit=1))
    cases = json.loads(args.cases.read_text())
    if not cases or any(case.get("data_mode") != "integrated" for case in cases):
        raise ValueError("Avaliação real exige casos explicitamente marcados como integrados")
    if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", case["id"]) for case in cases):
        raise ValueError("Identificador de caso inválido")
    args.output.mkdir(parents=True, exist_ok=True)
    name = "mapa-fornecedores-real-" + stable_id(cases)[:10]
    dataset = (
        client.read_dataset(dataset_name=name)
        if client.has_dataset(dataset_name=name)
        else client.create_dataset(
            dataset_name=name, description="Recortes reais e referências versionadas do Mapa de Fornecedores"
        )
    )
    existing = {e.metadata.get("case_id") for e in client.list_examples(dataset_id=dataset.id)}
    for case in cases:
        scope = Scope.model_validate(case["scope"])
        if case["id"] not in existing:
            client.create_example(
                inputs={"instruction": case["question"], "scope": scope.model_dump(), "case_id": case["id"]},
                outputs=case.get("reference", {}),
                metadata={"case_id": case["id"], "split": case.get("split", "test")},
                dataset_id=dataset.id,
            )

    def target(inputs):
        scope = Scope.model_validate(inputs["scope"])
        graph = build_workflow(settings, store)
        out = graph.invoke(
            {"instruction": inputs["instruction"], "scope": scope.model_dump()},
            {
                "recursion_limit": 80,
                "tags": ["online-evaluation"],
                "metadata": {"scope_hash": stable_id(scope.model_dump()), "mode": "integrated"},
            },
        )
        directory = args.output / "cases" / inputs["case_id"]
        directory.mkdir(parents=True, exist_ok=True)
        from mapa_fornecedores.presentation.export import export

        if out.get("dossier"):
            export(Dossier.model_validate(out["dossier"]), directory)
        (directory / "result.json").write_text(
            json.dumps({k: v for k, v in out.items() if k != "__interrupt__"}, ensure_ascii=False, indent=2)
        )
        return {k: v for k, v in out.items() if k != "__interrupt__"}

    def response_evaluator(run, example):
        output = run.outputs or {}
        if not output.get("dossier"):
            return {"key": "response_contract", "score": 0, "comment": "Dossiê não produzido"}
        d = Dossier.model_validate(output["dossier"])
        verdict = verify(
            store, d, Scope.model_validate(example.inputs["scope"]), example.inputs["instruction"]
        )
        ref = example.outputs or {}
        if ref.get("companies") is not None:
            expected = ref["companies"]
            if {p.cnpj: p.total_cents for p in d.profiles} != expected:
                return {
                    "key": "response_contract",
                    "score": 0,
                    "comment": "Divergência da referência numérica",
                }
        for field, source in [("ceap_total_cents", "analysis"), ("deputy_total_cents", "analysis")]:
            if field in ref and (output.get(source) or {}).get(field) != ref[field]:
                return {"key": "response_contract", "score": 0, "comment": f"Denominador divergente: {field}"}
        for profile in d.profiles:
            expected_profile = ref.get("profiles", {}).get(profile.cnpj, {})
            if any(getattr(profile, key) != value for key, value in expected_profile.items()):
                return {
                    "key": "response_contract",
                    "score": 0,
                    "comment": f"Detalhamento diverge da referência independente: {profile.cnpj}",
                }
        return {
            "key": "response_contract",
            "score": int(verdict.outcome == "PASS"),
            "comment": "Consistência canônica; não mede toda a qualidade semântica",
        }

    def protocol(run, example):
        out = run.outputs or {}
        return assess_coordination(
            out, Scope.model_validate(example.inputs["scope"]), store.evidence(out.get("evidence_ids", []))
        )

    def step_evaluator(run, example):
        result = protocol(run, example)
        return {"key": "step_protocol", "score": result["step"], "comment": "; ".join(result["issues"])}

    def trajectory_evaluator(run, example):
        result = protocol(run, example)
        return {
            "key": "trajectory_dependencies",
            "score": result["trajectory"],
            "comment": "; ".join(result["trajectory_issues"]),
        }

    def semantic_evaluator(run, example):
        verdict = (run.outputs or {}).get("semantic_verdict") or {}
        return {
            "key": "semantic_uncalibrated",
            "score": int(verdict.get("outcome") == "PASS"),
            "comment": "Juiz ainda depende de calibração humana; não comprova precisão semântica.",
        }

    results = evaluate(
        target,
        data=dataset.name,
        evaluators=[response_evaluator, step_evaluator, trajectory_evaluator, semantic_evaluator],
        experiment_prefix="mapa-online",
        max_concurrency=1,
        client=client,
        metadata={
            "mode": "integrated",
            "dataset_hash": stable_id(cases),
            "audit_prompt_hash": AUDIT_PROMPT_HASH,
            "auditor_model": settings.auditor_model,
            "human_labels": False,
        },
    )
    records = []
    for row in results:
        run = row["run"]
        scores = {item.key: item.score for item in row["evaluation_results"]["results"]}
        records.append(
            {
                "id": (row["example"].metadata or {}).get("case_id"),
                "run_id": str(run.id),
                "status": (run.outputs or {}).get("status"),
                "error": bool(run.error),
                "scores": scores,
                "semantic_outcome": ((run.outputs or {}).get("semantic_verdict") or {}).get("outcome"),
                "consensus_status": ((run.outputs or {}).get("consensus") or {}).get("status"),
                "trace_url": client.get_run_url(run=run),
            }
        )
    keys = {key for row in records for key in row["scores"]}
    summary = {
        key: {
            "evaluated": sum(row["scores"].get(key) is not None for row in records),
            "mean": sum(row["scores"].get(key) or 0 for row in records) / len(records),
        }
        for key in sorted(keys)
    }
    record = {
        "dataset": dataset.name,
        "experiment": results.experiment_name,
        "status": "executed",
        "cases": len(records),
        "records": records,
        "scores": summary,
        "execution_errors": sum(row["error"] for row in records),
        "audit_prompt_hash": AUDIT_PROMPT_HASH,
        "auditor_model": settings.auditor_model,
        "human_labels": False,
        "split": sorted({case.get("split", "test") for case in cases}),
        "limitation": "Juiz semântico calibrado e revisão humana são avaliações adicionais.",
    }
    (args.output / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    Path("entregaveis/avaliacao-online.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print({k: v for k, v in record.items() if k != "records"})


if __name__ == "__main__":
    main()
