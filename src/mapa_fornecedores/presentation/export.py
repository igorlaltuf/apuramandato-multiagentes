import csv
import io
import json
from decimal import Decimal
from pathlib import Path

from mapa_fornecedores.contracts import Dossier

CHECK_LABELS = {
    "records_found": "Consultado — com registros",
    "no_records": "Sem registros na cobertura consultada",
    "unavailable": "Indisponível",
    "partial": "Consulta parcial",
    "not_consulted": "Não consultado",
}


def cell(value) -> str:
    return str(value or "—").replace("|", "/").replace("\n", " ").replace("\r", " ")


def coverage_table(checks) -> str:
    lines = ["| Base | Resultado | Registros | Referência da base |", "|---|---|---:|---|"]
    for check in checks:
        count = "—" if check.record_count is None else str(check.record_count)
        reference = ", ".join(check.reference_dates) or "Não informada"
        lines.append(f"| {cell(check.source)} | {CHECK_LABELS[check.status]} | {count} | {reference} |")
    return "\n".join(lines)


def public_records(checks) -> str:
    parts = []
    for check in checks:
        if not check.records:
            continue
        parts.extend(
            [
                f"#### {check.source}",
                "| Registro | Data na fonte | Situação / julgamento | Valor na fonte (R$) | Tipo de devedor |",
                "|---|---|---|---:|---|",
            ]
        )
        for record in check.records:
            amount = record.get("amount_cents")
            value = "—" if amount is None else f"{Decimal(amount) / 100:.2f}"
            status = " / ".join(
                str(record[k]) for k in ["status", "administrative_status", "judgment"] if record.get(k)
            )
            if record.get("cancelled") is not None:
                status += f"; cancelado na fonte: {record['cancelled']}"
            parts.append(
                f"| {cell(record.get('record_id'))} | {cell(record.get('date'))} | "
                f"{cell(status)} | {value} | {cell(record.get('debtor_role'))} |"
            )
        if check.truncated:
            parts.append(
                f"Exibidos {len(check.records)} de {check.record_count} registros; consulta detalhada no índice da base."
            )
        parts.extend(f"Fonte: {url}" for url in check.source_urls)
    return "\n\n".join(parts) if not parts else "\n".join(parts)


def amounts_table(values: dict[str, int] | None, key_label: str) -> str:
    if values is None:
        return "Sem parlamentar selecionado."
    if not values:
        return "Nenhum registro no recorte consultado; verificar cobertura nas ressalvas."
    lines = [f"| {key_label} | Valor (R$) |", "|---|---:|"]
    lines += [
        f"| {key.replace('|', '/')} | {Decimal(value) / 100:.2f} |" for key, value in sorted(values.items())
    ]
    return "\n".join(lines)


def markdown(dossier: Dossier) -> str:
    labels = {"draft": "Rascunho", "review": "Em revisão", "approved": "Aprovado", "rejected": "Rejeitado"}
    parts = [
        f"# {dossier.title}",
        f"Estado editorial: **{labels[dossier.status]}** — revisão {dossier.revision}",
        f"Anos: {', '.join(map(str, dossier.scope.years))}",
        "## Achados",
        *dossier.findings,
        "## Ressalvas",
        *dossier.caveats,
    ]
    for profile in dossier.profiles:
        parts += [
            f"## {profile.name} — {profile.cnpj}",
            f"Todos os deputados no recorte: R$ {Decimal(profile.total_cents) / 100:.2f}",
            f"Deputado selecionado: R$ {Decimal(profile.selected_deputy_cents) / 100:.2f}"
            if profile.selected_deputy_cents is not None
            else "Sem deputado selecionado.",
            "### Evolução anual — deputado selecionado",
            amounts_table(profile.selected_annual, "Ano"),
            "### Evolução anual — todos os deputados",
            amounts_table(profile.annual, "Ano"),
            "### Categorias — deputado selecionado",
            amounts_table(profile.selected_categories, "Categoria"),
            "### Categorias — todos os deputados",
            amounts_table(profile.categories, "Categoria"),
            *(
                [
                    "### Cobertura das fontes",
                    coverage_table(profile.source_checks),
                    "Data da consulta não equivale à data de referência da base.",
                    public_records(profile.source_checks),
                ]
                if profile.source_checks
                else []
            ),
            "### Ressalvas",
            *profile.caveats,
            "### Perguntas",
            *profile.questions,
            "### Evidências",
            *profile.evidence_ids,
        ]
    return "\n\n".join(parts) + "\n"


def csv_content(dossier: Dossier) -> str:
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["cnpj", "fornecedor", "ano", "centavos", "universo", "estado_editorial"])
    for profile in dossier.profiles:
        for universe, annual in [
            ("todos_deputados", profile.annual),
            ("deputado_selecionado", profile.selected_annual),
        ]:
            for year, value in (annual or {}).items():
                writer.writerow([profile.cnpj, profile.name, year, value, universe, dossier.status])
    return stream.getvalue()


def export(dossier: Dossier, directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "dossier.json").write_text(dossier.model_dump_json(indent=2))
    (directory / "dossier.md").write_text(markdown(dossier))
    (directory / "graph.json").write_text(
        json.dumps(
            {"nodes": dossier.nodes, "edges": [r.model_dump() for r in dossier.relations]},
            ensure_ascii=False,
            indent=2,
        )
    )
    (directory / "payments.csv").write_text(csv_content(dossier))
    return directory
