from concurrent.futures import ThreadPoolExecutor

import pytest

from mapa_fornecedores.contracts import Dossier, HumanDecision, Scope
from mapa_fornecedores.runtime import resume, revise_editorial, run_next, state, submit


def pending(settings, thread="test"):
    submit(settings, thread, "Mapeie fornecedores", Scope(years=[2024, 2025], deputy_id=101))
    out = run_next(settings, thread)
    assert out["status"] == "awaiting_review"
    assert out["result"]["verdict"]["outcome"] == "PASS"
    return Dossier.model_validate(out["result"]["dossier"])


def test_supervisor_real_tool_execution_and_restart(settings):
    dossier = pending(settings)
    snapshot = state(settings, "test")  # opens a new graph and connection
    assert snapshot["next"] == ["human"]
    events = snapshot["values"]["events"]
    assert any(e.get("sender") == "supervisor" and e.get("recipient") == "analyst" for e in events)
    assert any(e.get("sender") == "researcher" and e.get("status") == "done" for e in events)
    out = resume(
        settings,
        "test",
        HumanDecision(action="approve", reviewer="Pessoa revisora", dossier_hash=dossier.content_hash()),
    )
    assert out["status"] == "approved"
    assert state(settings, "test")["next"] == []
    assert state(settings, "other")["values"] == {}


def test_reject_and_stale_approval(settings):
    dossier = pending(settings)
    with pytest.raises(ValueError, match="outra versão"):
        resume(settings, "test", HumanDecision(action="approve", reviewer="Revisor", dossier_hash="bad"))
    out = resume(
        settings,
        "test",
        HumanDecision(action="reject", reviewer="Revisor", dossier_hash=dossier.content_hash()),
    )
    assert out["status"] == "rejected"


def test_fifo_two_messages_do_not_overwrite_current_scope(settings):
    scope = Scope(years=[2024, 2025], deputy_id=101)
    submit(settings, "queue", "Primeiro", scope, request_id="first")
    submit(settings, "queue", "Segundo", Scope(years=[2024], deputy_id=202), request_id="second")
    out = run_next(settings, "queue")
    assert out["request_id"] == "first"
    assert run_next(settings, "queue")["status"] == "awaiting_review"
    assert state(settings, "queue")["values"]["instruction"] == "Primeiro"
    d = Dossier.model_validate(out["result"]["dossier"])
    resume(
        settings, "queue", HumanDecision(action="reject", reviewer="Revisor", dossier_hash=d.content_hash())
    )
    second = run_next(settings, "queue")
    assert second["request_id"] == "second"
    assert second["result"]["scope"]["years"] == [2024]
    assert second["result"]["instruction"] == "Segundo"
    assert second["result"]["dossier"]["scope"]["deputy_id"] == 202


def test_idempotent_request_and_concurrent_claim(settings):
    scope = Scope(years=[2024], deputy_id=101)
    a = submit(settings, "concurrent", "Mapeie", scope, request_id="same")
    b = submit(settings, "concurrent", "Mapeie", scope, request_id="same")
    assert a["request_id"] == b["request_id"]
    with pytest.raises(ValueError):
        submit(settings, "concurrent", "Outro", scope, request_id="same")
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: run_next(settings, "concurrent"), range(2)))
    assert all(r["request_id"] == "same" for r in results)
    assert sum("result" in r for r in results) == 1


def test_human_question_edit_is_preserved_and_reaudited(settings):
    dossier = pending(settings)
    doc = dossier.profiles[0].cnpj
    out = resume(
        settings,
        "test",
        HumanDecision(
            action="edit",
            reviewer="Editora",
            dossier_hash=dossier.content_hash(),
            edited_questions={doc: ["Quais contratos comprovam este serviço?"]},
        ),
    )
    assert out["status"] == "awaiting_review"
    revised = Dossier.model_validate(out["result"]["dossier"])
    assert revised.revision == 2
    assert revised.profiles[0].questions == ["Quais contratos comprovam este serviço?"]
    assert out["result"]["verdict"]["outcome"] == "PASS"
    assert revised.content_hash() != dossier.content_hash()


def test_empty_result_is_completed_not_infinite_research(settings):
    submit(settings, "empty", "Deputado sem registros", Scope(years=[2024, 2025], deputy_id=999))
    result = run_next(settings, "empty")
    assert result["status"] == "awaiting_review"
    assert result["result"]["dossier"]["profiles"] == []
    assert result["result"]["research"] == {}
    assert result["result"]["verdict"]["outcome"] == "PASS"


