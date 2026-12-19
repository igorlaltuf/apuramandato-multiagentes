"""Importa exportações oficiais; --cnpj restringe a cobertura sem inventar ausência fora dela."""

import argparse
import json
from pathlib import Path

from mapa_fornecedores.adapters.public_sources import DATASETS, PublicSources
from mapa_fornecedores.settings import Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=DATASETS)
    parser.add_argument("file", type=Path)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--reference-date")
    parser.add_argument("--reference-label", default="")
    parser.add_argument("--encoding", help="Padrão: cp1252 para PGFN, utf-8-sig para CSV ambiental")
    parser.add_argument("--cnpj", action="append")
    args = parser.parse_args()
    settings = Settings(mode="integrated")
    sources = PublicSources(settings.public_sources)
    try:
        result = sources.ingest(
            args.file,
            args.dataset,
            source_url=args.source_url,
            reference_date=args.reference_date,
            reference_label=args.reference_label,
            cnpjs=args.cnpj,
            encoding=args.encoding,
        )
    except Exception as exc:
        sources.failure(args.dataset, f"Importação falhou: {type(exc).__name__}")
        raise
    output = Path("entregaveis/fontes-publicas")
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{args.dataset}-manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
