"""Demonstração CONTROLADA de erro de um centavo no rascunho e correção pela coordenação."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import mapa_fornecedores.graphs.workflow as module
from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.runtime import run_next, setup_sample, submit
from mapa_fornecedores.settings import Settings

original = module.compose
values = []


def first_draft_fault(*args, **kwargs):
    d = original(*args, **kwargs)
    if not values:
        d.profiles[0].total_cents += 1
    values.append(d.profiles[0].total_cents)
    return d


with TemporaryDirectory(prefix="mapa-correction-") as tmp:
    settings = Settings(data_dir=Path(tmp), mode="dummy")
    setup_sample(settings)
    with patch.object(module, "compose", first_draft_fault):
        submit(
            settings, "controlled-correction", "Mapeie fornecedores", Scope(years=[2024, 2025], deputy_id=101)
        )
        result = run_next(settings, "controlled-correction")
    traces = list((settings.data_dir / "traces").glob("*.jsonl"))
    if traces:
        Path("entregaveis/correcao-controlada-trace.jsonl").write_bytes(traces[0].read_bytes())
    record = {
        "mode": "dummy",
        "fault_injection": True,
        "draft_values_cents": values,
        "status": result["status"],
        "correction_rounds": result["result"]["correction_rounds"],
        "verdict": result["result"]["verdict"],
        "limitation": "Teste controlado, não um incidente espontâneo em produção.",
    }
    Path("entregaveis/correcao-controlada.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print(record)
