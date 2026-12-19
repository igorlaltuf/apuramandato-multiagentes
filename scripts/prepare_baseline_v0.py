"""Extrai o snapshot V0 e prepara CEAP equivalente em cache isolado, sem copiar credenciais."""

import csv
import json
import zipfile
from hashlib import sha256
from pathlib import Path

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.domain.identity import valid_cnpj
from mapa_fornecedores.settings import Settings


def main():
    archive = Path("docs/baseline-langchain.zip")
    manifest = json.loads(Path("docs/baseline-manifest.json").read_text())
    if sha256(archive.read_bytes()).hexdigest() != manifest["sha256"]:
        raise ValueError("Snapshot V0 diverge do manifesto")
    root = Path("data/runtime/baseline-v0").resolve()
    root.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(archive) as source:
        for member in source.infolist():
            path = (root / member.filename).resolve()
            if not path.is_relative_to(root) or member.filename == ".env":
                raise ValueError("Arquivo não autorizado no snapshot")
            if not path.exists():
                source.extract(member, root)
    directory = root / "data"
    directory.mkdir(exist_ok=True)
    marker = directory / "ceap-preparada.json"
    if marker.exists():
        print(json.loads(marker.read_text()))
        return
    fields = [
        "ideCadastro",
        "txNomeParlamentar",
        "sgPartido",
        "sgUF",
        "txtDescricao",
        "txtDescricaoEspecificacao",
        "txtFornecedor",
        "txtCNPJCPF",
        "vlrLiquido",
        "numAno",
        "numMes",
        "datEmissao",
    ]
    store = Store(Settings(mode="integrated").database)
    streams, writers, counts = {}, {}, {}
    masked = 0
    try:
        with store.connect(readonly=True) as connection:
            for row in connection.execute("SELECT original FROM payments"):
                raw = json.loads(row[0])
                year = raw["numAno"]
                if year not in writers:
                    stream = (directory / f"ceap_{year}.csv").open("w", newline="", encoding="utf-8-sig")
                    streams[year] = stream
                    writer = csv.DictWriter(stream, fieldnames=fields, delimiter=";", extrasaction="ignore")
                    writer.writeheader()
                    writers[year] = writer
                    counts[year] = 0
                # Preserve denominator values without copying personal document identifiers.
                if not valid_cnpj(raw["txtCNPJCPF"]):
                    raw["txtCNPJCPF"] = ""
                    masked += 1
                writers[year].writerow(raw)
                counts[year] += 1
    finally:
        for stream in streams.values():
            stream.close()
    record = {
        "snapshot_sha256": manifest["sha256"],
        "root": str(root),
        "rows": counts,
        "non_company_documents_omitted": masked,
        "all_amounts_preserved": True,
        "credentials_copied": False,
        "code_changed": False,
    }
    marker.write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print(record)


if __name__ == "__main__":
    main()