def test_assisted_revision_reaudits_without_fabricating_human_decision(settings, store):
    dossier = pending(settings)
    cnpj = dossier.profiles[0].cnpj
    result = revise_editorial(
        settings,
        "test",
        expected_hash=dossier.content_hash(),
        edited_questions={cnpj: ["A que objeto e período se referem os pagamentos registrados?"]},
        reason="Edição assistida autorizada para vincular perguntas aos pagamentos",
    )
    revised = Dossier.model_validate(result["result"]["dossier"])
    assert revised.revision == dossier.revision + 1
    assert revised.profiles[0].questions != dossier.profiles[0].questions
    assert revised.findings == dossier.findings and revised.evidence_ids == dossier.evidence_ids
    assert revised.profiles[0].source_checks == dossier.profiles[0].source_checks
    assert result["status"] == "awaiting_review" and result["result"]["verdict"]["outcome"] == "PASS"
    assert result["result"]["human_decision"] is None
    assert state(settings, "test")["next"] == ["human"]
    with store.connect(readonly=True) as connection:
        assert (
            connection.execute("SELECT COUNT(*) FROM events WHERE event='human_decision'").fetchone()[0] == 0
        )
        assert (
            connection.execute("SELECT COUNT(*) FROM events WHERE event='editorial_revision'").fetchone()[0]
            == 1
        )
    from mapa_fornecedores.evaluation.coordination import assess_coordination

    protocol = assess_coordination(result["result"], revised.scope, store.evidence(revised.evidence_ids))
    assert protocol["step"] == protocol["trajectory"] == 1, protocol
    # The user can still approve only the new hash, after the normal audit and consensus.
    with pytest.raises(ValueError, match="outra versão"):
        resume(
            settings,
            "test",
            HumanDecision(action="approve", reviewer="Pessoa", dossier_hash=dossier.content_hash()),
        )


@pytest.mark.parametrize("fault", ["stale_hash", "wrong_cnpj", "empty_questions"])
def test_invalid_assisted_edit_preserves_checkpoint(settings, store, fault):
    dossier = pending(settings)
    changes = {dossier.profiles[0].cnpj: ["Qual documento descreve o objeto?"]}
    expected_hash = dossier.content_hash()
    if fault == "stale_hash":
        expected_hash = "stale"
    elif fault == "wrong_cnpj":
        changes = {"00000000000000": ["Qual documento?"]}
    else:
        changes[dossier.profiles[0].cnpj] = []
    with pytest.raises(ValueError):
        revise_editorial(
            settings,
            "test",
            expected_hash=expected_hash,
            edited_questions=changes,
            reason="Revisão autorizada",
        )
    after = state(settings, "test")
    assert after["next"] == ["human"]
    assert Dossier.model_validate(after["values"]["dossier"]).content_hash() == dossier.content_hash()
    with store.connect(readonly=True) as connection:
        assert (
            connection.execute("SELECT status FROM requests WHERE thread_id='test'").fetchone()[0]
            == "awaiting_review"
        )


def test_explicit_reaudit_preserves_candidate_and_human_gate(settings, store):
    dossier = pending(settings)
    result = revise_editorial(
        settings,
        "test",
        expected_hash=dossier.content_hash(),
        edited_questions={},
        reason="Reavaliar com novo contrato de apontamentos",
        reaudit_only=True,
    )
    revised = Dossier.model_validate(result["result"]["dossier"])
    assert revised.content_hash() == dossier.content_hash() and revised.revision == dossier.revision
    assert state(settings, "test")["next"] == ["human"] and result["result"]["human_decision"] is None
    from mapa_fornecedores.evaluation.coordination import assess_coordination

    protocol = assess_coordination(result["result"], revised.scope, store.evidence(revised.evidence_ids))
    assert protocol["step"] == protocol["trajectory"] == 1, protocol
    with store.connect(readonly=True) as connection:
        assert (
            connection.execute("SELECT COUNT(*) FROM events WHERE event='editorial_reaudit'").fetchone()[0]
            == 1
        )
        assert (
            connection.execute("SELECT COUNT(*) FROM events WHERE event='human_decision'").fetchone()[0] == 0
        )


def test_crashed_process_recovers_checkpoint_and_request(settings):
    import os
    import subprocess
    import sys

    submit(
        settings,
        "crash",
        "Mapeie fornecedores",
        Scope(years=[2024, 2025], deputy_id=101),
        request_id="crashed-request",
    )
    code = """
import os
from mapa_fornecedores.runtime import run_next
from mapa_fornecedores.settings import Settings
def stop(event):
    if 'analyst' in event:
        os._exit(77)
run_next(Settings(), 'crash', on_event=stop)
"""
    env = {
        **os.environ,
        "MAPA_MODE": "dummy",
        "MAPA_DATA_DIR": str(settings.data_dir),
        "MAPA_SAMPLE_DIR": str(settings.sample_dir.resolve()),
    }
    process = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, timeout=30)
    assert process.returncode == 77
    from mapa_fornecedores.worker import sweep

    result = sweep(settings)[0]
    assert result["thread_id"] == "crash"
    assert result["status"] == "awaiting_review"
    assert result["request_id"] == "crashed-request"
    assert state(settings, "crash")["values"]["verdict"]["outcome"] == "PASS"
