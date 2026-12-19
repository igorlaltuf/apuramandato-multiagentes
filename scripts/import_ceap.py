"""Importa arquivo CEAP local; fonte e cobertura são declarações auditáveis do operador."""

import argparse
import json
from pathlib import Path

from mapa_fornecedores.adapters.ingest import import_payments
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.settings import Settings

p = argparse.ArgumentParser()
p.add_argument("csv", type=Path)
p.add_argument("--manifest", type=Path, required=True)
a = p.parse_args()
m = json.loads(a.manifest.read_text())
settings = Settings()
print(
    import_payments(
        Store(settings.database),
        a.csv,
        mode=m["mode"],
        source=m["source"],
        coverage=m["coverage"],
        reference_date=m.get("reference_date"),
    )
)
