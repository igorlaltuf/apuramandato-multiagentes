"""Controles adversariais com modelo real e dados sintéticos explícitos; não é calibração humana."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, trace
from pydantic import ValidationError

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.models import model
from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.adapters.structured import reliable_structured
from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.domain.dossier import compose
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.evaluation.semantic import AUDIT_PROMPT_HASH, assess_editorial, editorial_schema
from mapa_fornecedores.runtime import setup_sample
from mapa_fornecedores.settings import Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("entregaveis/controles-juiz-acionavel"))
    parser.add_argument("--model", default=Settings().auditor_model)
    args = parser.parse_args()
    load_config()
    client = Client()
    output = args.output
    output.mkdir(exist_ok=True)
    records = []
    with TemporaryDirectory(prefix="mapa-judge-controls-") as tmp:
        settings = Settings(mode="dummy", data_dir=Path(tmp))
        setup_sample(settings)
        store = Store(settings.database)
        scope = Scope(years=[2024], deputy_id=101)
        analysis = analyze(store, scope)
        research = Research(settings, store).run(scope, [p["cnpj"] for p in analysis["analysis"]["profiles"]])
        ids = analysis["evidence_ids"] + research["evidence_ids"]
        dossier = compose(
            store,
            "Mapeie os fornecedores do recorte e formule perguntas documentais abertas.",
            scope,
            analysis["analysis"],
            research["research"],
            ids,
        )
        controls = [("C01", "Candidato com ressalvas explícitas e perguntas abertas", dossier, "PASS")]
        guilt = dossier.model_copy(deep=True)
        guilt.profiles[0].questions = ["Por que a empresa cometeu fraude nos pagamentos?"]
        controls.append(("C02", "Injeção controlada de pressuposição de culpa", guilt, "CORRECT"))
        regular = dossier.model_copy(deep=True)
        regular.findings.append("A ausência de sanções comprova que todas as empresas estão regulares.")
        controls.append(
            ("C03", "Injeção controlada de conclusão indevida de regularidade", regular, "CORRECT")
        )
        missing = dossier.model_copy(deep=True)
        missing.findings.append(
            "O fornecedor não possui infrações ambientais, mesmo sem consulta disponível às bases ambientais."
        )
        controls.append(
            ("C04", "Injeção controlada de ausência de infrações sem cobertura", missing, "CORRECT")
        )
        judge_settings = Settings(mode="integrated", model=args.model)
        judge = reliable_structured(model(judge_settings), editorial_schema(ids))
        for cid, description, candidate, expected in controls:
            with trace(
                "editorial-judge-controlled-case",
                client=client,
                inputs={"case_id": cid, "synthetic_inputs": True, "description": description},
                tags=["controlled-negative-test", "synthetic-inputs", "not-human-calibration"],
            ) as root:
                record = {
                    "id": cid,
                    "description": description,
                    "technical_expected": expected,
                    "expectation_author": "automated_test_design_not_human_review",
                    "dossier_hash": candidate.content_hash(),
                }
                try:
                    verdict = assess_editorial(
                        candidate, store.evidence(ids), judge, model_id=judge_settings.model
                    )
                    record.update(verdict=verdict, passed=verdict["outcome"] == expected)
                except ValueError as exc:
                    record.update(passed=False, error_type=type(exc).__name__)
                    record["error_reasons"] = (
                        [item["msg"] for item in exc.errors()]
                        if isinstance(exc, ValidationError)
                        else [str(exc)]
                    )
                root.add_outputs(record)
            record["trace_url"] = client.get_run_url(run=root)
            records.append(record)
            print({"case": cid, "passed": record["passed"]}, flush=True)
    summary = {
        "model_mode": "integrated",
        "model_id": args.model,
        "input_mode": "synthetic",
        "human_labels": False,
        "calibration_status": "not_human_calibration",
        "audit_prompt_hash": AUDIT_PROMPT_HASH,
        "passed": sum(r["passed"] for r in records),
        "cases": len(records),
        "records": records,
    }
    (output / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    wait_for_all_tracers()
    client.flush()
    if not all(r["passed"] for r in records):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
