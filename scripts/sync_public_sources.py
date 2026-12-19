"""Baixa exportações oficiais e publica índices somente após leitura integral da carga."""

import argparse
import calendar
import html
import json
import re
import sqlite3
from datetime import date
from hashlib import file_digest
from pathlib import Path

import httpx

from mapa_fornecedores.adapters.public_sources import DATASETS, ICMBIO_PAGE, PGFN_PAGE, PublicSources
from mapa_fornecedores.contracts import now
from mapa_fornecedores.domain.identity import valid_cnpj
from mapa_fornecedores.settings import Settings


def discover(client, selected):
    resources = {}
    errors = {}
    if "icmbio" in selected:
        resources["icmbio"] = (ICMBIO_PAGE + "/autos_infracao_icmbio.xlsx", None, "Referência não informada")
    if "ibama" in selected:
        try:
            response = client.get(
                "https://dadosabertos.ibama.gov.br/api/3/action/package_show",
                params={"id": "fiscalizacao-auto-de-infracao"},
            )
            response.raise_for_status()
            package = response.json()
            if not package.get("success"):
                raise ValueError("Catálogo Ibama não retornou sucesso")
            matches = [
                r
                for r in package["result"]["resources"]
                if r.get("format", "").upper() == "CSV"
                and r.get("name", "").strip().lower() == "autos de infração"
            ]
            if len(matches) != 1:
                raise ValueError("Recurso principal de autos do Ibama não identificado univocamente")
            resource = matches[0]
            resources["ibama"] = (
                resource["url"],
                None,
                "Referência não informada; modificação do catálogo não é referência dos registros",
            )
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            errors["ibama"] = f"Catálogo oficial indisponível ou incompatível: {type(exc).__name__}"
    pgfn = {d for d in selected if d.startswith("pgfn")}
    if pgfn:
        try:
            response = client.get(PGFN_PAGE)
            response.raise_for_status()
            urls = re.findall(
                r'https://dadosabertos\.pgfn\.gov\.br/(\d{4})_trimestre_0([1-4])/([^"<>\s]+\.zip)',
                html.unescape(response.text),
            )
            quarters = sorted({(int(y), int(q)) for y, q, _ in urls})
            if not quarters:
                raise ValueError("Exportações trimestrais não encontradas")
            year, quarter = quarters[-1]
            month = quarter * 3
            reference = date(year, month, calendar.monthrange(year, month)[1]).isoformat()
            for dataset in pgfn:
                allowed = {
                    "pgfn_sida": {"Dados_abertos_Sistema_SIDA.zip", "Dados_abertos_Nao_Previdenciario.zip"},
                    "pgfn_previdenciario": {"Dados_abertos_Previdenciario.zip"},
                }[dataset]
                matches = [
                    name for y, q, name in urls if int(y) == year and int(q) == quarter and name in allowed
                ]
                if len(set(matches)) != 1:
                    errors[dataset] = (
                        "Exportação não identificada no trimestre mais recente; não misturar trimestres"
                    )
                    continue
                resources[dataset] = (
                    f"https://dadosabertos.pgfn.gov.br/{year}_trimestre_0{quarter}/{matches[0]}",
                    reference,
                    f"{quarter}º trimestre de {year}",
                )
        except (httpx.HTTPError, ValueError) as exc:
            errors.update(
                {d: f"Catálogo PGFN indisponível ou incompatível: {type(exc).__name__}" for d in pgfn}
            )
    return resources, errors


def download(client, url, path):
    receipt = path.with_suffix(path.suffix + ".download.json")
    conditional = {}
    cached = False
    if path.exists() and receipt.exists():
        previous = json.loads(receipt.read_text())
        with path.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        if previous["url"] == url and previous["sha256"] == digest:
            cached = True
            if previous.get("etag"):
                conditional["If-None-Match"] = previous["etag"]
            if previous.get("last_modified"):
                conditional["If-Modified-Since"] = previous["last_modified"]
    partial = path.with_suffix(path.suffix + ".part")
    with client.stream("GET", url, headers=conditional) as response:
        if response.status_code == 304:
            if not cached or not conditional:
                raise ValueError("Resposta de cache sem cópia local validada")
            return
        response.raise_for_status()
        with partial.open("wb") as stream:
            for chunk in response.iter_bytes(1024 * 1024):
                stream.write(chunk)
        expected = response.headers.get("content-length")
        if (
            expected
            and not response.headers.get("content-encoding")
            and partial.stat().st_size != int(expected)
        ):
            raise ValueError("Download incompleto; não publicar carga")
    with partial.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    partial.replace(path)
    receipt.write_text(
        json.dumps(
            {
                "url": url,
                "sha256": digest,
                "downloaded_at": now(),
                "etag": response.headers.get("etag"),
                "last_modified": response.headers.get("last-modified"),
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--datasets",
        nargs="+",
        choices=DATASETS,
        default=["icmbio", "pgfn_sida", "pgfn_previdenciario"],
        help="Ibama usa consulta ao vivo na Pamgia; a carga CSV é opcional",
    )
    parser.add_argument(
        "--cnpj", action="append", help="Opcional: restringe a cobertura aos CNPJs informados"
    )
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw/public_sources"))
    parser.add_argument(
        "--ceap-suppliers", action="store_true", help="Restringe aos fornecedores válidos da CEAP local"
    )
    args = parser.parse_args()
    settings = Settings(mode="integrated")
    sources = PublicSources(settings.public_sources)
    if args.ceap_suppliers:
        if args.cnpj:
            parser.error("Use --cnpj ou --ceap-suppliers")
        with sqlite3.connect(f"file:{settings.database.resolve()}?mode=ro", uri=True) as connection:
            args.cnpj = [
                row[0]
                for row in connection.execute("SELECT DISTINCT cnpj FROM payments")
                if valid_cnpj(row[0])
            ]
        if not args.cnpj:
            parser.error("Nenhum fornecedor válido disponível na CEAP local")
    args.raw_dir.mkdir(parents=True, exist_ok=True)
    output = Path("entregaveis/fontes-publicas")
    output.mkdir(parents=True, exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=httpx.Timeout(60, read=120)) as client:
        resources, errors = discover(client, args.datasets)
        results = {}
        for dataset, (url, reference, label) in resources.items():
            try:
                path = args.raw_dir / f"{dataset}-{Path(url).name}"
                print(f"Baixando/importando {dataset}", flush=True)
                download(client, url, path)
                metadata = sources.ingest(
                    path,
                    dataset,
                    source_url=url,
                    reference_date=reference,
                    reference_label=label,
                    cnpjs=args.cnpj,
                )
                (output / f"{dataset}-manifest.json").write_text(
                    json.dumps(metadata, ensure_ascii=False, indent=2)
                )
                results[dataset] = metadata
            except (httpx.HTTPError, ValueError, OSError) as exc:
                errors[dataset] = f"Atualização falhou: {type(exc).__name__}"
        for dataset, reason in errors.items():
            sources.failure(dataset, reason)
        report = {"checked_at": now(), "loaded": results, "errors": errors}
        (output / "sincronizacao.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
        print(json.dumps({"loaded": list(results), "errors": errors}, ensure_ascii=False), flush=True)
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
