import json
import os
import re
import socket
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from mapa_fornecedores.adapters.ingest import import_payments
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier, Envelope, HumanDecision, Scope, now, stable_id
from mapa_fornecedores.graphs.workflow import build_workflow
from mapa_fornecedores.settings import Settings


def setup_sample(settings: Settings):
    store = Store(settings.database)
    manifest = json.loads((settings.sample_dir / "manifest.json").read_text())
    return import_payments(
        store,
        settings.sample_dir / "payments.csv",
        mode=manifest["mode"],
        source=manifest["source"],
        coverage=manifest["coverage"],
        reference_date=manifest["reference_date"],
    )


@contextmanager
def workflow(settings: Settings, version="v3"):
    if settings.mode == "integrated":
        from mapa_fornecedores.adapters.configuration import load_config

        load_config()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(settings.database)
    with sqlite3.connect(settings.checkpoints, check_same_thread=False) as connection:
        saver = SqliteSaver(connection)
        graph = build_workflow(settings, store, checkpointer=saver, version=version)
        yield graph, store


def config(thread_id, trace_path=None):
    from mapa_fornecedores.adapters.tracing import LocalTracer

    return {
        "callbacks": [LocalTracer(trace_path)] if trace_path else [],
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 80,
        "tags": ["mapa-fornecedores"],
        "metadata": {"thread_id": thread_id},
    }


def submit(
    settings: Settings, thread_id: str, instruction: str, scope: Scope, request_id: str | None = None
) -> dict:
    store = Store(settings.database)
    request_id = request_id or str(uuid4())
    for identifier in [thread_id, request_id]:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", identifier):
            raise ValueError("Identificador deve usar letras, números, hífen ou sublinhado")
    body = json.dumps(
        {"instruction": instruction, "scope": scope.model_dump(), "thread_id": thread_id},
        ensure_ascii=False,
        sort_keys=True,
    )
    with store.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        previous = c.execute("SELECT * FROM requests WHERE request_id=?", (request_id,)).fetchone()
        if previous:
            if previous["body"] != body:
                raise ValueError("request_id já usado para outro pedido")
            return dict(previous)
        c.execute(
            "INSERT INTO requests VALUES (?,?,?,?,?,?)", (request_id, thread_id, body, "queued", now(), None)
        )
    return {"request_id": request_id, "thread_id": thread_id, "status": "queued"}


def process_identity(pid: int) -> str | None:
    try:
        # Linux local runtime: boot and process start avoid PID-reuse false positives.
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        stat = Path(f"/proc/{pid}/stat").read_text()
        started = stat.rsplit(")", 1)[1].split()[19]
        return f"{socket.gethostname()}:{boot}:{started}"
    except (FileNotFoundError, ProcessLookupError):
        return None


def lease_is_live(lease) -> bool:
    if lease is None:
        return False
    # Never steal work owned by another host; the Platform handles distributed leases.
    if not lease["owner_identity"].startswith(socket.gethostname() + ":"):
        return True
    return process_identity(lease["owner_pid"]) == lease["owner_identity"]


def run_next(settings: Settings, thread_id: str, on_event=None) -> dict:
    store = Store(settings.database)
    recovering = False
    with store.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        active = c.execute(
            "SELECT request_id,status FROM requests WHERE thread_id=? "
            "AND status IN ('running','awaiting_review')",
            (thread_id,),
        ).fetchone()
        if active:
            if active["status"] == "awaiting_review":
                return dict(active)
            lease = c.execute(
                "SELECT * FROM request_leases WHERE request_id=?", (active["request_id"],)
            ).fetchone()
            if lease_is_live(lease):
                return dict(active)
            recovering = True
            row = dict(
                c.execute("SELECT * FROM requests WHERE request_id=?", (active["request_id"],)).fetchone()
            )
        else:
            row = c.execute(
                "SELECT * FROM requests WHERE thread_id=? AND status='queued' "
                "ORDER BY created_at,request_id LIMIT 1",
                (thread_id,),
            ).fetchone()
        if not row:
            return {"status": "empty"}
        row = dict(row)
        c.execute("UPDATE requests SET status='running' WHERE request_id=?", (row["request_id"],))
        c.execute(
            "INSERT OR REPLACE INTO request_leases VALUES (?,?,?)",
            (row["request_id"], os.getpid(), process_identity(os.getpid())),
        )
    try:
        with workflow(settings) as (graph, _):
            snapshot_before = graph.get_state(config(thread_id))
            if recovering and snapshot_before.next == ("human",):
                with store.connect() as c:
                    c.execute(
                        "UPDATE requests SET status='awaiting_review' WHERE request_id=?",
                        (row["request_id"],),
                    )
                    c.execute("DELETE FROM request_leases WHERE request_id=?", (row["request_id"],))
                return {"request_id": row["request_id"], "status": "awaiting_review", "recovered": True}
            payload = None if recovering and snapshot_before.next else json.loads(row["body"])
            for event in graph.stream(
                payload,
                config(thread_id, settings.data_dir / "traces" / (row["request_id"] + ".jsonl")),
                stream_mode="updates",
            ):
                if on_event:
                    on_event(event)
            snapshot = graph.get_state(config(thread_id))
            out = snapshot.values
            status = "awaiting_review" if snapshot.next else out.get("status", "completed")
            result = {k: v for k, v in out.items() if k != "__interrupt__"}
        with store.connect() as c:
            c.execute(
                "UPDATE requests SET status=?,result=? WHERE request_id=?",
                (status, json.dumps(result, ensure_ascii=False), row["request_id"]),
            )
        with store.connect() as c:
            c.execute("DELETE FROM request_leases WHERE request_id=?", (row["request_id"],))
        store.event(thread_id, "run_status", {"request_id": row["request_id"], "status": status})
        return {"request_id": row["request_id"], "status": status, "result": result}
    except Exception as exc:
        with store.connect() as c:
            c.execute("UPDATE requests SET status='failed' WHERE request_id=?", (row["request_id"],))
            c.execute("DELETE FROM request_leases WHERE request_id=?", (row["request_id"],))
        store.event(thread_id, "failure", {"request_id": row["request_id"], "type": type(exc).__name__})
        raise


