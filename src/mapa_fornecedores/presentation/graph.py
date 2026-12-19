"""Projeção visual: cartões por nome, CNPJs separados por portas e QSA à direita."""

import json
from collections import defaultdict
from html import escape
from textwrap import wrap

from mapa_fornecedores.contracts import Dossier
from mapa_fornecedores.domain.request_scope import normalized

QSA_LABEL = "Sócio/administrador no cadastro consultado"
RELATION_LABELS = {
    "establishment": "Raiz cadastral incorporada ao cartão do fornecedor",
    "qsa_occurrence": QSA_LABEL,
    "sanction": "Registro de sanção",
    "environmental_record": "Auto de infração ambiental",
    "federal_debt": "Inscrição em dívida ativa",
}
COLORS = {
    "deputy": "#dce6ce",
    "company": "#c6d9bc",
    "qsa_occurrence": "#f0e3c2",
    "sanction": "#eac9be",
    "root": "#eaece3",
    "environmental_record": "#f0e3c2",
    "federal_debt": "#eac9be",
}


def quoted(value):
    return json.dumps(value, ensure_ascii=False)


def formatted_cnpj(value):
    return f"{value[:2]}.{value[2:5]}.{value[5:8]}/{value[8:12]}-{value[12:]}"


def graphviz_source(dossier: Dossier, payment_text: dict[str, str]) -> str:
    groups = defaultdict(list)
    for node in dossier.nodes:
        if node["kind"] == "company":
            groups[normalized(node["label"]) or node["id"]].append(node)
    endpoints = {}
    group_sizes = {}
    dot = [
        "digraph mapa {",
        "rankdir=LR;",
        'graph [bgcolor="transparent", pad="0.25", nodesep="0.45", ranksep="1.1"];',
        'node [shape=box, style="rounded,filled", color="#94a489", fontcolor="#182c27", fontname="Arial"];',
        'edge [color="#789071", fontcolor="#334c3d", fontname="Arial", fontsize=11];',
    ]
    for members in groups.values():
        group_id = members[0]["id"]
        group_sizes[group_id] = len(members)
        name = "<BR/>".join(escape(line) for line in wrap(members[0]["label"], 38))
        rows = [f"<TR><TD><B>{name}</B></TD></TR>"]
        if len(members) > 1:
            rows.append(
                f'<TR><TD><FONT POINT-SIZE="10">Agrupamento por nome · {len(members)} CNPJs distintos</FONT></TD></TR>'
            )
        for node in members:
            cnpj = node["id"].removeprefix("cnpj:")
            port = f"cnpj_{cnpj}"
            endpoints[node["id"]] = (group_id, port)
            rows.append(
                f'<TR><TD PORT="{port}"><FONT POINT-SIZE="11">'
                f"CNPJ: {escape(formatted_cnpj(cnpj))}<BR/>"
                f"Raiz cadastral: {escape(cnpj[:8])}</FONT></TD></TR>"
            )
        label = (
            '<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5">' + "".join(rows) + "</TABLE>"
        )
        dot.append(f'{quoted(group_id)} [label=<{label}>, fillcolor="{COLORS["company"]}"];')

    for node in dossier.nodes:
        if node["kind"] in {"company", "root"}:
            continue
        # Cada ocorrência QSA mantém seu ID, mesmo quando os nomes são iguais.
        dot.append(
            f'{quoted(node["id"])} [label={quoted(node["label"])}, fillcolor="{COLORS[node["kind"]]}"];'
        )

    def endpoint(node_id, direction):
        if node_id in endpoints:
            group_id, port = endpoints[node_id]
            return f"{quoted(group_id)}:{port}:{direction}"
        return quoted(node_id)

    for relation in dossier.relations:
        if relation.kind == "establishment":
            continue
        source, target = relation.source, relation.target
        if relation.kind == "qsa_occurrence":
            # A empresa aponta para a ocorrência cadastral, preservada no documento original.
            source, target = target, source
        label = payment_text[relation.id] if relation.kind == "payment" else RELATION_LABELS[relation.kind]
        # Alguns renderizadores web omitem as portas HTML. O CNPJ no rótulo
        # mantém a origem/destino inequívocos também nesses renderizadores.
        for company_id in [source, target]:
            if company_id in endpoints and group_sizes[endpoints[company_id][0]] > 1:
                label += "\nCNPJ: " + formatted_cnpj(company_id.removeprefix("cnpj:"))
        dot.append(
            f"{endpoint(source, 'e')} -> {endpoint(target, 'w')} "
            f"[label={quoted(label)}, id={quoted(relation.id)}];"
        )
    ranks = [
        ("source", [n["id"] for n in dossier.nodes if n["kind"] == "deputy"]),
        ("same", [members[0]["id"] for members in groups.values()]),
        (
            "same",
            [
                n["id"]
                for n in dossier.nodes
                if n["kind"] in {"sanction", "environmental_record", "federal_debt"}
            ],
        ),
        ("sink", [n["id"] for n in dossier.nodes if n["kind"] == "qsa_occurrence"]),
    ]
    for rank, ids in ranks:
        if ids:
            dot.append("{rank=" + rank + ";" + ";".join(map(quoted, ids)) + ";}")
    dot.append("}")
    return "\n".join(dot)


def relation_caption(relation, dossier, payment_text):
    names = {n["id"]: n["label"] for n in dossier.nodes}
    for node in dossier.nodes:
        if node["kind"] == "company":
            names[node["id"]] += " [CNPJ " + formatted_cnpj(node["id"].removeprefix("cnpj:")) + "]"
    source, target = relation.source, relation.target
    if relation.kind == "qsa_occurrence":
        source, target = target, source
    label = payment_text[relation.id] if relation.kind == "payment" else RELATION_LABELS[relation.kind]
    return f"{names.get(source, source)} → {names.get(target, target)}: {label}"
