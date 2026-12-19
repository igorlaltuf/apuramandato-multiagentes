"""Referência numérica sobre linhas originais persistidas, sem reutilizar analyze() ou SUM SQL."""

import json
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from mapa_fornecedores.domain.identity import normalize_cnpj


@lru_cache(maxsize=100000)
def document(value):
    try:
        return normalize_cnpj(value)
    except ValueError:
        return None


def original_rows(store):
    with store.connect(readonly=True) as connection:
        for row in connection.execute("SELECT original FROM payments"):
            raw = json.loads(row[0])
            value = Decimal(raw["vlrLiquido"].replace(",", "."))
            if not value.is_finite():
                raise ValueError("Linha original contém valor não finito")
            yield {
                "year": int(raw["numAno"]),
                "deputy": int(raw["ideCadastro"]) if raw["ideCadastro"] else None,
                "category": raw["txtDescricao"],
                "cnpj": document(raw["txtCNPJCPF"].strip()),
                "cents": int(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100),
            }


def references(store, scopes):
    """Duas passagens: ranking/denominadores, depois detalhes dos fornecedores selecionados."""
    totals = [
        {"ceap_total_cents": 0, "deputy_total_cents": 0 if s.deputy_id is not None else None, "ranking": {}}
        for s in scopes
    ]

    def matches(row, scope):
        return row["year"] in scope.years and (scope.category is None or row["category"] == scope.category)

    for row in original_rows(store):
        for scope, total in zip(scopes, totals, strict=True):
            if not matches(row, scope):
                continue
            total["ceap_total_cents"] += row["cents"]
            selected = scope.deputy_id is None or row["deputy"] == scope.deputy_id
            if scope.deputy_id is not None and selected:
                total["deputy_total_cents"] += row["cents"]
            doc = row["cnpj"]
            if not selected or not doc or (scope.cnpjs and doc not in scope.cnpjs):
                continue
            item = total["ranking"].setdefault(doc, {"cents": 0, "deputies": set()})
            item["cents"] += row["cents"]
            if row["deputy"] is not None:
                item["deputies"].add(row["deputy"])
    results = []
    for scope, total in zip(scopes, totals, strict=True):
        ranking = {
            doc: value
            for doc, value in total["ranking"].items()
            if scope.deputy_id is not None or scope.cnpjs or len(value["deputies"]) > 1
        }
        chosen = sorted(ranking, key=lambda doc: (-ranking[doc]["cents"], doc))[: scope.limit]
        profiles = {
            doc: {
                "total_cents": 0,
                "annual": {},
                "categories": {},
                "deputy_totals": {},
                "selected_deputy_cents": 0 if scope.deputy_id is not None else None,
                "selected_annual": {} if scope.deputy_id is not None else None,
                "selected_categories": {} if scope.deputy_id is not None else None,
            }
            for doc in chosen
        }
        results.append(
            {
                "companies": {},
                "ceap_total_cents": total["ceap_total_cents"],
                "deputy_total_cents": total["deputy_total_cents"],
                "profiles": profiles,
            }
        )
    for row in original_rows(store):
        for scope, result in zip(scopes, results, strict=True):
            if not matches(row, scope) or row["cnpj"] not in result["profiles"]:
                continue
            profile = result["profiles"][row["cnpj"]]
            profile["total_cents"] += row["cents"]
            for field, key in [
                ("annual", str(row["year"])),
                ("categories", row["category"]),
                ("deputy_totals", str(row["deputy"])),
            ]:
                profile[field][key] = profile[field].get(key, 0) + row["cents"]
            if scope.deputy_id is not None and row["deputy"] == scope.deputy_id:
                profile["selected_deputy_cents"] += row["cents"]
                for field, key in [
                    ("selected_annual", str(row["year"])),
                    ("selected_categories", row["category"]),
                ]:
                    profile[field][key] = profile[field].get(key, 0) + row["cents"]
    for result in results:
        result["companies"] = {doc: p["total_cents"] for doc, p in result["profiles"].items()}
    return results
