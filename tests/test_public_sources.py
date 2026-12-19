import csv
import io
import runpy
import zipfile
from pathlib import Path

import httpx
import pytest

from mapa_fornecedores.adapters.ibama import lookup_ibama
from mapa_fornecedores.adapters.public_sources import PublicSources
from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.contracts import Dossier, Scope, stable_id
from mapa_fornecedores.domain.dossier import compose, verify
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.evaluation.semantic import editorial_packet
from mapa_fornecedores.presentation.export import markdown

PGFN_HEADER = ["CPF_CNPJ", "NUMERO_INSCRICAO", "SITUACAO_INSCRICAO", "TIPO_DEVEDOR", "VALOR_CONSOLIDADO"]


def pgfn_zip(path, partitions):
    with zipfile.ZipFile(path, "w") as archive:
        for name, rows in partitions.items():
            content = io.StringIO()
            writer = csv.writer(content, delimiter=";")
            writer.writerow(PGFN_HEADER)
            writer.writerows(rows)
            archive.writestr(name, content.getvalue().encode("cp1252"))
    return path


def ingest(db, path, dataset, **kwargs):
    return db.ingest(
        path,
        dataset,
        source_url="https://official.example.test/export",
        reference_date="2026-09-30",
        synthetic=True,
        **kwargs,
    )


def test_pgfn_partial_coverage_never_becomes_no_records(tmp_path, docs):
    db = PublicSources(tmp_path / "sources.db")
    path = pgfn_zip(
        tmp_path / "pgfn.zip",
        {
            "region1.csv": [[docs["a"], "123", "NEGOCIADA", "PRINCIPAL", "1.234,56"]],
            "region2.csv": [[docs["a"], "123", "NEGOCIADA", "CORRESPONSAVEL", "1.234,56"]],
        },
    )
    metadata = ingest(db, path, "pgfn_sida")
    assert metadata["records"] == 2 and len(metadata["partitions"]) == 2
    partial = db.lookup("pgfn", docs["a"], mode="dummy")
    assert partial["status"] == "partial" and partial["record_count"] == 2
    assert {r["debtor_role"] for r in partial["records"]} == {"PRINCIPAL", "CORRESPONSAVEL"}
    assert partial["records"][0]["amount_cents"] == 123456
    assert db.lookup("pgfn", docs["a"], mode="integrated")["status"] == "unavailable"
    # Even after both loads, a CNPJ outside a restricted extraction remains unqueried.
    ingest(db, path, "pgfn_previdenciario", cnpjs=[docs["b"]])
    assert db.lookup("pgfn", docs["a"], mode="dummy")["status"] == "partial"
    assert db.lookup("pgfn", docs["b"], mode="dummy")["status"] == "validated"
    assert db.lookup("pgfn", docs["b"], mode="dummy")["record_count"] == 0


def test_failed_late_partition_preserves_previous_snapshot(tmp_path, docs):
    db = PublicSources(tmp_path / "sources.db")
    path = pgfn_zip(tmp_path / "good.zip", {"a.csv": [[docs["a"], "original", "ATIVA", "PRINCIPAL", "0,01"]]})
    original = ingest(db, path, "pgfn_sida")
    bad = pgfn_zip(
        tmp_path / "bad.zip",
        {
            "a.csv": [[docs["a"], "replacement", "ATIVA", "PRINCIPAL", "10,00"]],
            "z.csv": [[docs["a"], "broken", "ATIVA", "PRINCIPAL", "NaN"]],
        },
    )
    with pytest.raises(ValueError):
        ingest(db, bad, "pgfn_sida")
    result = db.lookup("pgfn", docs["a"], mode="dummy")
    assert result["snapshots"][0]["sha256"] == original["sha256"]
    assert [r["record_id"] for r in result["records"]] == ["original"]
    db.failure("pgfn_sida", "Atualização falhou")
    assert "Atualização falhou" in db.lookup("pgfn", docs["a"], mode="dummy")["reason"]


