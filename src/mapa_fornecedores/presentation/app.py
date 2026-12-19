from uuid import uuid4

import pandas as pd
import streamlit as st

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier, HumanDecision
from mapa_fornecedores.presentation.appearance import STYLES, activity_after, working_html
from mapa_fornecedores.presentation.export import CHECK_LABELS, markdown
from mapa_fornecedores.presentation.findings import render_final_summary, render_findings
from mapa_fornecedores.presentation.graph import graphviz_source, relation_caption
from mapa_fornecedores.presentation.history import render_history
from mapa_fornecedores.presentation.interactive_graph import render_graph
from mapa_fornecedores.presentation.payment_labels import payment_labels
from mapa_fornecedores.presentation.search_history import (
    STATUS_LABELS,
    remember_search,
    saved_search,
    show_previous_searches,
)
from mapa_fornecedores.presentation.search_scope import search_scope
from mapa_fornecedores.runtime import resume, run_next, setup_sample, state, submit
from mapa_fornecedores.settings import Settings


def main():
    st.set_page_config(page_title="ApuraMandato · Mapa de fornecedores", page_icon="◉", layout="wide")
    st.html(STYLES)
    settings = Settings()
    if settings.mode == "dummy":
        setup_sample(settings)
    if "thread" not in st.session_state:
        st.session_state.thread = st.query_params.get("thread", str(uuid4()))
    thread = st.session_state.thread
    selected_request = st.query_params.get("request")
    saved = saved_search(settings, selected_request) if selected_request else None
    if saved:
        thread = saved["thread_id"]
        st.session_state.thread = thread
    snapshot = saved["snapshot"] if saved else state(settings, thread)
    st.html('<div class="brand"><span class="brand-mark">[·]</span>ApuraMandato</div>')
    hero = st.empty()
    if not snapshot["values"]:
        hero.html("""<div class="search-hero"><div class="eyebrow">Da pergunta à evidência</div>
        <h1>O dinheiro é público.<br><span>Siga as conexões.</span></h1>
        <p>Pergunte sobre gastos parlamentares e fornecedores. A equipe pesquisa as fontes,
        confere os achados e reúne as relações em um mapa.</p></div>""")
    if settings.mode == "dummy":
        st.warning(
            "DEMONSTRAÇÃO: dados sintéticos e modelo roteirizado. Nenhuma relação representa um fato real."
        )
    with st.container():
        instruction = st.chat_input(
            "O que você quer investigar?",
            key="question",
            max_chars=4000,
        )
    st.caption("Ex.: Os 5 maiores fornecedores da Tabata Amaral em 2025 têm dívida com a União?")
    if st.button("Histórico de pesquisas anteriores", key="previous-searches"):
        show_previous_searches(settings)
    activity = st.empty()
    results = st.empty()
    if instruction:
        hero.empty()
        # Cada busca tem sua própria conversa: uma revisão pendente não bloqueia a próxima pesquisa.
        thread = str(uuid4())
        st.session_state.thread = thread
        st.query_params["thread"] = thread
        st.query_params.pop("request", None)
        saved = None
        try:
            scope = search_scope(Store(settings.database), instruction)
            request = submit(settings, thread, instruction, scope)
            remember_search(Store(settings.database), request["request_id"])
            activity.html(working_html("supervisor"))

            def progress(event):
                agent = activity_after(event)
                if agent:
                    activity.html(working_html(agent))
                else:
                    activity.empty()

            output = run_next(settings, thread, on_event=progress)
            if output["status"] == "failed":
                st.error("A pesquisa foi interrompida. Veja a etapa registrada no histórico abaixo.")
        except Exception as exc:
            st.error(str(exc))
        finally:
            activity.empty()
    snapshot = saved["snapshot"] if saved else state(settings, thread)
    with results.container():
        if saved and not snapshot["values"]:
            st.write("**Pesquisa:** " + saved["question"])
            st.info(
                "Esta pesquisa ainda não tem um resultado salvo. Situação: "
                + STATUS_LABELS.get(saved["status"], saved["status"])
            )
        render_results(settings, thread, snapshot)


