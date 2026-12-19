"""Resumo do histórico registrado, sem executar agentes nem inferir etapas ausentes."""

from dataclasses import dataclass

AGENTS = {
    "supervisor": ("🧑‍✈️", "Supervisor"),
    "analyst": ("🧑‍💻", "Analista"),
    "researcher": ("🕵️", "Pesquisador"),
    "editor": ("🧑‍💼", "Editor"),
    "auditor": ("🧐", "Auditor"),
    "consensus": ("🧑‍🤝‍🧑", "Consenso de prioridade"),
    "human": ("🙋", "Revisão humana"),
}


@dataclass
class HistoryStep:
    agent: str
    status: str
    summary: str
    task_id: str = ""
    started_at: str = ""
    finished_at: str = ""


def _summary(agent: str, values: dict) -> str:
    if agent == "analyst":
        analysis = values.get("analysis") or {}
        years = ", ".join(map(str, (values.get("scope") or {}).get("years", [])))
        return (
            f"Calculou o ranking de {len(analysis.get('ranking', []))} fornecedores "
            f"e os totais de pagamentos da CEAP{f' em {years}' if years else ''}."
        )
    if agent == "researcher":
        checks = [
            check
            for profile in (values.get("dossier") or {}).get("profiles", [])
            for check in profile.get("source_checks", [])
        ]
        bases = {
            "company": "cadastro e sócios",
            "sanctions": "CEIS/CNEP",
            "documents": "normas",
            "ibama": "Ibama",
            "icmbio": "ICMBio",
            "pgfn": "dívida ativa da União",
        }
        consulted = dict.fromkeys(
            bases.get(c["base"], c["base"])
            for c in checks
            if c.get("base") and c.get("status") in {"records_found", "no_records", "partial"}
        )
        unavailable = sum(c.get("status") == "unavailable" for c in checks)
        summary = f"Reuniu a pesquisa de {len(values.get('research') or {})} fornecedores."
        if consulted:
            summary += " Bases com retorno registrado: " + ", ".join(consulted) + "."
        if unavailable:
            summary += f" Houve indisponibilidade em {unavailable} verificações por fornecedor."
        return summary
    if agent == "editor":
        dossier = values.get("dossier") or {}
        return (
            f"Organizou o dossiê com {len(dossier.get('profiles', []))} perfis, "
            "relações, evidências, ressalvas e perguntas de apuração."
        )
    if agent == "auditor":
        labels = {
            "PASS": "aprovada nos critérios automáticos",
            "CORRECT": "precisa de correção",
            "FAIL": "reprovada",
            "HUMAN_REVIEW": "encaminhada à revisão humana",
            "PENDING": "pendente",
        }
        results = []
        for key, name in [("verdict", "estrutural"), ("semantic_verdict", "semântica")]:
            verdict = values.get(key) or {}
            outcome = verdict.get("outcome")
            if outcome:
                results.append(f"{name}: {labels.get(outcome, outcome)}")
        return "Conferiu o dossiê. " + "; ".join(results) + ". Não substitui a revisão humana."
    if agent == "consensus":
        result = values.get("consensus") or {}
        outcome = "Chegou a um consenso" if result.get("status") == "consensus" else "Encerrou sem consenso"
        return f"{outcome} em {result.get('round', '?')} rodada(s) sobre prioridade de apuração. Não é julgamento de culpa."
    return "Retorno registrado."


