import json
import sqlite3

import pytest

from mapa_fornecedores.adapters.ingest import cents, import_payments
from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.domain.dossier import compose, verify
from mapa_fornecedores.domain.identity import normalize_cnpj
from mapa_fornecedores.domain.payments import CoverageError, analyze


def test_exact_money_and_invalid_values():
    assert cents("0.105") == 11
    assert cents("-20.00") == -2000
    for invalid in ["NaN", "Infinity", "", "bad"]:
        with pytest.raises(ValueError):
            cents(invalid)


def test_full_denominator_and_refunds(store, docs):
    result = analyze(store, Scope(years=[2024, 2025], deputy_id=101, limit=1))["analysis"]
    p = result["profiles"][0]
    assert p["total_cents"] == 53030
    assert p["selected_deputy_cents"] == 33030
    assert p["deputy_denominator_cents"] == 66030  # includes PF and suppliers beyond top 1
    assert p["ceap_denominator_cents"] == 92030
    assert p["annual"] == {"2024": 23030, "2025": 30000}
    assert p["selected_annual"] == {"2024": 15030, "2025": 18000}
    assert p["selected_categories"] == {"DIVULGAÇÃO": 33030}
    assert p["deputy_totals"] == {"101": 33030, "202": 20000}
    assert p["cnpj"] == docs["a"]


def test_missing_year_is_not_zero(store):
    with pytest.raises(CoverageError):
        analyze(store, Scope(years=[2023]))


def test_global_ranking_means_multiple_deputies(store, docs):
    r = analyze(store, Scope(years=[2024, 2025]))["analysis"]
    assert [p["cnpj"] for p in r["profiles"]] == [docs["a"]]


def test_reimport_idempotent_and_invalid_import_atomic(settings, store, tmp_path):
    manifest = json.loads((settings.sample_dir / "manifest.json").read_text())
    result = import_payments(
        store,
        settings.sample_dir / "payments.csv",
        mode="dummy",
        source="sample",
        coverage=manifest["coverage"],
    )
    assert result["unchanged"]
    with store.connect(readonly=True) as c:
        assert c.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 12
    bad = tmp_path / "bad.csv"
    bad.write_text((settings.sample_dir / "payments.csv").read_text().replace("100.10", "bad"))
    with pytest.raises(ValueError):
        import_payments(store, bad, mode="dummy", source="bad", coverage=manifest["coverage"])
    with store.connect(readonly=True) as c:
        assert c.execute("SELECT SUM(amount_cents) FROM payments").fetchone()[0] == 92030


def test_read_only_and_cnpj(store):
    with store.connect(readonly=True) as c:
        with pytest.raises(sqlite3.OperationalError):
            c.execute("DELETE FROM payments")
    for invalid in ["***123456**", "12345678901234", "11111111111111"]:
        with pytest.raises(ValueError):
            normalize_cnpj(invalid)


def test_qsa_homonyms_are_distinct_and_auditor_detects_tampering(settings, store):
    scope = Scope(years=[2024, 2025], deputy_id=101)
    result = analyze(store, scope)
    res = Research(settings, store).run(scope, [p["cnpj"] for p in result["analysis"]["profiles"]])
    dossier = compose(
        store,
        "mapa",
        scope,
        result["analysis"],
        res["research"],
        result["evidence_ids"] + res["evidence_ids"],
    )
    qsa_nodes = [n for n in dossier.nodes if n["kind"] == "qsa_occurrence"]
    assert len(qsa_nodes) == 3
    assert len({n["id"] for n in qsa_nodes}) == 3
    assert len({n["label"] for n in qsa_nodes}) == 1
    assert verify(store, dossier, scope, "mapa").outcome == "PASS"
    dossier.profiles[0].total_cents += 1
    verdict = verify(store, dossier, scope, "mapa")
    assert verdict.outcome == "CORRECT"
    assert any("total_cents" in issue for issue in verdict.issues)


def test_category_filter_applies_to_denominator(store):
    p = analyze(store, Scope(years=[2024, 2025], deputy_id=101, category="DIVULGAÇÃO"))["analysis"][
        "profiles"
    ][0]
    assert p["deputy_denominator_cents"] == 37030


def test_official_document_id_does_not_deduplicate_distinct_payments(settings, store, tmp_path):
    data = (settings.sample_dir / "payments.csv").read_text().replace("document_key", "ideDocumento")
    # Source receipt ID can repeat, e.g. installments; row identity preserves both events.
    data = data.replace("2;101;", "1;101;")
    path = tmp_path / "official.csv"
    path.write_text(data)
    import_payments(
        store, path, mode="dummy", source="official-shaped sample", coverage={"2024": [1, 2], "2025": [1, 2]}
    )
    with store.connect(readonly=True) as c:
        assert c.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 12
        assert c.execute("SELECT SUM(amount_cents) FROM payments").fetchone()[0] == 92030
