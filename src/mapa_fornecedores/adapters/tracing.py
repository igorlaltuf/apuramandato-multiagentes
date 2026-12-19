"""Trace local sanitizado; complemento de diagnóstico, não substitui evidência LangSmith."""

import json
from pathlib import Path
from threading import Lock

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.errors import GraphInterrupt

from mapa_fornecedores.contracts import now


class LocalTracer(BaseCallbackHandler):
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = Lock()

    def record(self, event, run_id, parent_run_id=None, **data):
        line = {
            "timestamp": now(),
            "event": event,
            "run_id": str(run_id),
            "parent_run_id": str(parent_run_id) if parent_run_id else None,
            **data,
        }
        with self.lock, self.path.open("a") as f:
            f.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")

    def on_chain_start(self, serialized, inputs, *, run_id, parent_run_id=None, **kwargs):
        self.record(
            "chain_start",
            run_id,
            parent_run_id,
            name=kwargs.get("name") or (serialized or {}).get("name"),
            input_fields=list(inputs) if isinstance(inputs, dict) else type(inputs).__name__,
            scope=inputs.get("scope") if isinstance(inputs, dict) else None,
        )

    def on_chain_end(self, outputs, *, run_id, parent_run_id=None, **kwargs):
        self.record(
            "chain_end",
            run_id,
            parent_run_id,
            output_fields=list(outputs) if isinstance(outputs, dict) else type(outputs).__name__,
        )

    def on_chain_error(self, error, *, run_id, parent_run_id=None, **kwargs):
        self.record(
            "chain_interrupt" if isinstance(error, GraphInterrupt) else "chain_error",
            run_id,
            parent_run_id,
            error_type=type(error).__name__,
        )

    def on_tool_start(self, serialized, input_str, *, run_id, parent_run_id=None, **kwargs):
        self.record(
            "tool_start", run_id, parent_run_id, name=serialized.get("name"), input_length=len(input_str)
        )

    def on_tool_end(self, output, *, run_id, parent_run_id=None, **kwargs):
        self.record("tool_end", run_id, parent_run_id)

    def on_tool_error(self, error, *, run_id, parent_run_id=None, **kwargs):
        self.record("tool_error", run_id, parent_run_id, error_type=type(error).__name__)