def test_xlsx_trailing_empty_columns_and_invalid_documents(tmp_path, docs):
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["numero_ai", "cpf_cnpj", "valor_mult", "julgamento"])
    sheet.append(["one", docs["a"], 1.25])
    sheet.append(["pf", "123.456.789-00", 500])
    sheet.append(["invalid", docs["a"][:-1] + str((int(docs["a"][-1]) + 1) % 10), 10])
    path = tmp_path / "icmbio.xlsx"
    workbook.save(path)
    db = PublicSources(tmp_path / "sources.db")
    result = ingest(db, path, "icmbio")
    assert result["records"] == 1 and result["invalid_or_non_company_documents"] == 2
    found = db.lookup("icmbio", docs["a"], mode="dummy")
    assert found["records"][0]["amount_cents"] == 125
    assert found["records"][0]["judgment"] is None
    assert db.lookup("icmbio", docs["b"], mode="dummy")["record_count"] == 0


def test_research_exports_coverage_and_audits_tampering(settings, store, docs):
    db = PublicSources(settings.public_sources)
    path = settings.data_dir / "ibama.csv"
    path.write_text(f"NUM_AUTO_INFRACAO;CPF_CNPJ_INFRATOR;VAL_AUTO_INFRACAO\nAI1;{docs['a']};150,50\n")
    ingest(db, path, "ibama")
    scope = Scope(years=[2024, 2025], deputy_id=101, enrich_limit=1)
    analysis = analyze(store, scope)
    research = Research(settings, store).run(scope, [p["cnpj"] for p in analysis["analysis"]["profiles"]])
    ids = analysis["evidence_ids"] + research["evidence_ids"]
    dossier = compose(store, "Mapeie fornecedores", scope, analysis["analysis"], research["research"], ids)
    first = dossier.profiles[0]
    checks = {c.base: c for c in first.source_checks}
    assert checks["ibama"].status == "records_found"
    assert checks["pgfn"].status == "unavailable" and checks["pgfn"].record_count is None
    assert any(r.kind == "environmental_record" for r in dossier.relations)
    assert any(c.status == "not_consulted" for c in dossier.profiles[1].source_checks)
    assert verify(store, dossier, scope, dossier.instruction).outcome == "PASS"
    output = markdown(dossier)
    assert "Cobertura das fontes" in output and "150.50" in output and "Indisponível" in output
    packet = editorial_packet(dossier, store.evidence(ids))
    assert packet["candidate"]["profiles"][0]["source_checks"]
    assert any(e["facts"].get("public_sources") for e in packet["evidence"])
    from mapa_fornecedores.domain.dossier import RESEARCH_CAVEAT

    assert RESEARCH_CAVEAT in dossier.caveats
    missing_caveat = dossier.model_copy(deep=True)
    missing_caveat.caveats.remove(RESEARCH_CAVEAT)
    assert verify(store, missing_caveat, scope, dossier.instruction).outcome == "CORRECT"
    checks["pgfn"].status = "no_records"
    assert verify(store, dossier, scope, dossier.instruction).outcome == "CORRECT"


def test_legacy_review_hash_remains_valid(settings, store):
    scope = Scope(years=[2024], deputy_id=101)
    analysis = analyze(store, scope)
    research = Research(settings, store).run(scope, [p["cnpj"] for p in analysis["analysis"]["profiles"]])
    old_research = {
        cnpj: {k: v for k, v in item.items() if k != "public_sources"}
        for cnpj, item in research["research"].items()
    }
    dossier = compose(
        store,
        "Mapeie",
        scope,
        analysis["analysis"],
        old_research,
        analysis["evidence_ids"] + research["evidence_ids"],
    )
    old_data = dossier.model_dump(exclude={"status"})
    for profile in old_data["profiles"]:
        profile.pop("source_checks")
    assert dossier.content_hash() == stable_id(old_data)
    assert Dossier.model_validate(old_data).content_hash() == dossier.content_hash()


