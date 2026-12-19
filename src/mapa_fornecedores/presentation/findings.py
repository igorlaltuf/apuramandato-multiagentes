"""Achados positivos projetados dos resultados registrados e situação real da revisão."""

from dataclasses import dataclass

from mapa_fornecedores.contracts import Dossier
from mapa_fornecedores.domain.priority import money
from mapa_fornecedores.presentation.graph import formatted_cnpj
from mapa_fornecedores.presentation.history import AGENTS

BASE_NAMES = {"sanctions": "CEIS/CNEP", "ibama": "Ibama", "icmbio": "ICMBio", "pgfn": "PGFN"}


@dataclass
class AgentFindings:
    agent: str
    items: list[str]


def company_name(profile) -> str:
    return f"{profile.name} (CNPJ {formatted_cnpj(profile.cnpj)})"


def source_findings(dossier: Dossier) -> list[str]:
    items = []
    for profile in dossier.profiles:
        for check in profile.source_checks:
            if check.base not in BASE_NAMES or check.status not in {"records_found", "partial"}:
                continue
            if not check.record_count or check.record_count < 0:
                continue
            unit = "inscrições em dívida ativa" if check.base == "pgfn" else "registros"
            reference = f" Referência: {', '.join(check.reference_dates)}." if check.reference_dates else ""
            partial = " Consulta parcial." if check.status == "partial" else ""
            items.append(
                f"{company_name(profile)}: {check.record_count} {unit} na base {BASE_NAMES[check.base]}."
                + reference
                + partial
            )
    return items


def payment_summary(dossier: Dossier) -> str:
    selected = dossier.scope.deputy_id is not None
    amounts = [p.selected_deputy_cents if selected else p.total_cents for p in dossier.profiles]
    total = sum(value for value in amounts if value is not None)
    name = next((n["label"] for n in dossier.nodes if n["id"] == f"deputy:{dossier.scope.deputy_id}"), None)
    context = f"de {name}" if name else "do parlamentar selecionado" if selected else "na CEAP consultada"
    return (
        f"Os {len(dossier.profiles)} CNPJs mapeados receberam, juntos, {money(total)} {context} "
        f"no recorte de {', '.join(map(str, dossier.scope.years))}."
    )


def audit_findings(values: dict) -> list[str]:
    items = []
    for key, label in [("verdict", "Auditoria estrutural"), ("semantic_verdict", "Auditoria semântica")]:
        verdict = values.get(key) or {}
        if verdict.get("outcome") == "PASS":
            items.append(f"{label}: dossiê aprovado nos critérios automáticos desta checagem.")
        for issue in verdict.get("issues") or []:
            if isinstance(issue, str):
                items.append(f"{label}: {issue}")
            elif isinstance(issue, dict):
                description = (
                    issue.get("explanation")
                    or issue.get("problem")
                    or issue.get("description")
                    or issue.get("reason")
                    or issue.get("message")
                )
                if description:
                    items.append(f"{label}: {description}")
    return items


