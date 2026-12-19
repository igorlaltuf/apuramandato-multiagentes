"""Reaproveita snapshots CEIS/CNEP já publicados pelo projeto anterior, sem dados de pessoa física."""

import argparse
import json
import sqlite3
from pathlib import Path

from mapa_fornecedores.contracts import now, stable_id
from mapa_fornecedores.settings import Settings

p = argparse.ArgumentParser()
p.add_argument("database", type=Path)
a = p.parse_args()
settings = Settings(data_dir=Path("data/integrated"), mode="integrated")
with sqlite3.connect(f"file:{a.database.resolve()}?mode=ro", uri=True) as c:
    c.row_factory = sqlite3.Row
    loads = [
        dict(r)
        for r in c.execute(
            "SELECT s.*,l.sha256,l.url,l.status,l.criado_em FROM cargas_sancoes s JOIN lotes_importacao l ON l.id=s.lote_id"
        )
    ]
    if {r["cadastro"] for r in loads} != {"ceis", "cnep"} or any(r["status"] != "PUBLICADO" for r in loads):
        raise ValueError("Requer snapshots reais publicados de CEIS e CNEP; demonstração não é aceita")
    rows = []
    for row in c.execute(
        "SELECT * FROM sancoes_locais WHERE documento_valido=1 AND LENGTH(documento)=14 ORDER BY cadastro,codigo"
    ):
        r = dict(row)
        r["id"] = r["codigo"]
        r["cnpj"] = r["documento"]
        rows.append(r)
record = {
    "source": "CEIS/CNEP — Portal da Transparência/CGU; snapshots reaproveitados",
    "reference_date": min(r["data_referencia"] for r in loads),
    "loaded": ["ceis", "cnep"],
    "snapshots": loads,
    "collected_at": now(),
    "records": rows,
    "limitations": [
        "Snapshot não é histórico completo; exportação restrita a documentos de empresas válidos."
    ],
}
settings.data_dir.mkdir(parents=True, exist_ok=True)
(settings.data_dir / "sanctions.json").write_text(json.dumps(record, ensure_ascii=False))
manifest = {k: v for k, v in record.items() if k != "records"}
manifest["records"] = len(rows)
manifest["export_hash"] = stable_id(record)
Path("entregaveis/sancoes-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
print({"records": len(rows), "reference_date": record["reference_date"], "synthetic": False})
