"""Consumidor local da fila; posse e recuperação são decididas pelo runtime."""

from threading import Event

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.runtime import run_next
from mapa_fornecedores.settings import Settings


def sweep(settings: Settings) -> list[dict]:
    store = Store(settings.database)
    with store.connect(readonly=True) as connection:
        # Reviews block the entire thread, including any later queued request.
        threads = connection.execute(
            "SELECT thread_id FROM requests WHERE status IN ('queued','running') "
            "AND thread_id NOT IN (SELECT thread_id FROM requests WHERE status='awaiting_review') "
            "GROUP BY thread_id ORDER BY MIN(created_at),thread_id"
        ).fetchall()
    outcomes = []
    for row in threads:
        thread_id = row["thread_id"]
        try:
            result = run_next(settings, thread_id)
            outcomes.append({"thread_id": thread_id, **{k: v for k, v in result.items() if k != "result"}})
        except Exception as exc:
            # run_next records failure and releases its lease. A bad request must
            # not prevent unrelated threads from advancing. No automatic failed retry.
            outcomes.append({"thread_id": thread_id, "status": "failed", "error_type": type(exc).__name__})
    return outcomes


def consume(settings: Settings, stop: Event, interval: float = 2.0, on_sweep=None):
    if interval <= 0:
        raise ValueError("Intervalo deve ser positivo")
    while not stop.is_set():
        outcomes = sweep(settings)
        if on_sweep:
            on_sweep(outcomes)
        # Interruptible wait: SIGTERM stops polling without abandoning an active run.
        stop.wait(interval)
