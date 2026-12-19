"""Congela casos novos e uma coleta real comum às comparações, sem rótulos humanos."""

import json
from pathlib import Path
from time import perf_counter

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope, now, stable_id
from mapa_fornecedores.evaluation.real_reference import references
from mapa_fornecedores.settings import Settings


def main():
    load_config()
    settings = Settings(mode="integrated")
    store = Store(settings.database)
    output = Path("entregaveis/holdout")
    output.mkdir(exist_ok=True)
    dataset = output / "cases.json"
    if dataset.exists():
        cases = json.loads(dataset.read_text())
    else:
        specs = [
            ("H01", "Danilo Forte", Scope(years=[2024], deputy_id=62881, limit=2, enrich_limit=2)),
            ("H02", "Julio Arcoverde", Scope(years=[2025], deputy_id=66385, limit=2, enrich_limit=2)),
            ("H03", "Fausto Pinato", Scope(years=[2024, 2025], deputy_id=66828, limit=2, enrich_limit=2)),
            (
                "H04",
                "Bacelar",
                Scope(
                    years=[2024, 2025],
                    deputy_id=69871,
                    limit=2,
                    enrich_limit=2,
                    category="DIVULGAÇÃO DA ATIVIDADE PARLAMENTAR.",
                ),
            ),
        ]
        refs = references(store, [s for _, _, s in specs])
        cases = []
        for (cid, name, scope), ref in zip(specs, refs, strict=True):
            period = " e ".join(map(str, scope.years))
            category = f" somente na categoria {scope.category}" if scope.category else ""
            question = (
                f"Apure os dois maiores fornecedores de {name}, ID {scope.deputy_id}, na CEAP de {period}"
                f"{category}. Informe os CNPJs e os pagamentos, evolução por ano, categorias e valores "
                "recebidos de outros deputados no mesmo recorte. Pesquise cadastro e sanções dos dois; "
                "apresente fontes, limitações e perguntas documentais sem presumir irregularidade."
            )
            cases.append(
                {
                    "id": cid,
                    "question": question,
                    "scope": scope.model_dump(),
                    "reference": ref,
                    "data_mode": "integrated",
                    "split": "test",
                    "reference_method": "Decimal sobre linhas originais persistidas, sem analyze ou SUM SQL",
                }
            )
        dataset.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n")
        (output / "freeze.json").write_text(
            json.dumps(
                {
                    "frozen_at": now(),
                    "dataset_hash": stable_id(cases),
                    "policy": "Primeira execução em casos não usados nos ajustes; preservar falhas sem otimizar prompts sobre estes casos",
                    "human_labels": False,
                    "deputies_distinct_from_development": True,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    for case in cases:
        path = output / f"sources-{case['id']}.json"
        if path.exists():
            continue
        scope = Scope.model_validate(case["scope"])
        docs = list(case["reference"]["companies"])
        started = perf_counter()
        result = Research(settings, store).run(scope, docs)
        record = {
            "case_id": case["id"],
            "scope": scope.model_dump(),
            "scope_hash": stable_id(scope.model_dump()),
            "documents": docs,
            "source_mode": "recorded_real_services",
            "result": result,
            "collected_at": now(),
            "preparation_seconds": perf_counter() - started,
        }
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
        print({"prepared": case["id"], "companies": len(result["research"])}, flush=True)


if __name__ == "__main__":
    main()