def resume(settings: Settings, thread_id: str, decision: HumanDecision) -> dict:
    store = Store(settings.database)
    # Reject invalid decisions before Command(resume) persists their resume value.
    snapshot = state(settings, thread_id)
    if not snapshot["next"] or not snapshot["values"].get("dossier"):
        raise ValueError("Não há revisão humana pendente nesta conversa")
    current = Dossier.model_validate(snapshot["values"]["dossier"])
    if decision.dossier_hash != current.content_hash():
        raise ValueError("Decisão pertence a outra versão do dossiê")
    if decision.action == "approve" and snapshot["values"]["verdict"]["outcome"] != "PASS":
        raise ValueError("Auditoria bloqueante: corrija o dossiê antes de aprovar")
    if decision.action == "approve":
        from mapa_fornecedores.domain.dossier import verify

        current_check = verify(store, current, current.scope, current.instruction)
        if current_check.outcome != "PASS":
            raise ValueError(
                "Revalidação bloqueante do pedido e das evidências: " + "; ".join(current_check.issues)
            )
    if decision.action == "edit" and decision.edited_findings is None and decision.edited_questions is None:
        raise ValueError("Edição precisa incluir findings")
    with store.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute(
            "SELECT request_id FROM requests WHERE thread_id=? AND status='awaiting_review'", (thread_id,)
        ).fetchone()
        if not row:
            raise ValueError("Não há revisão humana pendente nesta conversa")
        c.execute("UPDATE requests SET status='running' WHERE request_id=?", (row["request_id"],))
        c.execute(
            "INSERT OR REPLACE INTO request_leases VALUES (?,?,?)",
            (row["request_id"], os.getpid(), process_identity(os.getpid())),
        )
    try:
        with workflow(settings) as (graph, _):
            out = graph.invoke(
                Command(resume=decision.model_dump()),
                config(thread_id, settings.data_dir / "traces" / (row["request_id"] + ".jsonl")),
            )
            status = "awaiting_review" if graph.get_state(config(thread_id)).next else out["status"]
            result = {k: v for k, v in out.items() if k != "__interrupt__"}
        with store.connect() as c:
            c.execute(
                "UPDATE requests SET status=?,result=? WHERE request_id=?",
                (status, json.dumps(result, ensure_ascii=False), row["request_id"]),
            )
        with store.connect() as c:
            c.execute("DELETE FROM request_leases WHERE request_id=?", (row["request_id"],))
        store.event(thread_id, "human_decision", decision.model_dump())
        return {"request_id": row["request_id"], "status": status, "result": result}
    except Exception:
        with store.connect() as c:
            c.execute("UPDATE requests SET status='awaiting_review' WHERE request_id=?", (row["request_id"],))
        raise


