from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.runtime import run_next, submit
from mapa_fornecedores.worker import sweep


def test_worker_preserves_review_and_advances_independent_thread(settings, store):
    scope = Scope(years=[2024], deputy_id=101)
    submit(settings, "review", "Mapeie", scope, request_id="first")
    run_next(settings, "review")
    submit(settings, "review", "Mapeie de novo", scope, request_id="second")
    submit(settings, "other", "Mapeie", scope, request_id="third")
    outcomes = sweep(settings)
    assert [(r["thread_id"], r["status"]) for r in outcomes] == [("other", "awaiting_review")]
    with store.connect() as c:
        statuses = {r["request_id"]: r["status"] for r in c.execute("SELECT * FROM requests")}
    assert statuses == {"first": "awaiting_review", "second": "queued", "third": "awaiting_review"}
    assert sweep(settings) == []


def test_worker_does_not_steal_live_owner(settings, store):
    import os

    from mapa_fornecedores.runtime import process_identity

    submit(settings, "live", "Mapeie", Scope(years=[2024]), request_id="live-request")
    with store.connect() as c:
        c.execute("UPDATE requests SET status='running' WHERE request_id='live-request'")
        c.execute(
            "INSERT INTO request_leases VALUES (?,?,?)",
            ("live-request", os.getpid(), process_identity(os.getpid())),
        )
    assert sweep(settings) == [{"thread_id": "live", "request_id": "live-request", "status": "running"}]
    with store.connect() as c:
        assert c.execute("SELECT COUNT(*) FROM evidence").fetchone()[0] == 0


def test_worker_command_consumes_queue_in_separate_process(settings, store):
    import os
    import subprocess
    import sys

    submit(settings, "cli-worker", "Mapeie fornecedores", Scope(years=[2024], deputy_id=101))
    run = subprocess.run(
        [sys.executable, "-m", "mapa_fornecedores.cli", "worker", "--once"],
        env={
            **os.environ,
            "MAPA_MODE": "dummy",
            "MAPA_DATA_DIR": str(settings.data_dir),
            "MAPA_SAMPLE_DIR": str(settings.sample_dir.resolve()),
            "LANGSMITH_TRACING": "false",
        },
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert run.returncode == 0, run.stderr
    with store.connect() as c:
        row = c.execute("SELECT status FROM requests WHERE thread_id='cli-worker'").fetchone()
    assert row["status"] == "awaiting_review"
