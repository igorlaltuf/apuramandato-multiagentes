"""Resolve referências ao catálogo local e confere pedido versus filtros antes das ferramentas."""

import re
import unicodedata

from mapa_fornecedores.contracts import Scope

NUMBERS = {
    "um": 1,
    "uma": 1,
    "dois": 2,
    "duas": 2,
    "tres": 3,
    "quatro": 4,
    "cinco": 5,
    "seis": 6,
    "sete": 7,
    "oito": 8,
    "nove": 9,
    "dez": 10,
}
NUMBER = r"(?:\d+|" + "|".join(NUMBERS) + r")"


def normalized(text):
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", plain.casefold()))


def number(value):
    return int(value) if value.isdigit() else NUMBERS[value]


def requested_sources(instruction):
    text = normalized(instruction)
    rules = {
        "pgfn": r"\b(?:pgfn|dividas?|devedor(?:es)?)\b",
        "ibama": r"\bibama\b|\binfracoes ambientais\b",
        "icmbio": r"\bicmbio\b|\binfracoes ambientais\b",
        "company": r"\b(?:cadastro|cadastrais|qsa|socios|societario)\b",
        "sanctions": r"\b(?:sancoes|ceis|cnep)\b",
        "documents": r"\bnormas\b|\bdocumentos da cota\b",
    }
    return [base for base, pattern in rules.items() if re.search(pattern, text)]


def research_count(instruction, scope):
    text = normalized(instruction)
    partial = re.search(r"\b(?:para|apenas|somente) (?:os |as )?(" + NUMBER + r") primeiros?\b", text)
    if partial:
        return number(partial.group(1))
    return scope.limit if requested_sources(instruction) else 0


def catalog(store):
    with store.connect(readonly=True) as c:
        return [
            {"id": int(r["deputy_id"]), "name": r["deputy_name"]}
            for r in c.execute(
                "SELECT DISTINCT deputy_id,deputy_name FROM payments WHERE deputy_id IS NOT NULL"
            )
        ]


