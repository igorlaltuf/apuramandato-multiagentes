import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from mapa_fornecedores.contracts import Evidence, now

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS snapshots (
 hash TEXT PRIMARY KEY, source TEXT NOT NULL, collected_at TEXT NOT NULL,
 reference_date TEXT, mode TEXT NOT NULL, coverage TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
 id TEXT PRIMARY KEY, snapshot_hash TEXT NOT NULL REFERENCES snapshots(hash),
 deputy_id INTEGER, deputy_name TEXT NOT NULL, cnpj TEXT NOT NULL, supplier TEXT NOT NULL,
 year INTEGER NOT NULL, month INTEGER NOT NULL, category TEXT NOT NULL,
 amount_cents INTEGER NOT NULL, original TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS payment_scope ON payments(year,deputy_id,cnpj);
CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY, thread_id TEXT NOT NULL, event TEXT NOT NULL, body TEXT NOT NULL,
 timestamp TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requests (
 request_id TEXT PRIMARY KEY, thread_id TEXT NOT NULL, body TEXT NOT NULL,
 status TEXT NOT NULL, created_at TEXT NOT NULL, result TEXT
);
CREATE INDEX IF NOT EXISTS requests_thread ON requests(thread_id,status,created_at);
CREATE TABLE IF NOT EXISTS ui_search_history (
 request_id TEXT PRIMARY KEY REFERENCES requests(request_id) ON DELETE CASCADE,
 added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS request_leases (
 request_id TEXT PRIMARY KEY REFERENCES requests(request_id), owner_pid INTEGER NOT NULL,
 owner_identity TEXT NOT NULL
);
"""


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self, readonly=False):
        c = sqlite3.connect(
            f"file:{self.path}?mode=ro" if readonly else str(self.path), uri=readonly, timeout=30
        )
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        if readonly:
            c.execute("PRAGMA query_only=ON")
        try:
            yield c
            if not readonly:
                c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def save(self, evidence: Evidence):
        with self.connect() as c:
            old = c.execute("SELECT body FROM evidence WHERE id=?", (evidence.id,)).fetchone()
            body = evidence.model_dump_json()
            if old and old[0] != body:
                raise ValueError("Evidência imutável: ID já existe com conteúdo diferente")
            c.execute("INSERT OR IGNORE INTO evidence VALUES (?,?)", (evidence.id, body))

    def evidence(self, ids: list[str]) -> list[Evidence]:
        with self.connect(readonly=True) as c:
            result = []
            for eid in ids:
                row = c.execute("SELECT body FROM evidence WHERE id=?", (eid,)).fetchone()
                if not row:
                    raise ValueError(f"Evidência ausente: {eid}")
                result.append(Evidence.model_validate_json(row[0]))
            return result

    def event(self, thread_id: str, kind: str, body: dict):
        with self.connect() as c:
            c.execute(
                "INSERT INTO events(thread_id,event,body,timestamp) VALUES (?,?,?,?)",
                (thread_id, kind, json.dumps(body, ensure_ascii=False), now()),
            )