def history_steps(values: dict) -> list[HistoryStep]:
    events = values.get("events") or []
    delegations = [e for e in events if e.get("sender") == "supervisor"]
    resolution = values.get("request_resolution") or {}
    steps = []
    if delegations:
        steps.append(
            HistoryStep(
                "supervisor", "Concluída", f"Coordenou {len(delegations)} delegações entre os participantes."
            )
        )
    elif values:
        status = {
            "clarification_required": "Precisa de esclarecimento",
            "blocked": "Bloqueada",
            "failed": "Interrompida",
        }.get(values.get("status"), "Triagem registrada")
        questions = resolution.get("questions") or []
        steps.append(
            HistoryStep("supervisor", status, " ".join(questions) or "Verificou o pedido e seu recorte.")
        )

    for event in events:
        role = event.get("recipient")
        if event.get("sender") == "supervisor" and role in AGENTS:
            steps.append(
                HistoryStep(
                    role,
                    "Aguardando você" if role == "human" else "Aguardando retorno",
                    "Aprovação, edição ou rejeição ainda não registrada para esta etapa."
                    if role == "human"
                    else "Delegação registrada; ainda sem retorno registrado.",
                    event.get("task_id", ""),
                    event.get("timestamp", ""),
                )
            )
        elif event.get("sender") in AGENTS and event.get("status") == "done":
            role = event["sender"]
            pending = next(
                (
                    s
                    for s in reversed(steps)
                    if s.agent == role
                    and s.status == "Aguardando retorno"
                    and s.task_id == event.get("task_id", "")
                ),
                None,
            )
            if pending is None:  # A reauditoria após edição humana pode ter apenas o retorno.
                pending = HistoryStep(role, "Concluída", "Retorno registrado.")
                steps.append(pending)
            pending.status = "Concluída"
            pending.finished_at = event.get("timestamp", "")
        elif event.get("status") == "error" and event.get("agent") in AGENTS:
            role = event["agent"]
            pending = next(
                (s for s in reversed(steps) if s.agent == role and s.status == "Aguardando retorno"), None
            )
            if pending is None:
                pending = HistoryStep(role, "Falhou", "")
                steps.append(pending)
            pending.status = "Falhou"
            pending.summary = event.get("reason") or "Falha registrada; requer verificação."

    # O consenso e a decisão humana são persistidos no estado, sem envelope de retorno.
    consensus = next((s for s in reversed(steps) if s.agent == "consensus"), None)
    if consensus and values.get("consensus"):
        consensus.status = "Concluída"
    decision = values.get("human_decision") or {}
    decided_at = decision.get("timestamp", "")
    human = next(
        (s for s in reversed(steps) if s.agent == "human" and decided_at and s.started_at <= decided_at), None
    )
    action = decision.get("action")
    if human and (
        action == "edit"
        or (action == "approve" and values.get("status") == "approved")
        or (action == "reject" and values.get("status") == "rejected")
    ):
        human.status = "Edição registrada" if action == "edit" else "Decisão registrada"
        human.summary = {
            "approve": "Aprovou esta versão do dossiê.",
            "reject": "Rejeitou esta versão do dossiê.",
            "edit": "Editou o conteúdo e solicitou nova auditoria.",
        }[action]
        human.finished_at = decided_at

    for index, step in enumerate(steps):
        if step.status == "Concluída" and step.agent != "supervisor":
            if any(s.agent == step.agent for s in steps[index + 1 :]):
                step.summary = (
                    "Retorno desta rodada registrado. O histórico contém uma nova passagem por este agente."
                )
            else:
                step.summary = _summary(step.agent, values)
        elif step.status == "Aguardando retorno" and values.get("status") == "failed":
            step.status = "Interrompida"
            step.summary = "A execução foi interrompida antes do retorno desta etapa."
    return steps


def render_history(values: dict) -> None:
    import streamlit as st

    steps = history_steps(values)
    if not steps:
        return
    st.subheader("Histórico da busca")
    if values.get("instruction"):
        st.write("**Pedido:** " + values["instruction"])
    st.caption("Resumo da execução deste pedido. Cada passagem aparece na ordem registrada.")
    st.caption(" → ".join(f"{AGENTS[s.agent][0]} {AGENTS[s.agent][1]}" for s in steps))
    visits = {}
    for step in steps:
        avatar, name = AGENTS[step.agent]
        visits[step.agent] = visits.get(step.agent, 0) + 1
        repeat = f" · passagem {visits[step.agent]}" if visits[step.agent] > 1 else ""
        with st.chat_message(name, avatar=avatar):
            st.markdown(f"**{name}{repeat}** · {step.status}")
            st.write(step.summary)
    with st.expander("Detalhes técnicos: delegações e retornos"):
        st.json(values.get("events", []))
