"""Snapshots oficiais indexados por CNPJ, com cobertura explícita e carga atômica."""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
import unicodedata
import zipfile
from contextlib import contextmanager
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from hashlib import file_digest
from pathlib import Path

from mapa_fornecedores.contracts import now, stable_id
from mapa_fornecedores.domain.guardrails import redact_pii
from mapa_fornecedores.domain.identity import normalize_cnpj

ICMBIO_PAGE = (
    "https://www.gov.br/icmbio/pt-br/dados-icmbio/dados_geoespaciais/"
    "mapa-tematico-e-dados-geoestatisticos-das-unidades-de-conservacao-federais"
)
PGFN_PAGE = (
    "https://www.gov.br/pgfn/pt-br/assuntos/divida-ativa-da-uniao/transparencia-fiscal-1/dados-abertos"
)
IBAMA_PAGE = "https://dadosabertos.ibama.gov.br/dataset/fiscalizacao-auto-de-infracao"
DATASETS = {
    "ibama": {
        "label": "Ibama — autos de infração",
        "page": IBAMA_PAGE,
        "limitation": "Auto de infração não equivale a condenação definitiva. Conferir situação e julgamento; "
        "a exportação pode não cobrir todos os sistemas e períodos do Ibama.",
    },
    "icmbio": {
        "label": "ICMBio — autos de infração",
        "page": ICMBIO_PAGE,
        "limitation": "Auto de infração não equivale a condenação definitiva. Conferir julgamento; "
        "a cobertura é a da exportação publicada pelo ICMBio.",
    },
    "pgfn_sida": {"label": "PGFN — dívida ativa SIDA", "page": PGFN_PAGE},
    "pgfn_previdenciario": {"label": "PGFN — dívida ativa previdenciária", "page": PGFN_PAGE},
}
GROUPS = {"ibama": ("ibama",), "icmbio": ("icmbio",), "pgfn": ("pgfn_sida", "pgfn_previdenciario")}
LABELS = {
    "ibama": DATASETS["ibama"]["label"],
    "icmbio": DATASETS["icmbio"]["label"],
    "pgfn": "PGFN — dívida ativa da União (SIDA e previdenciária)",
}
DEBT_LIMITATION = (
    "Inscrição em dívida ativa não demonstra irregularidade na despesa parlamentar. "
    "Conferir situação da inscrição e tipo de devedor; não somar corresponsáveis como dívidas distintas. "
    "Cobertura: SIDA e previdenciária, sem FGTS; snapshot não comprova situação histórica ou atual."
)


def key(value) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def text(value) -> str | None:
    if value is None or str(value).strip().lower() in {"", "null", "none", "nan"}:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value).strip()


