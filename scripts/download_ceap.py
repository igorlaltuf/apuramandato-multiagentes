"""Download explícito e reproduzível dos arquivos anuais públicos da Câmara."""

import argparse
import csv
import json
import shutil
import zipfile
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", type=int, nargs="+", required=True)
    parser.add_argument("--output", type=Path, default=Path("data/raw"))
    parser.add_argument("--manifests", type=Path, default=Path("data/manifests"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    args.manifests.mkdir(parents=True, exist_ok=True)
    for year in sorted(set(args.years)):
        if not 2009 <= year <= datetime.now(UTC).year:
            raise ValueError("Ano fora do intervalo permitido")
        url = f"https://www.camara.leg.br/cotas/Ano-{year}.csv.zip"
        archive = args.output / f"ceap_{year}.zip"
        with httpx.stream("GET", url, follow_redirects=True, timeout=90) as response:
            response.raise_for_status()
            size = 0
            with archive.open("wb") as file:
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > 500_000_000:
                        raise ValueError("Download excedeu o tamanho esperado")
                    file.write(chunk)
        with zipfile.ZipFile(archive) as z:
            candidates = [n for n in z.namelist() if n.lower().endswith(".csv")]
            if len(candidates) != 1 or z.getinfo(candidates[0]).file_size > 2_000_000_000:
                raise ValueError("Arquivo anual deve conter um único CSV de tamanho limitado")
            target = args.output / f"ceap_{year}.csv"
            with z.open(candidates[0]) as source, target.open("wb") as dest:
                shutil.copyfileobj(source, dest)
        months = set()
        count = 0
        with target.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file, delimiter=";"):
                if int(row["numAno"]) != year:
                    raise ValueError("Ano de registro diverge do arquivo anual")
                months.add(int(row["numMes"]))
                count += 1
        manifest = {
            "mode": "integrated",
            "source": url,
            "coverage": {str(year): sorted(months)},
            "coverage_note": "Meses observados no arquivo; não certifica ausência de omissões/retificações.",
            "collected_at": datetime.now(UTC).isoformat(),
            "rows": count,
            "sha256": sha256(target.read_bytes()).hexdigest(),
        }
        (args.manifests / f"ceap_{year}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
        print({"year": year, "rows": count, "csv": str(target), "sha256": manifest["sha256"]})


if __name__ == "__main__":
    main()
