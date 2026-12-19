"""Cálculos extraídos conceitualmente de investigation_flow.py; nova execução em centavos."""

import json
from typing import Any

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Evidence, Scope, stable_id
from mapa_fornecedores.domain.identity import valid_cnpj


class CoverageError(ValueError):
    pass


def make_evidence(
    store: Store,
    *,
    kind: str,
    scope: Scope,
    source: str,
    snapshot_hash: str,
    payload: dict,
    collected_at: str,
    agent="analyst",
    task_id="analysis",
    query=None,
    parameters=None,
    reference_date=None,
    limitations=None,
    status="validated",
) -> Evidence:
    identity = [kind, scope.model_dump(), source, snapshot_hash, payload, query, parameters, status]
    eid = stable_id(identity)
    try:
        return store.evidence([eid])[0]
    except ValueError:
        pass
    evidence = Evidence(
        id=eid,
        kind=kind,
        scope_hash=stable_id(scope.model_dump()),
        source=source,
        snapshot_hash=snapshot_hash,
        collected_at=collected_at,
        reference_date=reference_date,
        payload=payload,
        agent=agent,
        task_id=task_id,
        query=query,
        parameters=parameters or [],
        limitations=limitations or [],
        status=status,
    )
    store.save(evidence)
    return evidence


def analyze(store: Store, scope: Scope) -> dict[str, Any]:
    with store.connect(readonly=True) as c:
        c.create_function("valid_cnpj", 1, valid_cnpj, deterministic=True)
        years_sql = ",".join("?" for _ in scope.years)
        base = f"year IN ({years_sql})"
        params: list[Any] = list(scope.years)
        if scope.category:
            base += " AND category = ?"
            params.append(scope.category)
        active = [
            dict(r)
            for r in c.execute(
                f"SELECT DISTINCT s.* FROM snapshots s JOIN payments p ON p.snapshot_hash=s.hash "
                f"WHERE p.year IN ({years_sql})",
                scope.years,
            )
        ]
        coverage = {}
        for snap in active:
            coverage.update(json.loads(snap["coverage"]))
        missing = [y for y in scope.years if str(y) not in coverage]
        if missing:
            raise CoverageError(f"Anos sem cobertura: {missing}. Ausência de carga não é gasto zero.")
        # Ranking follows selected deputy; global rankings require multi-deputy suppliers.
        rank_filter, rank_params = base, params.copy()
        if scope.deputy_id is not None:
            rank_filter += " AND deputy_id=?"
            rank_params.append(scope.deputy_id)
        if scope.cnpjs:
            rank_filter += f" AND cnpj IN ({','.join('?' for _ in scope.cnpjs)})"
            rank_params.extend(scope.cnpjs)
        having = "" if scope.deputy_id is not None or scope.cnpjs else "HAVING COUNT(DISTINCT deputy_id)>1"
        rank_query = (
            f"SELECT cnpj, MAX(supplier) AS name, SUM(amount_cents) AS ranking_cents, "
            f"COUNT(DISTINCT deputy_id) AS deputies FROM payments WHERE {rank_filter} "
            f"AND valid_cnpj(cnpj)=1 GROUP BY cnpj {having} "
            f"ORDER BY ranking_cents DESC,cnpj LIMIT ?"
        )
        operations = [
            {"purpose": "ranking", "query": rank_query, "parameters": [*rank_params, scope.limit]},
            {
                "purpose": "ceap_denominator",
                "query": f"SELECT COALESCE(SUM(amount_cents),0) FROM payments WHERE {base}",
                "parameters": params.copy(),
            },
        ]
        ranking = [dict(r) for r in c.execute(rank_query, [*rank_params, scope.limit])]
        ceap_total = c.execute(
            f"SELECT COALESCE(SUM(amount_cents),0) FROM payments WHERE {base}", params
        ).fetchone()[0]
        deputy_total = None
        if scope.deputy_id is not None:
            operations.append(
                {
                    "purpose": "deputy_denominator",
                    "query": f"SELECT COALESCE(SUM(amount_cents),0) FROM payments WHERE {base} AND deputy_id=?",
                    "parameters": [*params, scope.deputy_id],
                }
            )
            deputy_total = c.execute(
                f"SELECT COALESCE(SUM(amount_cents),0) FROM payments WHERE {base} AND deputy_id=?",
                [*params, scope.deputy_id],
            ).fetchone()[0]
        profiles = []
        edges = []
        for ranked in ranking:
            doc = ranked["cnpj"]
            q = (
                f"SELECT deputy_id, MAX(deputy_name) AS deputy_name,year,category,"
                f"SUM(amount_cents) AS cents, COUNT(*) AS records FROM payments "
                f"WHERE {base} AND cnpj=? GROUP BY deputy_id,year,category ORDER BY deputy_id,year,category"
            )
            operations.append({"purpose": "supplier_details", "query": q, "parameters": [*params, doc]})
            details = [dict(r) for r in c.execute(q, [*params, doc])]
            annual, categories, deputies = {}, {}, {}
            selected_annual, selected_categories = {}, {}
            selected_cents = 0 if scope.deputy_id is not None else None
            for row in details:
                key = str(row["deputy_id"])
                annual[str(row["year"])] = annual.get(str(row["year"]), 0) + row["cents"]
                categories[row["category"]] = categories.get(row["category"], 0) + row["cents"]
                deputies[key] = deputies.get(key, 0) + row["cents"]
                if scope.deputy_id is not None and row["deputy_id"] == scope.deputy_id:
                    selected_cents += row["cents"]
                    selected_annual[str(row["year"])] = (
                        selected_annual.get(str(row["year"]), 0) + row["cents"]
                    )
                    selected_categories[row["category"]] = (
                        selected_categories.get(row["category"], 0) + row["cents"]
                    )
            profiles.append(
                {
                    "cnpj": doc,
                    "name": ranked["name"],
                    "total_cents": sum(annual.values()),
                    "annual": annual,
                    "categories": categories,
                    "deputy_totals": deputies,
                    "selected_deputy_cents": selected_cents,
                    "selected_annual": selected_annual if scope.deputy_id is not None else None,
                    "selected_categories": selected_categories if scope.deputy_id is not None else None,
                    "deputy_denominator_cents": deputy_total,
                    "ceap_denominator_cents": ceap_total,
                    "evidence_ids": [],
                    "caveats": ["Participação refere-se à CEAP, não ao faturamento da empresa."],
                    "questions": ["Quais documentos comprovam os serviços prestados?"],
                }
            )
            for deputy, value in deputies.items():
                name = next(r["deputy_name"] for r in details if str(r["deputy_id"]) == deputy)
                edges.append({"deputy_id": deputy, "deputy_name": name, "cnpj": doc, "amount_cents": value})
        payload = {
            "operations": operations,
            "ranking": ranking,
            "profiles": profiles,
            "payments": edges,
            "ceap_total_cents": ceap_total,
            "deputy_total_cents": deputy_total,
            "coverage": coverage,
            "snapshots": [s["hash"] for s in active],
            "mode": "dummy" if all(s["mode"] == "dummy" for s in active) else "integrated",
        }
        limited_months = [y for y in scope.years if sorted(coverage[str(y)]) != list(range(1, 13))]
        payload["caveats"] = ["Sanções e cadastros não demonstram, por si, irregularidade."]
        if limited_months:
            payload["caveats"].append(f"Cobertura parcial de meses nos anos {limited_months}.")
        if payload["mode"] == "dummy":
            payload["caveats"].append("DEMONSTRAÇÃO: dados integralmente sintéticos.")
        evidence = make_evidence(
            store,
            kind="payments",
            scope=scope,
            source="CEAP — snapshots declarados",
            snapshot_hash=stable_id(payload["snapshots"]),
            payload=payload,
            collected_at=max(s["collected_at"] for s in active),
            query=rank_query,
            parameters=[*rank_params, scope.limit],
            limitations=payload["caveats"],
        )
        # Evidence payload is immutable; profile references are attached to the returned projection only.
        for p in payload["profiles"]:
            p["evidence_ids"] = [evidence.id]
        return {"analysis": payload, "evidence_ids": [evidence.id]}
