"""Procura divergência espontânea em casos de desenvolvimento com dados reais."""

import argparse
import json
from pathlib import Path

from langsmith import Client, trace

from comparisons.metrics import UsageMeter
from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope, Vote, now, stable_id
from mapa_fornecedores.domain.dossier import compose
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.domain.priority import priority_summary
from mapa_fornecedores.graphs.consensus import aggregate, build_consensus
from mapa_fornecedores.settings import Settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--administrative-case", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("entregaveis/debate-real-valores-formatados"))
    args = parser.parse_args()
    load_config()
    settings = Settings(mode="integrated")
    store = Store(settings.database)
    output = args.output
    output.mkdir(exist_ok=True)
    approved = json.loads(Path("entregaveis/piloto-auditor-acionavel/dossier.json").read_text())
    candidates = []
    # A tiny, genuine payment provides a counterpoint to the development pilot.
    scope = Scope(years=[2025], cnpjs=["42591651222553"], limit=1, enrich_limit=1)
    analysis = analyze(store, scope)
    dossier = compose(
        store,
        "Avaliar prioridade de aprofundamento",
        scope,
        analysis["analysis"],
        {},
        analysis["evidence_ids"],
    )
    candidates.append(("D01", dossier.profiles[0].model_dump(), "CEAP 2025; cadastro ainda não enriquecido"))
    for index, profile in enumerate(approved["profiles"], 2):
        candidates.append((f"D{index:02}", profile, "Recorte e fontes do piloto de desenvolvimento aprovado"))
    if args.administrative_case:
        scope = Scope(years=[2025], cnpjs=["00530352000159"], limit=1, enrich_limit=1)
        analysis = analyze(store, scope)
        dossier = compose(
            store,
            "Avaliar prioridade de aprofundamento",
            scope,
            analysis["analysis"],
            {},
            analysis["evidence_ids"],
        )
        candidates = [
            (
                "D07",
                dossier.profiles[0].model_dump(),
                "A fonte nomeia esta rubrica COMPLEMENTAÇÃO DO AUXÍLIO-MORADIA; "
                "saldo negativo preservado. Verificar natureza administrativa antes de tratar como fornecedor.",
            )
        ]
    records = []
    client = Client()
    for cid, profile, provenance in candidates:
        summary = {
            **priority_summary([profile], profile["evidence_ids"]),
            "scope_note": provenance,
            "editorial_brief": (
                "Decidir se esta pauta merece uma semana de apuração adicional, diante de recursos limitados. "
                "Escala comum: 0=sem motivo verificável para aprofundar; 1=checagem rotineira; "
                "2=interesse moderado; 3=prioridade alta; 4=prioridade máxima. "
                "Lacuna de dados pode justificar checagem, mas não é indício de culpa. "
                "Justifique a prioridade pelo seu papel e pelos fatos; não tente produzir divergência ou unanimidade."
            ),
        }
        meter = UsageMeter()
        with trace(
            "consensus-real-development",
            client=client,
            inputs=summary,
            tags=["integrated", "development", "independent-votes"],
        ) as root:
            result = build_consensus(settings).invoke(
                {"summary": summary, "weights": {"analyst": 0.4, "researcher": 0.35, "editor": 0.25}},
                {"callbacks": [meter]},
            )
            for round_ in result["history"]:
                votes = [Vote.model_validate(v) for v in round_["votes"]]
                round_["equal_weight_mean"] = aggregate(votes, {v.agent: 1 for v in votes})[0]
            record = {
                "case_id": cid,
                "split": "development",
                "vote_mode": "integrated",
                "summary_hash": stable_id(summary),
                "summary": summary,
                "result": result,
                "usage": meter.report(),
                "created_at": now(),
            }
            root.add_outputs({"case_id": cid, "rounds": result["round"], "status": result["status"]})
        record["trace_url"] = client.get_run_url(run=root)
        records.append(record)
        (output / "records.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
        print(
            {"case": cid, "rounds": result["round"], "spreads": [r["dispersion"] for r in result["history"]]},
            flush=True,
        )
        if result["round"] > 1:
            break
    report = {
        "mode": "integrated",
        "human_calibrated": False,
        "genuine_debate_observed": any(r["result"]["round"] > 1 for r in records),
        "records": records,
        "limits": [
            "Casos de desenvolvimento escolhidos por contraste editorial; não estimam taxa de divergência.",
            "Escala explícita neste ensaio; prompt do fluxo congelado de teste não foi alterado.",
            "Pesos de design e iguais são comparados; não há pesos calibrados sem pareceres humanos.",
        ],
    }
    (output / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    client.flush()


if __name__ == "__main__":
    main()