def resolve_request(store, instruction: str, scope: Scope) -> dict:
    text = normalized(instruction)
    deputies = catalog(store)
    mentions = []
    # Full catalog names can appear without a title. Partial names require a deputy-related context.
    for deputy in deputies:
        name = normalized(deputy["name"])
        if len(name.split()) > 1 and f" {name} " in f" {text} ":
            mentions.append((deputy["name"], [deputy]))
    patterns = [
        r"\bfornecedores? (?:da|do|de) (.+)",
        r"\b(?:gastos|despesas|pagamentos) (?:da|do|de) (.+)",
        r"\b(?:deputada|deputado|parlamentar) (.+)",
    ]
    stops = {
        "tem",
        "têm",
        "tiveram",
        "possui",
        "possuem",
        "em",
        "nos",
        "no",
        "na",
        "nas",
        "id",
        "somente",
        "apenas",
        "consulte",
        "pesquise",
        "mostre",
        "informe",
        "com",
        "e",
        "para",
    }
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            words = match.group(1).split()
            if words and words[0] in {"deputado", "deputada", "parlamentar"}:
                words = words[1:]
            if words and words[0] == "federal":
                words = words[1:]
            selected = []
            for word in words:
                if word in stops or word.isdigit() or len(selected) >= 6:
                    break
                selected.append(word)
            mention = " ".join(selected)
            if not mention or selected[0] in {
                "camara",
                "ceap",
                "cota",
                "uniao",
                "recorte",
                "selecionado",
                "selecionada",
                "escolhido",
                "escolhida",
                "sem",
                "outros",
                "outro",
                "varios",
                "diversos",
                "diferentes",
                "todos",
                "multiplos",
                "deputados",
            }:
                continue
            matches = [d for d in deputies if f" {mention} " in f" {normalized(d['name'])} "]
            mentions.append((mention, matches))
    options = {d["id"]: d["name"] for _, matches in mentions for d in matches}
    questions = []
    if scope.deputy_id is None and re.search(r"\b(?:deste|desse|daquele) deputad[oa]\b", text):
        questions.append(
            "O pedido se refere a um deputado, mas nenhum ID foi informado. Identifique o deputado."
        )
    if any(not matches for _, matches in mentions):
        questions.append(
            "Não identifiquei com segurança o deputado citado. Informe nome completo ou ID do deputado."
        )
    if any(len({d["id"] for d in matches}) > 1 for _, matches in mentions) or len(options) > 1:
        questions.append(
            "O nome citado corresponde a mais de um deputado ou o pedido cita vários. Escolha um ID."
        )
    resolved = scope.model_copy(deep=True)
    changes = []
    if len(options) == 1 and not questions:
        deputy_id, name = next(iter(options.items()))
        if scope.deputy_id is not None and scope.deputy_id != deputy_id:
            questions.append(
                f"O texto cita {name} (ID {deputy_id}), mas o filtro seleciona ID {scope.deputy_id}. Confirme qual usar."
            )
        elif scope.deputy_id is None:
            resolved.deputy_id = deputy_id
            changes.append(f"Deputado identificado no catálogo CEAP: {name}, ID {deputy_id}.")
    count = re.search(r"\b(" + NUMBER + r") (?:maiores|principais) fornecedores?\b", text)
    if count:
        requested = number(count.group(1))
        if not 1 <= requested <= 10:
            questions.append(
                "O pedido excede o limite de dez empresas por apuração. Reduza ou divida o recorte."
            )
        elif resolved.limit != requested:
            resolved.limit = requested
            changes.append(f"Ranking ajustado à quantidade pedida: {requested} fornecedores.")
    needed = research_count(instruction, resolved)
    if needed > 10 or needed > resolved.limit:
        questions.append(
            "A quantidade de empresas a pesquisar excede o ranking ou o limite de dez. Confirme o recorte."
        )
    elif needed > resolved.enrich_limit:
        resolved.enrich_limit = needed
        changes.append(f"Pesquisa ampliada para {needed} fornecedores para atender às bases pedidas.")
    return {
        "status": "clarification_required" if questions else "resolved",
        "original_scope": scope.model_dump(),
        "scope": resolved.model_dump(),
        "deputy_candidates": [{"id": i, "name": name} for i, name in sorted(options.items())],
        "required_sources": requested_sources(instruction),
        "required_research_count": needed,
        "changes": changes,
        "questions": list(dict.fromkeys(questions)),
    }


def request_issues(store, instruction, scope, profiles=()):
    plan = resolve_request(store, instruction, scope)
    issues = list(plan["questions"])
    expected = Scope.model_validate(plan["scope"])
    if expected.deputy_id != scope.deputy_id:
        issues.append("O deputado citado no pedido não foi aplicado ao filtro executado.")
    if expected.limit != scope.limit:
        issues.append("A quantidade de fornecedores do ranking diverge do pedido.")
    if expected.enrich_limit > scope.enrich_limit:
        issues.append("O limite de pesquisa não cobre a quantidade de fornecedores solicitada.")
    for profile in list(profiles)[: plan["required_research_count"]]:
        checks = {c.base: c for c in profile.source_checks}
        for base in plan["required_sources"]:
            if base not in checks or checks[base].status not in {"records_found", "no_records"}:
                issues.append(
                    f"{profile.cnpj}: consulta {base} solicitada está incompleta ou não foi realizada."
                )
    return list(dict.fromkeys(issues))


def pgfn_answer(profiles):
    lines = []
    for profile in profiles:
        check = next((c for c in profile.source_checks if c.base == "pgfn"), None)
        reference = ", ".join(check.reference_dates) if check and check.reference_dates else "não informada"
        if check and check.status == "records_found":
            answer = (
                f"{check.record_count} registros encontrados na exportação de dívida ativa da União "
                f"(referência {reference}); conferir situação e tipo de devedor em cada inscrição. "
                "Isso não comprova irregularidade na despesa parlamentar nem situação atual."
            )
        elif check and check.status == "no_records":
            answer = (
                f"nenhum registro encontrado na cobertura consultada (referência {reference}). "
                "Esse resultado não certifica regularidade nem situação atual."
            )
        else:
            answer = "consulta não concluída ou não realizada; esta execução não permite responder sobre dívida ativa."
        lines.append(f"PGFN — {profile.name}: {answer}")
    return lines
