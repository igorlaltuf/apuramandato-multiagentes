"""Projeção editorial: moeda e proporções calculadas antes de consultar os votantes."""

from decimal import Decimal


def money(cents: int) -> str:
    value = f"{Decimal(cents) / 100:,.2f}"
    return "R$ " + value.translate(str.maketrans({",": ".", ".": ","}))


def priority_summary(profiles: list[dict], evidence_ids: list[str]) -> dict:
    projected = []
    for profile in profiles:
        selected = profile.get("selected_deputy_cents")
        denominator = profile.get("deputy_denominator_cents")
        projected.append(
            {
                "cnpj": profile["cnpj"],
                "name": profile["name"],
                "total_ceap_brl": money(profile["total_cents"]),
                "annual_brl": {year: money(value) for year, value in profile["annual"].items()},
                "categories_brl": {key: money(value) for key, value in profile["categories"].items()},
                "selected_deputy_brl": money(selected) if selected is not None else None,
                "selected_share_of_deputy_ceap": (
                    f"{Decimal(selected) * 100 / denominator:.2f}%"
                    if selected is not None and denominator
                    else None
                ),
                "deputies_count": len(profile["deputy_totals"]),
                "source_checks": profile.get("source_checks", []),
                "caveats": profile.get("caveats", []),
                "questions": profile.get("questions", []),
                "evidence_ids": profile["evidence_ids"],
            }
        )
    return {"profiles": projected, "evidence_ids": evidence_ids}