def agent_findings(values: dict) -> list[AgentFindings]:
    if not values.get("dossier"):
        return []
    dossier = Dossier.model_validate(values["dossier"])
    scope = dossier.scope
    sections = [
        AgentFindings(
            "supervisor",
            [
                f"Recorte identificado: {', '.join(map(str, scope.years))}; "
                f"{len(dossier.profiles)} CNPJs no ranking; categoria {scope.category or 'todas'}."
            ],
        )
    ]
    if values.get("analysis") is not None:
        items = [payment_summary(dossier)]
        for profile in dossier.profiles[:3]:
            value = profile.selected_deputy_cents if scope.deputy_id is not None else profile.total_cents
            if value is not None:
                categories = (
                    profile.selected_categories if scope.deputy_id is not None else profile.categories
                )
                suffix = f" ({'; '.join(categories)})" if categories else ""
                items.append(f"{company_name(profile)}: {money(value)}{suffix}.")
        sections.append(AgentFindings("analyst", items))
    if values.get("research") is not None:
        items = source_findings(dossier)
        registered = [
            p
            for p in dossier.profiles
            if any(
                c.base == "company" and c.status == "records_found" and c.record_count
                for c in p.source_checks
            )
        ]
        if registered:
            items.insert(0, f"Cadastros empresariais localizados para {len(registered)} CNPJs do ranking.")
        names = {n["id"]: n["label"] for n in dossier.nodes}
        for relation in dossier.relations:
            if relation.kind == "qsa_occurrence":
                cnpj = relation.target.removeprefix("cnpj:")
                items.append(
                    f"{names[relation.source]} aparece como sócio/administrador no cadastro de "
                    f"{names[relation.target]} (CNPJ {formatted_cnpj(cnpj)})."
                )
        documents = {
            d["id"]
            for r in values["research"].values()
            if (r.get("documents") or {}).get("status") == "validated"
            for d in r["documents"].get("documents", [])
            if d.get("id")
        }
        if documents:
            items.append(
                f"{len(documents)} trechos normativos distintos recuperados para fundamentar a apuração."
            )
        if items:
            sections.append(AgentFindings("researcher", items))
    questions = [(p, q) for p in dossier.profiles for q in p.questions]
    if questions:
        sections.append(
            AgentFindings(
                "editor",
                [
                    f"{len(questions)} perguntas de aprofundamento propostas para os perfis do dossiê.",
                    *[f"Para {company_name(p)}: {q}" for p, q in questions[:2]],
                ],
            )
        )
    audits = audit_findings(values)
    if audits:
        sections.append(AgentFindings("auditor", audits))
    consensus = values.get("consensus") or {}
    if consensus.get("mean") is not None:
        score = f"{consensus['mean']:.1f}".replace(".", ",")
        result = "Consenso registrado" if consensus.get("status") == "consensus" else "Prioridade proposta"
        sections.append(
            AgentFindings(
                "consensus",
                [
                    f"{result}: prioridade global de aprofundamento {score}/4, após {consensus.get('round', '?')} rodada(s)."
                ],
            )
        )
    return sections


def review_status(values: dict, dossier: Dossier) -> str:
    verdict = (values.get("verdict") or {}).get("outcome")
    semantic = values.get("semantic_verdict") or {}
    if verdict in {"CORRECT", "HUMAN_REVIEW", "PENDING"} or semantic.get("outcome") in {
        "CORRECT",
        "HUMAN_REVIEW",
    }:
        return "Resumo provisório: a auditoria registrou pendências que exigem correção ou revisão."
    decision = values.get("human_decision") or {}
    if decision.get("dossier_hash") == dossier.content_hash():
        if (
            decision.get("action") == "approve"
            and values.get("status") == "approved"
            and dossier.status == "approved"
        ):
            return "Esta versão foi aprovada na revisão humana registrada."
        if (
            decision.get("action") == "reject"
            and values.get("status") == "rejected"
            and dossier.status == "rejected"
        ):
            return "Esta versão foi rejeitada na revisão humana registrada."
    if verdict == "PASS" and semantic.get("outcome") == "PASS":
        return "Revisões automáticas estrutural e semântica aprovadas. A revisão humana desta versão está pendente."
    if verdict == "PASS":
        return "Revisão estrutural aprovada. Consulte os demais pareceres e a revisão humana nos detalhes."
    return "Resumo provisório; confira a situação da revisão nos pareceres registrados."


def final_summary(values: dict) -> tuple[list[str], str]:
    dossier = Dossier.model_validate(values["dossier"])
    points = [payment_summary(dossier)] if dossier.profiles else []
    points.extend(source_findings(dossier))
    qsa_count = sum(r.kind == "qsa_occurrence" for r in dossier.relations)
    if qsa_count:
        points.append(
            f"O mapa reúne {qsa_count} ocorrências de sócios/administradores no cadastro consultado."
        )
    consensus = values.get("consensus") or {}
    if consensus.get("status") == "consensus" and consensus.get("mean") is not None:
        score = f"{consensus['mean']:.1f}".replace(".", ",")
        points.append(f"Os agentes chegaram a um consenso de prioridade de aprofundamento de {score}/4.")
    return points, review_status(values, dossier)


def render_findings(values: dict):
    import streamlit as st

    sections = agent_findings(values)
    if sections:
        st.subheader("Achados dos agentes")
    for section in sections:
        avatar, name = AGENTS[section.agent]
        with st.container(border=True):
            st.markdown(f"**{avatar} {name}**")
            for item in section.items:
                st.markdown("- " + item)


def render_final_summary(values: dict):
    import streamlit as st

    if not values.get("dossier"):
        return
    points, status = final_summary(values)
    st.subheader("Resumo")
    for point in points:
        st.write(point)
    st.caption(status)
