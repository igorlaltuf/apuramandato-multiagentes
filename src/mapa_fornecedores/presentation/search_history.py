"""Catálogo explícito da interface, com leitura do resultado por pedido salvo."""

import json
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier, now

STATUS_LABELS = {
    "queued": "Na fila",
    "running": "Em andamento",
    "awaiting_review": "Aguardando revisão",
    "approved": "Aprovada",
    "rejected": "Rejeitada",
    "failed": "Falhou",
    "clarification_required": "Precisa de esclarecimento",
    "blocked": "Bloqueada",
}


def remember_search(store: Store, request_id: str):
    with store.connect() as connection:
        connection.execute(
            "INSERT OR IGNORE INTO ui_search_history(request_id,added_at) VALUES (?,?)", (request_id, now())
        )


def previous_searches(store: Store) -> list[dict]:
    with store.connect(readonly=True) as connection:
        rows = connection.execute(
            "SELECT r.request_id,r.thread_id,r.body,r.status,r.created_at "
            "FROM ui_search_history h JOIN requests r ON r.request_id=h.request_id "
            "ORDER BY h.added_at DESC,r.request_id DESC"
        ).fetchall()
    return [
        {
            "request_id": r["request_id"],
            "thread_id": r["thread_id"],
            "question": json.loads(r["body"])["instruction"],
            "status": r["status"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def saved_search(settings, request_id: str) -> dict | None:
    store = Store(settings.database)
    with store.connect(readonly=True) as connection:
        row = connection.execute(
            "SELECT r.* FROM ui_search_history h JOIN requests r ON r.request_id=h.request_id "
            "WHERE h.request_id=?",
            (request_id,),
        ).fetchone()
    if row is None:
        return None
    values = json.loads(row["result"]) if row["result"] else {}
    snapshot = {"values": values, "next": []}
    if row["status"] == "awaiting_review" and values.get("dossier"):
        from mapa_fornecedores.runtime import state

        live = state(settings, row["thread_id"])
        current = live["values"].get("dossier")
        if (
            live["next"] == ["human"]
            and current
            and (
                Dossier.model_validate(current).content_hash()
                == Dossier.model_validate(values["dossier"]).content_hash()
            )
        ):
            snapshot["next"] = ["human"]
    return {
        "thread_id": row["thread_id"],
        "status": row["status"],
        "snapshot": snapshot,
        "question": json.loads(row["body"])["instruction"],
    }


@st.dialog("Histórico de pesquisas anteriores", width="large")
def show_previous_searches(settings):
    searches = previous_searches(Store(settings.database))
    if not searches:
        st.write("As pesquisas feitas por esta interface aparecerão aqui.")
        return
    st.caption("Abra um resultado salvo para rever o mapa, os achados e o resumo.")
    for search in searches:
        with st.container(border=True):
            st.write(search["question"])
            date = datetime.fromisoformat(search["created_at"]).astimezone(ZoneInfo("America/Sao_Paulo"))
            st.caption(
                date.strftime("%d/%m/%Y às %H:%M")
                + " · "
                + STATUS_LABELS.get(search["status"], search["status"])
            )
            if st.button("Abrir resultado", key=f"open-saved-{search['request_id']}"):
                st.session_state.thread = search["thread_id"]
                st.query_params["thread"] = search["thread_id"]
                st.query_params["request"] = search["request_id"]
                st.rerun()
