"""Rótulos do mapa derivados dos pagamentos do mesmo parlamentar, fornecedor e snapshot."""

from collections import defaultdict
from textwrap import fill

from mapa_fornecedores.contracts import Dossier, stable_id
from mapa_fornecedores.domain.priority import money


def payment_labels(dossier: Dossier, store) -> dict[str, str]:
    relations = [r for r in dossier.relations if r.kind == "payment"]
    if not relations:
        return {}
    identifiers = sorted({eid for relation in relations for eid in relation.evidence_ids})
    evidence = [
        e
        for e in store.evidence(identifiers)
        if e.kind == "payments" and e.scope_hash == stable_id(dossier.scope.model_dump())
    ]
    snapshots = sorted({snapshot for e in evidence for snapshot in e.payload.get("snapshots", [])})
    companies = sorted({r.target.removeprefix("cnpj:") for r in relations})
    grouped = defaultdict(dict)
    if snapshots:

        def placeholders(values):
            return ",".join("?" for _ in values)

        query = (
            "SELECT deputy_id,cnpj,category,SUM(amount_cents) AS cents FROM payments "
            f"WHERE snapshot_hash IN ({placeholders(snapshots)}) "
            f"AND year IN ({placeholders(dossier.scope.years)}) "
            f"AND cnpj IN ({placeholders(companies)})"
        )
        parameters = [*snapshots, *dossier.scope.years, *companies]
        if dossier.scope.category:
            query += " AND category=?"
            parameters.append(dossier.scope.category)
        query += " GROUP BY deputy_id,cnpj,category"
        with store.connect(readonly=True) as connection:
            for row in connection.execute(query, parameters):
                grouped[(str(row["deputy_id"]), row["cnpj"])][row["category"]] = row["cents"]
    labels = {}
    for relation in relations:
        deputy = relation.source.removeprefix("deputy:")
        company = relation.target.removeprefix("cnpj:")
        categories = grouped.get((deputy, company), {})
        if not categories or sum(categories.values()) != relation.amount_cents:
            # Selected-deputy/category totals are also preserved in the immutable evidence.
            categories = {}
            for item in evidence:
                if item.id not in relation.evidence_ids:
                    continue
                for profile in item.payload.get("profiles", []):
                    if profile["cnpj"] != company:
                        continue
                    candidate = (
                        profile.get("selected_categories")
                        if dossier.scope.deputy_id is not None and deputy == str(dossier.scope.deputy_id)
                        else profile.get("categories")
                        if set(profile["deputy_totals"]) == {deputy}
                        else None
                    )
                    if candidate and sum(candidate.values()) == relation.amount_cents:
                        categories = candidate
        names = "; ".join(
            name.strip().rstrip(".") or "Categoria não informada" for name in sorted(categories)
        )
        text = f"{money(relation.amount_cents)} ({names or 'Categoria não disponível'})"
        labels[relation.id] = fill(text, width=48, break_long_words=False, break_on_hyphens=False)
    return labels
