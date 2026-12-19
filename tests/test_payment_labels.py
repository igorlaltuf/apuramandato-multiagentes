from copy import deepcopy

from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.domain.dossier import compose
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.presentation.payment_labels import payment_labels


def example(store, docs, scope=None):
    with store.connect() as connection:
        connection.execute(
            "UPDATE payments SET category='TELEFONIA' WHERE cnpj=? AND deputy_id=202", (docs["a"],)
        )
        connection.execute(
            "UPDATE payments SET category='COMBUSTÍVEIS' WHERE cnpj=? AND deputy_id=101 AND year=2025",
            (docs["a"],),
        )
    scope = scope or Scope(years=[2024, 2025], deputy_id=101, cnpjs=[docs["a"]])
    result = analyze(store, scope)
    return compose(store, "Mapeie fornecedores", scope, result["analysis"], {}, result["evidence_ids"])


def edge_label(dossier, labels, deputy):
    relation = next(r for r in dossier.relations if r.kind == "payment" and r.source == f"deputy:{deputy}")
    return " ".join(labels[relation.id].split())


def test_map_categories_belong_to_each_deputy_and_include_refunds(store, docs):
    dossier = example(store, docs)
    before = deepcopy(dossier.model_dump())
    labels = payment_labels(dossier, store)
    selected = edge_label(dossier, labels, 101)
    assert selected == "R$ 330,30 (COMBUSTÍVEIS; DIVULGAÇÃO)"
    assert edge_label(dossier, labels, 202) == "R$ 200,00 (TELEFONIA)"
    assert dossier.model_dump() == before


def test_map_categories_follow_year_and_category_filters(store, docs):
    dossier = example(
        store, docs, Scope(years=[2025], deputy_id=101, cnpjs=[docs["a"]], category="COMBUSTÍVEIS")
    )
    labels = payment_labels(dossier, store)
    assert edge_label(dossier, labels, 101) == "R$ 180,00 (COMBUSTÍVEIS)"
    assert len(labels) == 1


def test_archived_labels_use_preserved_evidence_without_guessing_other_deputies(store, docs):
    dossier = example(store, docs)
    original_hash = dossier.content_hash()
    with store.connect() as connection:
        connection.execute("DELETE FROM payments WHERE cnpj=?", (docs["a"],))
    labels = payment_labels(dossier, store)
    assert edge_label(dossier, labels, 101) == "R$ 330,30 (COMBUSTÍVEIS; DIVULGAÇÃO)"
    assert edge_label(dossier, labels, 202) == "R$ 200,00 (Categoria não disponível)"
    assert dossier.content_hash() == original_hash