@pytest.mark.parametrize("failure", [None, "other_cnpj", "missing_feature", "service_error", "changed_ids"])
def test_ibama_validates_cnpj_completeness_and_deduplicates(docs, failure):
    queries = []

    def handler(request):
        params = request.url.params
        queries.append(dict(params))
        if failure == "service_error":
            return httpx.Response(200, json={"error": {"code": 500}})
        if params.get("returnIdsOnly"):
            ids = [1, 2] if failure != "changed_ids" or len(queries) == 1 else []
            return httpx.Response(200, json={"objectIds": ids})
        attributes = {
            "seq_auto_infracao": 10,
            "num_auto_infracao": "AI123",
            "cpf_cnpj_infrator": docs["b"] if failure == "other_cnpj" else docs["a"],
            "val_auto_infracao": 12.34,
            "sit_cancelado": "S",
            "ds_sit_auto_aie": "CANCELADO",
        }
        features = [{"attributes": {**attributes, "objectid": i}} for i in [1, 2]]
        return httpx.Response(
            200, json={"features": features[:1] if failure == "missing_feature" else features}
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = lookup_ibama(docs["a"], client=client)
    if failure:
        assert result["status"] == "unavailable" and not result["snapshots"]
    else:
        assert result["status"] == "validated" and result["record_count"] == 1
        assert result["records"][0]["cancelled"] == "S"
        assert result["records"][0]["administrative_status"] == "CANCELADO"
        assert result["snapshots"][0]["coverage"]["identical_duplicates_removed"] == 1
        assert docs["a"] in queries[0]["where"]


def test_empty_ibama_result_has_unknown_reference_date(docs):
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"objectIds": None}))
    ) as client:
        result = lookup_ibama(docs["a"], client=client)
    assert result["status"] == "validated" and result["record_count"] == 0
    assert result["snapshots"][0]["reference_date"] is None


def test_queries_keep_previous_snapshot_during_atomic_refresh(tmp_path, docs):
    db = PublicSources(tmp_path / "sources.db")
    path = pgfn_zip(tmp_path / "pgfn.zip", {"one.csv": [[docs["a"], "old", "ATIVA", "PRINCIPAL", "1,00"]]})
    ingest(db, path, "pgfn_sida")
    connection = db.connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DELETE FROM source_records WHERE dataset='pgfn_sida'")
        read = db.lookup("pgfn", docs["a"], mode="dummy")
        assert read["records"][0]["record_id"] == "old"
    finally:
        connection.rollback()
        connection.close()


def test_corrupt_index_is_unavailable_not_a_negative_result(tmp_path, docs):
    path = tmp_path / "broken.db"
    path.write_text("not a database")
    result = PublicSources(path).lookup("icmbio", docs["a"])
    assert result["status"] == "unavailable" and "DatabaseError" in result["reason"]


def test_pgfn_different_quarters_are_partial(tmp_path, docs):
    db = PublicSources(tmp_path / "sources.db")
    path = pgfn_zip(tmp_path / "pgfn.zip", {"one.csv": [[docs["a"], "123", "ATIVA", "PRINCIPAL", "1,00"]]})
    ingest(db, path, "pgfn_sida")
    db.ingest(
        path,
        "pgfn_previdenciario",
        source_url="https://official.example.test/old",
        reference_date="2026-06-30",
        synthetic=True,
    )
    result = db.lookup("pgfn", docs["a"], mode="dummy")
    assert result["status"] == "partial" and "referências diferentes" in result["reason"]


def test_source_download_revalidates_same_url_and_detects_local_corruption(tmp_path):
    script = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/sync_public_sources.py"))
    download = script["download"]
    requests = []

    def handler(request):
        requests.append(request)
        if request.headers.get("if-none-match") == '"version1"':
            return httpx.Response(304)
        return httpx.Response(200, content=b"official export", headers={"ETag": '"version1"'})

    path = tmp_path / "source.zip"
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        download(client, "https://official.example.test/source", path)
        download(client, "https://official.example.test/source", path)
        assert path.read_bytes() == b"official export"
        assert requests[1].headers["if-none-match"] == '"version1"'
        path.write_bytes(b"corrupt")
        download(client, "https://official.example.test/source", path)
        assert "if-none-match" not in requests[2].headers
        assert path.read_bytes() == b"official export"


def test_discovery_does_not_fill_missing_latest_pgfn_with_older_quarter():
    script = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/sync_public_sources.py"))
    page = """<a href="https://dadosabertos.pgfn.gov.br/2026_trimestre_03/Dados_abertos_Sistema_SIDA.zip">SIDA</a>
    <a href="https://dadosabertos.pgfn.gov.br/2026_trimestre_02/Dados_abertos_Previdenciario.zip">Old</a>"""
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, text=page))) as client:
        resources, errors = script["discover"](client, ["pgfn_sida", "pgfn_previdenciario"])
    assert resources["pgfn_sida"][1] == "2026-09-30"
    assert "pgfn_previdenciario" in errors and "pgfn_previdenciario" not in resources
