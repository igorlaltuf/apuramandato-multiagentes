import json
from pathlib import Path
from uuid import uuid4

import typer
from rich import print

from mapa_fornecedores.contracts import Dossier, HumanDecision, Scope
from mapa_fornecedores.runtime import resume, run_next, setup_sample, state, submit
from mapa_fornecedores.settings import Settings

app = typer.Typer(no_args_is_help=True)


@app.command()
def setup():
    """Prepara dados sintéticos; não carrega dados reais nem consome serviços pagos."""
    settings = Settings()
    if settings.mode != "dummy":
        raise typer.BadParameter("Use MAPA_MODE=dummy para preparar a demonstração")
    print(setup_sample(settings))


@app.command()
def investigate(
    instruction: str,
    deputy: int | None = None,
    years: str = "2024,2025",
    cnpj: str | None = None,
    thread: str = "",
    request_id: str = "",
):
    """Enfileira e executa até o checkpoint de revisão humana."""
    settings = Settings()
    thread = thread or str(uuid4())
    scope = Scope(years=[int(y) for y in years.split(",")], deputy_id=deputy, cnpjs=[cnpj] if cnpj else [])
    submitted = submit(settings, thread, instruction, scope, request_id or None)
    print({"thread": thread, "request": submitted["request_id"]})
    result = run_next(settings, thread)
    print({k: v for k, v in result.items() if k != "result"})
    if "result" in result and "dossier" in result["result"]:
        d = Dossier.model_validate(result["result"]["dossier"])
        from mapa_fornecedores.presentation.export import export

        export(d, settings.data_dir / "exports" / thread)
        print({"review_hash": d.content_hash(), "export": str(settings.data_dir / "exports" / thread)})


@app.command()
def inspect(thread: str):
    print(state(Settings(), thread))


@app.command()
def decide(thread: str, action: str, reviewer: str, comment: str = "", edits: Path | None = None):
    """Registra decisão humana sobre o hash exibido no checkpoint."""
    settings = Settings()
    snapshot = state(settings, thread)
    dossier = Dossier.model_validate(snapshot["values"]["dossier"])
    findings = json.loads(edits.read_text()) if edits else None
    decision = HumanDecision(
        action=action,
        reviewer=reviewer,
        comment=comment,
        dossier_hash=dossier.content_hash(),
        edited_findings=findings,
    )
    result = resume(settings, thread, decision)
    print({"status": result["status"], "request_id": result["request_id"]})
    from mapa_fornecedores.presentation.export import export

    export(Dossier.model_validate(result["result"]["dossier"]), settings.data_dir / "exports" / thread)


@app.command()
def next(thread: str):
    """Executa o próximo pedido da fila após concluir a revisão anterior."""
    result = run_next(Settings(), thread)
    print({k: v for k, v in result.items() if k != "result"})


@app.command()
def worker(once: bool = False, interval: float = typer.Option(2.0, min=0.1)):
    """Consome filas e recupera processos locais mortos; nunca aprova revisões."""
    import signal
    from threading import Event

    from mapa_fornecedores.worker import consume, sweep

    settings = Settings()
    if once:
        print(sweep(settings))
        return
    stop = Event()
    previous = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        previous[sig] = signal.signal(sig, lambda *_: stop.set())
    try:
        consume(settings, stop, interval, on_sweep=lambda rows: print(rows) if rows else None)
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    app()
