"""Consumo observado, sem estimar preços nem misturar tokens com latência."""

from threading import Lock

from agents import RunHooks
from langchain_core.callbacks import BaseCallbackHandler


class UsageMeter(BaseCallbackHandler):
    def __init__(self):
        self.lock = Lock()
        self.calls = []
        self.tools = []
        self.seen = set()

    def add(self, input_tokens, output_tokens, source):
        with self.lock:
            self.calls.append(
                {
                    "input_tokens": int(input_tokens or 0),
                    "output_tokens": int(output_tokens or 0),
                    "source": source,
                }
            )

    def on_llm_end(self, response, **kwargs):
        run_id = kwargs.get("run_id")
        with self.lock:
            if run_id in self.seen:
                return
            self.seen.add(run_id)
        for group in response.generations:
            for generation in group:
                usage = getattr(getattr(generation, "message", None), "usage_metadata", None)
                if usage:
                    self.add(usage.get("input_tokens"), usage.get("output_tokens"), "langchain_callback")

    def on_tool_start(self, serialized, input_str, **kwargs):
        with self.lock:
            self.tools.append(serialized.get("name"))

    def sdk_hooks(self):
        meter = self

        class Hooks(RunHooks):
            async def on_llm_end(self, context, agent, response):
                meter.add(response.usage.input_tokens, response.usage.output_tokens, f"sdk:{agent.name}")

        return Hooks()

    def report(self):
        return {
            "model_calls_with_usage": len(self.calls),
            "input_tokens": sum(c["input_tokens"] for c in self.calls),
            "output_tokens": sum(c["output_tokens"] for c in self.calls),
            "tool_calls": self.tools,
            "calls": self.calls,
            "cost": None,
            "cost_reason": "Preço monetário não consultado; tokens observados preservados",
        }
