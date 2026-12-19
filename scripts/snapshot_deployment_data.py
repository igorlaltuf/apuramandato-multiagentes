"""Backup SQLite consistente para restaurar no volume persistente de implantação."""

import argparse
import json
import sqlite3
from hashlib import sha256
from pathlib import Path

from mapa_fornecedores.contracts import now


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("data/integrated"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for name in ["evidence.db", "public_sources.db"]:
        source = (args.source / name).resolve()
        target = args.output / name
        with sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True) as original:
            with sqlite3.connect(target) as backup:
                original.backup(backup)
                assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        digest = sha256()
        with target.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        records.append({"name": name, "bytes": target.stat().st_size, "sha256": digest.hexdigest()})
    (args.output / "manifest.json").write_text(json.dumps({"created_at": now(), "databases": records}, indent=2))
    print({"databases": len(records), "output": str(args.output)})


if __name__ == "__main__":
    main()