def render_results(settings, thread, snapshot):
    values = snapshot["values"]
    resolution = values.get("request_resolution") or {}
    if resolution.get("questions"):
        for question in resolution["questions"]:
            st.warning(question)
        if resolution.get("deputy_candidates"):
            st.dataframe(pd.DataFrame(resolution["deputy_candidates"]), hide_index=True)
    if resolution.get("changes"):
        with st.expander("Como o pedido foi interpretado"):
            for change in resolution["changes"]:
                st.write(change)
    if values.get("dossier"):
        dossier = Dossier.model_validate(values["dossier"])
        st.divider()
        st.write("**Sua pesquisa:** " + dossier.instruction)
        st.subheader(
            "Dossiê — "
            + {"draft": "Rascunho", "review": "Em revisão", "approved": "Aprovado", "rejected": "Rejeitado"}[
                dossier.status
            ]
        )
        names = {n["id"]: n["label"] for n in dossier.nodes if n["kind"] == "deputy"}
        deputy_name = names.get(f"deputy:{dossier.scope.deputy_id}", "Todos os parlamentares do recorte")
        st.caption(
            f"{deputy_name} · Anos: {', '.join(map(str, dossier.scope.years))} · "
            f"Categoria: {dossier.scope.category or 'Todas'} · {len(dossier.profiles)} fornecedores no dossiê"
        )
        if dossier.truncated:
            st.warning("Visualização limitada a 50 nós; totais e exportações preservam o recorte completo.")
        store = Store(settings.database)
        payment_text = payment_labels(dossier, store)
        render_graph(graphviz_source(dossier, payment_text), key=f"mapa-{thread}-{dossier.content_hash()}")
        st.caption(
            "Verde claro: parlamentar · verde: fornecedor, com CNPJ e raiz no cartão · areia: sócio/administrador ou registro ambiental · terracota: sanção ou dívida ativa. Sócios e administradores aparecem à direita."
        )
        st.caption(
            "Nas ligações de pagamentos: valor (categorias de gasto daquele parlamentar para o fornecedor no recorte consultado)."
        )
        st.caption(
            "Nomes iguais podem compartilhar um cartão; cada seta permanece ligada ao seu CNPJ. O agrupamento visual não confirma identidade entre empresas ou pessoas. O QSA reflete o cadastro consultado, não um histórico societário."
        )
        render_findings(values)
        if dossier.caveats:
            with st.expander("Ressalvas e limites da pesquisa"):
                for caveat in dossier.caveats:
                    st.write(caveat)
        with st.expander("Explorar ligações e evidências"):
            edge = (
                st.selectbox(
                    "Inspecionar evidências de uma ligação",
                    dossier.relations,
                    format_func=lambda r: relation_caption(r, dossier, payment_text),
                )
                if dossier.relations
                else None
            )
            if edge:
                st.json([e.model_dump() for e in store.evidence(edge.evidence_ids)])
        with st.expander("Valores por fornecedor"):
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "CNPJ": p.cnpj,
                            "Fornecedor": p.name,
                            "Todos os deputados no recorte (R$)": p.total_cents / 100,
                            "Deputado selecionado (R$)": p.selected_deputy_cents / 100
                            if p.selected_deputy_cents is not None
                            else None,
                            "Participação nas despesas do deputado (%)": round(
                                100 * p.selected_deputy_cents / p.deputy_denominator_cents, 2
                            )
                            if p.deputy_denominator_cents and p.deputy_denominator_cents > 0
                            else None,
                            "Participação na CEAP consultada (%)": round(
                                100 * p.total_cents / p.ceap_denominator_cents, 2
                            )
                            if p.ceap_denominator_cents > 0
                            else None,
                            "Parlamentares identificados": len(p.deputy_totals),
                        }
                        for p in dossier.profiles
                    ]
                ),
                width="stretch",
            )
        with st.expander("Perfil, ressalvas e perguntas"):
            st.markdown(markdown(dossier))
        if any(p.source_checks for p in dossier.profiles):
            with st.expander("Bases consultadas por fornecedor"):
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Fornecedor": p.name,
                                "CNPJ": p.cnpj,
                                "Base": check.source,
                                "Resultado": CHECK_LABELS[check.status],
                                "Registros": check.record_count,
                                "Referência da base": ", ".join(check.reference_dates) or "Não informada",
                                "Consulta": check.consulted_at,
                                "Observação": check.reason or check.limitation,
                            }
                            for p in dossier.profiles
                            for check in p.source_checks
                        ]
                    ),
                    width="stretch",
                )
        with st.expander("Auditoria e consenso de prioridade"):
            st.json(
                {
                    "verdict": values.get("verdict"),
                    "semantic_verdict": values.get("semantic_verdict"),
                    "consensus": values.get("consensus"),
                }
            )
        if snapshot["next"] == ["human"]:
            with st.expander("Revisão editorial humana"):
                st.subheader("Revisão editorial humana")
                reviewer = st.text_input("Responsável pela revisão")
                action = st.selectbox(
                    "Decisão",
                    ["approve", "reject", "edit"],
                    format_func=lambda s: {
                        "approve": "Aprovar",
                        "reject": "Rejeitar",
                        "edit": "Editar e reauditar",
                    }[s],
                )
                findings = st.text_area("Achados (uma linha por item)", "\n".join(dossier.findings))
                question_profile = None
                edited_questions = None
                if action == "edit" and dossier.profiles:
                    question_profile = st.selectbox(
                        "Perfil cujas perguntas serão editadas",
                        dossier.profiles,
                        format_func=lambda p: f"{p.name} — {p.cnpj}",
                    )
                    questions_text = st.text_area(
                        "Perguntas de apuração (uma por linha)", "\n".join(question_profile.questions)
                    )
                    edited_questions = {
                        question_profile.cnpj: [q for q in questions_text.splitlines() if q.strip()]
                    }
                comment = st.text_area("Justificativa da revisão")
                if st.button("Registrar decisão e retomar"):
                    try:
                        decision = HumanDecision(
                            action=action,
                            reviewer=reviewer,
                            dossier_hash=dossier.content_hash(),
                            comment=comment,
                            edited_findings=findings.splitlines() if action == "edit" else None,
                            edited_questions=edited_questions,
                        )
                        resume(settings, thread, decision)
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
        st.download_button(
            "Baixar JSON", dossier.model_dump_json(indent=2), "dossier.json", "application/json"
        )
        st.download_button("Baixar Markdown", markdown(dossier), "dossier.md", "text/markdown")
        from mapa_fornecedores.presentation.export import csv_content

        st.download_button("Baixar CSV", csv_content(dossier), "payments.csv", "text/csv")
    render_history(values)
    render_final_summary(values)
