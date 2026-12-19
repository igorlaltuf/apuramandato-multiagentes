"""Importação transacional: centavos, chave de origem e manifesto de cobertura."""

import csv
import json
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import now, stable_id


def cents(value: str) -> int:
    try:
        number = Decimal(value.replace(",", "."))
        if not number.is_finite():
            raise ValueError("Valor monetário não finito")
        return int((number * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError("Valor monetário inválido; não substituir por zero") from exc


def import_payments(
    store: Store, path: Path, *, mode: str, source: str, coverage: dict, reference_date: str | None = None
) -> dict:
    digest = sha256(path.read_bytes()).hexdigest()
    rows = []
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for index, raw in enumerate(reader):
            year, month = int(raw["numAno"]), int(raw["numMes"])
            if not 1 <= month <= 12 or str(year) not in coverage:
                raise ValueError("Linha fora da cobertura declarada")
            # Only an authoritative key deduplicates; row position preserves identical distinct events.
            origin_key = raw.get("document_key")
            # ideDocumento identifies a receipt, not necessarily one payment event.
            # Official CSV rows remain distinct by snapshot + row position.
            key = stable_id([digest, "document", origin_key] if origin_key else [digest, "row", index])
            if key in seen:
                raise ValueError("Chave oficial repetida: revisar eventos antes de importar")
            seen.add(key)
            document = raw["txtCNPJCPF"].strip()
            for char in "./- ":
                document = document.replace(char, "")
            rows.append(
                (
                    key,
                    digest,
                    int(raw["ideCadastro"]) if raw["ideCadastro"] else None,
                    raw["txNomeParlamentar"],
                    document,
                    raw["txtFornecedor"],
                    year,
                    month,
                    raw["txtDescricao"],
                    cents(raw["vlrLiquido"]),
                    json.dumps(raw, ensure_ascii=False),
                )
            )
    if not rows:
        raise ValueError("Arquivo vazio; banco preservado")
    with store.connect() as c:
        exists = c.execute("SELECT hash FROM snapshots WHERE hash=?", (digest,)).fetchone()
        if exists:
            return {"hash": digest, "rows": len(rows), "unchanged": True}
        # Replace years atomically, never mix multiple snapshots for an aggregate.
        for year in coverage:
            c.execute("DELETE FROM payments WHERE year=?", (int(year),))
        c.execute(
            "INSERT INTO snapshots VALUES (?,?,?,?,?,?)",
            (digest, source, now(), reference_date, mode, json.dumps(coverage)),
        )
        c.executemany("INSERT INTO payments VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    return {"hash": digest, "rows": len(rows), "unchanged": False}