def money(value) -> int | None:
    if value is not None and str(value).strip().lower() in {
        "nan",
        "inf",
        "infinity",
        "-inf",
        "+inf",
        "-infinity",
        "+infinity",
    }:
        raise ValueError("Valor não finito na fonte pública")
    value = text(value)
    if value is None:
        return None
    value = value.replace("R$", "").replace(" ", "")
    if "," in value:
        value = value.replace(".", "").replace(",", ".")
    try:
        number = Decimal(value)
        if not number.is_finite() or number < 0:
            raise ValueError("Valor não finito ou negativo na fonte pública")
        return int((number * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    except InvalidOperation as exc:
        raise ValueError("Valor monetário inválido na fonte pública") from exc


ALIASES = {
    "cnpj": ("cpf_cnpj", "num_cpf_cnpj", "cpf_cnpj_infrator", "cpf_cnpj_autuado", "cnpj"),
    "record_id": ("numero_inscricao", "num_auto_infracao", "numero_ai", "numero_auto", "vw_num_auto"),
    "name": ("nome_devedor", "nome_infrator", "nom_autuado", "nome_autuado", "autuado"),
    "date": ("data_inscricao", "dat_hora_auto_infracao", "data_auto_infracao", "data"),
    "status": ("situacao_inscricao", "des_status_formulario", "situacao", "status"),
    "status_type": ("tipo_situacao_inscricao",),
    "judgment": ("julgamento", "situacao_julgamento", "des_julgamento"),
    "description": ("descricao_infracao", "des_auto_infracao", "desc_ai", "desc_sanc"),
    "amount": ("valor_consolidado", "val_auto_infracao", "valor_mult", "valor_multa"),
    "municipality": ("municipio", "nom_municipio"),
    "uf": ("uf_devedor", "uf", "sig_uf"),
    "process": ("processo", "num_processo", "numero_processo"),
    "debtor_role": ("tipo_devedor",),
    "credit_type": ("tipo_credito", "receita_principal"),
    "sued": ("indicador_ajuizado",),
    "series": ("serie", "ser_auto_infracao"),
}


def columns(headers: list[str], dataset: str) -> dict[str, int]:
    normalized = {key(h): i for i, h in enumerate(headers)}
    mapping = {
        name: next((normalized[a] for a in aliases if a in normalized), None)
        for name, aliases in ALIASES.items()
    }
    required = ["cnpj", "record_id"]
    if dataset.startswith("pgfn"):
        required += ["amount", "status", "debtor_role"]
    missing = [name for name in required if mapping[name] is None]
    if missing:
        raise ValueError(f"Schema {dataset} incompatível: colunas ausentes {missing}")
    return {name: index for name, index in mapping.items() if index is not None}


@contextmanager
def tables(path: Path, encoding: str):
    """Itera todas as partições do ZIP, sem extração no filesystem."""
    from contextlib import ExitStack

    with ExitStack() as stack:
        if path.suffix.lower() == ".xlsx":
            from openpyxl import load_workbook

            workbook = load_workbook(path, read_only=True, data_only=True)
            stack.callback(workbook.close)
            yield ((sheet.title, iter(sheet.values)) for sheet in workbook.worksheets)
        elif zipfile.is_zipfile(path):
            archive = stack.enter_context(zipfile.ZipFile(path))
            names = sorted(n for n in archive.namelist() if n.lower().endswith(".csv"))
            if not names:
                raise ValueError("Arquivo ZIP sem partições CSV")

            def members():
                for name in names:
                    with archive.open(name) as binary, io.TextIOWrapper(binary, encoding=encoding) as stream:
                        yield name, iter(csv.reader(stream, delimiter=";", strict=True))

            yield members()
        else:
            stream = stack.enter_context(path.open(encoding=encoding, newline=""))
            sample = stream.read(16384)
            stream.seek(0)
            dialect = csv.Sniffer().sniff(sample, delimiters=";,\t")
            yield [(path.name, iter(csv.reader(stream, dialect, strict=True)))]


SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS source_snapshots(dataset TEXT PRIMARY KEY, metadata TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS source_attempts(dataset TEXT PRIMARY KEY, metadata TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS source_records(
 dataset TEXT NOT NULL, position INTEGER NOT NULL, cnpj TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(dataset,position)
);
CREATE INDEX IF NOT EXISTS source_cnpj ON source_records(dataset,cnpj);
"""


class PublicSources:
    def __init__(self, path: Path):
        self.path = Path(path)

    def connection(self):
        self.path.parent.mkdir(exist_ok=True, parents=True)
        connection = sqlite3.connect(self.path, timeout=60)
        connection.executescript(SCHEMA)
        return connection

    def failure(self, dataset: str, reason: str):
        with self.connection() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO source_attempts VALUES (?,?)",
                (
                    dataset,
                    json.dumps({"attempted_at": now(), "status": "unavailable", "reason": reason}),
                ),
            )
        connection.close()

    def ingest(
        self,
        path: Path,
        dataset: str,
        *,
        source_url: str,
        reference_date: str | None,
        reference_label: str = "",
        cnpjs: list[str] | None = None,
        encoding=None,
        synthetic=False,
    ) -> dict:
        if dataset not in DATASETS:
            raise ValueError("Base pública desconhecida")
        targets = {normalize_cnpj(c) for c in cnpjs} if cnpjs else None
        if reference_date:
            date.fromisoformat(reference_date)
        with Path(path).open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        metadata = {
            "dataset": dataset,
            "source": DATASETS[dataset]["label"],
            "source_url": source_url,
            "catalog_url": DATASETS[dataset]["page"],
            "reference_date": reference_date,
            "reference_label": reference_label,
            "collected_at": now(),
            "sha256": digest,
            "mode": "synthetic" if synthetic else "integrated",
            "rows_read": 0,
            "records": 0,
            "invalid_or_non_company_documents": 0,
            "coverage": {"cnpjs": sorted(targets) if targets else None, "all_partitions_read": False},
            "partitions": [],
        }
        connection = self.connection()
        try:
            with connection:
                connection.execute("DELETE FROM source_records WHERE dataset=?", (dataset,))
                batch = []
                with tables(
                    Path(path), encoding or ("cp1252" if dataset.startswith("pgfn") else "utf-8-sig")
                ) as partitions:
                    for name, rows in partitions:
                        header = next(rows, None)
                        if not header:
                            raise ValueError(f"Partição vazia sem cabeçalho: {name}")
                        mapping = columns(header, dataset)
                        metadata["partitions"].append(name)
                        for row in rows:
                            if not row or not any(text(v) for v in row):
                                continue
                            if path.suffix.lower() == ".xlsx" and len(row) < len(header):
                                row = (*row, *([None] * (len(header) - len(row))))
                            if len(row) != len(header):
                                raise ValueError(f"Linha com quantidade inválida de campos em {name}")
                            metadata["rows_read"] += 1
                            raw_document = text(row[mapping["cnpj"]]) or ""
                            digits = re.sub(r"\D", "", raw_document)
                            # Never pad a CPF into a CNPJ or infer identity by name/root.
                            if targets and digits not in targets:
                                continue
                            try:
                                cnpj = normalize_cnpj(raw_document)
                            except ValueError:
                                metadata["invalid_or_non_company_documents"] += 1
                                continue
                            record = {
                                field: text(row[index])
                                for field, index in mapping.items()
                                if field not in {"cnpj", "amount"}
                            }
                            if not record["record_id"]:
                                raise ValueError(f"Registro empresarial sem identificador em {name}")
                            record["amount_cents"] = (
                                money(row[mapping["amount"]]) if "amount" in mapping else None
                            )
                            if record.get("description"):
                                record["description"] = redact_pii(record["description"])
                            record.update(cnpj=cnpj, dataset=dataset, partition=name)
                            metadata["records"] += 1
                            batch.append(
                                (dataset, metadata["rows_read"], cnpj, json.dumps(record, ensure_ascii=False))
                            )
                            if len(batch) >= 2000:
                                connection.executemany("INSERT INTO source_records VALUES (?,?,?,?)", batch)
                                batch.clear()
                if not metadata["rows_read"]:
                    raise ValueError("Exportação sem linhas: não comprova consulta da base")
                if batch:
                    connection.executemany("INSERT INTO source_records VALUES (?,?,?,?)", batch)
                metadata["coverage"]["all_partitions_read"] = True
                connection.execute(
                    "INSERT OR REPLACE INTO source_snapshots VALUES (?,?)",
                    (dataset, json.dumps(metadata, ensure_ascii=False)),
                )
                connection.execute("DELETE FROM source_attempts WHERE dataset=?", (dataset,))
            return metadata
        finally:
            connection.close()

    def lookup(self, group: str, cnpj: str, *, mode="integrated", limit=20) -> dict:
        try:
            return self._lookup(group, cnpj, mode=mode, limit=limit)
        except (sqlite3.DatabaseError, json.JSONDecodeError) as exc:
            return {
                "base": group,
                "source": LABELS[group],
                "cnpj": normalize_cnpj(cnpj),
                "consulted_at": now(),
                "status": "unavailable",
                "records": [],
                "record_count": 0,
                "snapshots": [],
                "missing_datasets": list(GROUPS[group]),
                "reason": f"Índice da fonte indisponível: {type(exc).__name__}",
                "limitation": DEBT_LIMITATION if group == "pgfn" else DATASETS[group]["limitation"],
            }

    def _lookup(self, group: str, cnpj: str, *, mode="integrated", limit=20) -> dict:
        cnpj = normalize_cnpj(cnpj)
        datasets = GROUPS[group]
        result = {
            "base": group,
            "source": LABELS[group],
            "cnpj": cnpj,
            "consulted_at": now(),
            "status": "unavailable",
            "records": [],
            "record_count": 0,
            "snapshots": [],
            "missing_datasets": [],
            "reason": None,
            "limitation": DEBT_LIMITATION if group == "pgfn" else DATASETS[group]["limitation"],
        }
        if not self.path.exists():
            result.update(missing_datasets=list(datasets), reason="Base não carregada")
            return result
        problems = []
        with sqlite3.connect(f"file:{self.path.resolve()}?mode=ro", uri=True) as connection:
            for dataset in datasets:
                row = connection.execute(
                    "SELECT metadata FROM source_snapshots WHERE dataset=?", (dataset,)
                ).fetchone()
                attempt = connection.execute(
                    "SELECT metadata FROM source_attempts WHERE dataset=?", (dataset,)
                ).fetchone()
                if attempt:
                    problems.append(json.loads(attempt[0])["reason"])
                if not row:
                    result["missing_datasets"].append(dataset)
                    problems.append(f"{dataset}: base não carregada")
                    continue
                metadata = json.loads(row[0])
                if mode == "integrated" and metadata["mode"] != "integrated":
                    result["missing_datasets"].append(dataset)
                    problems.append(f"{dataset}: carga sintética recusada")
                    continue
                coverage = metadata["coverage"]["cnpjs"]
                if coverage is not None and cnpj not in coverage:
                    result["missing_datasets"].append(dataset)
                    problems.append(f"{dataset}: CNPJ fora da cobertura carregada")
                    continue
                # Keep the complete allowlist in the manifest, not in every prompt and trace.
                metadata["coverage"] = {
                    **metadata["coverage"],
                    "cnpjs": [cnpj] if coverage is not None else None,
                    "extraction_cnpj_count": len(coverage) if coverage is not None else None,
                    "extraction_scope_hash": stable_id(coverage),
                }
                result["snapshots"].append(metadata)
                count = connection.execute(
                    "SELECT COUNT(*) FROM source_records WHERE dataset=? AND cnpj=?", (dataset, cnpj)
                ).fetchone()[0]
                result["record_count"] += count
                rows = connection.execute(
                    "SELECT payload FROM source_records WHERE dataset=? AND cnpj=? ORDER BY position LIMIT ?",
                    (dataset, cnpj, max(0, limit - len(result["records"]))),
                )
                result["records"].extend(json.loads(row[0]) for row in rows)
        if group == "pgfn" and len(result["snapshots"]) == len(datasets):
            dates = {snapshot["reference_date"] for snapshot in result["snapshots"]}
            if len(dates) != 1 or None in dates:
                problems.append(
                    "Bases PGFN com referências diferentes ou não informadas; cobertura temporal parcial"
                )
        result["status"] = ("partial" if result["snapshots"] else "unavailable") if problems else "validated"
        result["reason"] = "; ".join(problems) or None
        result["truncated"] = result["record_count"] > len(result["records"])
        return result