def revise_editorial(
    settings: Settings,
    thread_id: str,
    *,
    expected_hash: str,
    edited_questions: dict[str, list[str]],
    reason: str,
    reaudit_only: bool = False,
) -> dict:
    """Revisão assistida de perguntas: reauditada, sem registrar decisão humana ou aprovação."""
    store = Store(settings.database)
    snapshot = state(settings, thread_id)
    if snapshot["next"] != ["human"] or not snapshot["values"].get("dossier"):
        raise ValueError("Não há dossiê pendente de revisão nesta conversa")
    current = Dossier.model_validate(snapshot["values"]["dossier"])
    if current.content_hash() != expected_hash:
        raise ValueError("Revisão pertence a outra versão do dossiê")
    if not reason.strip() or (not edited_questions and not reaudit_only):
        raise ValueError("Revisão precisa de motivo e perguntas editadas")
    if reaudit_only and edited_questions:
        raise ValueError("Reauditoria isolada não pode editar perguntas")
    allowed = {p.cnpj for p in current.profiles}
    if not set(edited_questions).issubset(allowed):
        raise ValueError("Revisão inclui CNPJ fora do dossiê")
    for questions in edited_questions.values():
        if (
            not isinstance(questions, list)
            or not questions
            or any(not isinstance(q, str) or not q.strip() for q in questions)
        ):
            raise ValueError("Perguntas editadas devem ser uma lista de textos não vazios")
    revised = current.model_copy(deep=True)
    from mapa_fornecedores.domain.dossier import compose

    canonical = compose(
        store,
        current.instruction,
        current.scope,
        snapshot["values"]["analysis"],
        snapshot["values"]["research"],
        current.evidence_ids,
        current.revision,
    )
    if not reaudit_only:
        revised.caveats = list(dict.fromkeys(current.caveats + canonical.caveats))
    for profile in revised.profiles:
        if profile.cnpj in edited_questions:
            profile.questions = edited_questions[profile.cnpj]
    if revised.content_hash() == current.content_hash() and not reaudit_only:
        raise ValueError("Revisão não altera as perguntas")
    if not reaudit_only:
        revised.revision += 1
    revised.status = "review"
    revision = {
        "actor": "assistant",
        "operation": "reaudit" if reaudit_only else "edit",
        "reason": reason,
        "human_decision_recorded": False,
        "previous_hash": expected_hash,
        "revised_hash": revised.content_hash(),
        "revision": revised.revision,
        "edited_questions": edited_questions,
        "added_caveats": [c for c in revised.caveats if c not in current.caveats],
    }
    task = f"editor:{revised.revision}"
    scope_hash = stable_id(revised.scope.model_dump())
    events = [
        Envelope(
            sender="supervisor",
            recipient="editor",
            task_id=task,
            scope_hash=scope_hash,
            status="pending",
            payload={"scope": revised.scope.model_dump(), "origin": "assisted_edit", "reason": reason},
        ),
        Envelope(
            sender="editor",
            recipient="supervisor",
            task_id=task,
            scope_hash=scope_hash,
            status="done",
            evidence_ids=revised.evidence_ids,
            payload={"fields": ["dossier"], "origin": "assisted_edit", "actor": "assistant"},
        ),
    ]
    if reaudit_only:
        from mapa_fornecedores.evaluation.semantic import AUDIT_PROMPT_HASH

        events = [
            Envelope(
                sender="supervisor",
                recipient="auditor",
                task_id=f"auditor:{revised.revision}",
                scope_hash=scope_hash,
                status="pending",
                payload={
                    "scope": revised.scope.model_dump(),
                    "reason": reason,
                    "reaudit": True,
                    "candidate_hash": current.content_hash(),
                    "audit_prompt_hash": AUDIT_PROMPT_HASH,
                },
            )
        ]
    with store.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT request_id FROM requests WHERE thread_id=? AND status='awaiting_review'", (thread_id,)
        ).fetchone()
        if not row:
            raise ValueError("Não há revisão pendente ou outra execução assumiu o pedido")
        connection.execute("UPDATE requests SET status='running' WHERE request_id=?", (row["request_id"],))
        connection.execute(
            "INSERT OR REPLACE INTO request_leases VALUES (?,?,?)",
            (row["request_id"], os.getpid(), process_identity(os.getpid())),
        )
    try:
        with workflow(settings) as (graph, _):
            cfg = config(thread_id, settings.data_dir / "traces" / (row["request_id"] + ".jsonl"))
            # Continue from the edited candidate through the normal supervisor/auditor edges.
            graph.update_state(
                cfg,
                {
                    "dossier": revised.model_dump(),
                    "revision": revised.revision,
                    "verdict": {"outcome": "PENDING", "issues": [], "evidence_ids": []},
                    "semantic_verdict": None,
                    "consensus": None,
                    "human_decision": None,
                    "correction_rounds": 0,
                    "status": "running",
                    "events": [e.model_dump() for e in events],
                    **({"next": "auditor"} if reaudit_only else {}),
                },
                as_node="supervisor" if reaudit_only else "editor",
            )
            store.event(thread_id, "editorial_reaudit" if reaudit_only else "editorial_revision", revision)
            out = graph.invoke(None, cfg)
            status = "awaiting_review" if graph.get_state(cfg).next else out["status"]
            result = {k: v for k, v in out.items() if k != "__interrupt__"}
        with store.connect() as connection:
            connection.execute(
                "UPDATE requests SET status=?,result=? WHERE request_id=?",
                (status, json.dumps(result, ensure_ascii=False), row["request_id"]),
            )
            connection.execute("DELETE FROM request_leases WHERE request_id=?", (row["request_id"],))
        return {"request_id": row["request_id"], "status": status, "result": result, "revision": revision}
    except Exception as exc:
        # If a node failed after the edit, the worker can recover the pending graph without inventing a review.
        with store.connect() as connection:
            connection.execute("DELETE FROM request_leases WHERE request_id=?", (row["request_id"],))
        store.event(thread_id, "editorial_revision_failure", {"error_type": type(exc).__name__})
        raise


def state(settings, thread_id):
    with workflow(settings) as (graph, _):
        snapshot = graph.get_state(config(thread_id))
        return {
            "next": list(snapshot.next),
            "values": snapshot.values,
            "interrupts": [i.value for task in snapshot.tasks for i in task.interrupts],
        }
