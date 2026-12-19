"""Filtros da entrada única; a resolução de nomes e cobertura continua no workflow."""

import re

from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.domain.request_scope import normalized


def search_scope(store, instruction: str) -> Scope:
    text = normalized(instruction)
    with store.connect(readonly=True) as c:
        available_years = [r[0] for r in c.execute("SELECT DISTINCT year FROM payments ORDER BY year")]
        categories = [r[0] for r in c.execute("SELECT DISTINCT category FROM payments ORDER BY category")]
    years = set(map(int, re.findall(r"\b20\d{2}\b", instruction)))
    ranges = re.findall(r"\b(20\d{2})\s*(?:a|at[eé]|[-–])\s*(20\d{2})\b", instruction.casefold())
    ranges += re.findall(r"\bentre (20\d{2}) e (20\d{2})\b", text)
    for start, end in ranges:
        if int(end) < int(start) or int(end) - int(start) >= 10:
            raise ValueError("Informe um intervalo crescente de até dez anos.")
        years.update(range(int(start), int(end) + 1))
    if not years:
        years = set(available_years[-2:])
    if not years:
        raise ValueError("Ainda não há pagamentos carregados para pesquisar.")
    ids = set(re.findall(r"\b(?:id(?: d[oa] deputad[oa])?|deputad[oa] id) (\d+)\b", text))
    if len(ids) > 1:
        raise ValueError("Informe apenas um deputado por pesquisa.")
    cnpjs = re.findall(r"(?<!\d)\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}(?!\d)", instruction)
    aliases = {
        "combustivel": "combust",
        "combustiveis": "combust",
        "divulgacao": "divulgacao",
        "passagens aereas": "passagens aereas",
    }
    selected = set()
    all_categories = bool(re.search(r"\btodas as categorias\b|\bsem filt(?:ro|rar) de categoria\b", text))
    for category in categories:
        name = normalized(category)
        if not all_categories and (
            f" {name} " in f" {text} "
            or any(f" {alias} " in f" {text} " and stem in name for alias, stem in aliases.items())
        ):
            selected.add(category)
    if len(selected) > 1:
        raise ValueError("Encontrei mais de uma categoria de gasto. Faça uma pesquisa para cada categoria.")
    return Scope(
        years=sorted(years),
        deputy_id=int(next(iter(ids))) if ids else None,
        cnpjs=cnpjs,
        category=next(iter(selected), None),
        limit=5,
        enrich_limit=5,
    )
