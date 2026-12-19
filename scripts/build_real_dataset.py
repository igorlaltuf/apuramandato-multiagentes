"""Prepara seis recortes reais de desenvolvimento com referência numérica independente do agregador."""

import json
from pathlib import Path

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope, now
from mapa_fornecedores.evaluation.real_reference import references
from mapa_fornecedores.settings import Settings


def main():
    settings = Settings(mode="integrated")
    store = Store(settings.database)
    with store.connect(readonly=True) as connection:
        snapshots = [
            dict(row)
            for row in connection.execute(
                "SELECT DISTINCT s.* FROM snapshots s JOIN payments p ON p.snapshot_hash=s.hash"
            )
        ]
    if not snapshots or any(s["mode"] != "integrated" for s in snapshots):
        raise ValueError("Dataset real exige snapshots integrados, sem mistura de fixtures")
    specs = [
        (
            "R01",
            "Mapeie os cinco maiores fornecedores do deputado em 2024 e 2025; pesquise cadastro, "
            "sanções, autos Ibama/ICMBio, dívida ativa PGFN e normas CEAP para os cinco. Apresente pagamentos, "
            "evolução anual, fontes, cobertura e perguntas abertas sem presumir irregularidade.",
            Scope(years=[2024, 2025], deputy_id=204534, limit=5, enrich_limit=5),
        ),
        (
            "R02",
            "Mapeie os três maiores fornecedores do deputado em 2024, com pagamentos, cadastro, "
            "sanções, fontes ambientais e PGFN, limitações e perguntas sobre os documentos.",
            Scope(years=[2024], deputy_id=204534, limit=3, enrich_limit=3),
        ),
        (
            "R03",
            "Mapeie os três maiores fornecedores do deputado em 2025 e apresente pagamentos, "
            "cadastro, sanções, fontes ambientais e PGFN, limitações e perguntas documentais.",
            Scope(years=[2025], deputy_id=204534, limit=3, enrich_limit=3),
        ),
        (
            "R04",
            "Apure os pagamentos de 2024 e 2025 ao CNPJ informado, cadastro, sanções, autos ambientais "
            "e inscrições PGFN; preserve datas e cobertura e formule perguntas sem pressupor irregularidade.",
            Scope(years=[2024, 2025], deputy_id=204534, cnpjs=["32731094000165"], limit=1, enrich_limit=1),
        ),
        (
            "R05",
            "Apure os pagamentos de 2025 ao CNPJ informado, o objeto classificado na CEAP, "
            "cadastro, sanções, autos ambientais e PGFN. Apresente fontes e perguntas abertas.",
            Scope(years=[2025], deputy_id=204534, cnpjs=["33927528000160"], limit=1, enrich_limit=1),
        ),
        (
            "R06",
            "Consulte os fornecedores do identificador parlamentar informado em 2024 e 2025. "
            "Se não houver registros no recorte, declare o resultado e a cobertura sem inventar fornecedores.",
            Scope(years=[2024, 2025], deputy_id=999999, limit=3, enrich_limit=3),
        ),
    ]
    refs = references(store, [scope for _, _, scope in specs])
    cases = [
        {
            "id": cid,
            "question": question,
            "scope": scope.model_dump(),
            "reference": ref,
            "split": "development",
            "data_mode": "integrated",
            "reference_method": "Decimal e linhas originais persistidas; sem analyze() ou SUM SQL",
            "reference_limit": "Não é auditoria independente da importação ou da veracidade da fonte.",
            "source_snapshots": [
                {k: s[k] for k in ["hash", "source", "coverage", "reference_date"]} for s in snapshots
            ],
        }
        for (cid, question, scope), ref in zip(specs, refs, strict=True)
    ]
    path = Path("entregaveis/dataset-real-desenvolvimento.json")
    path.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n")
    print({"dataset": str(path), "cases": len(cases), "created_at": now(), "human_labels": False})


if __name__ == "__main__":
    main()
