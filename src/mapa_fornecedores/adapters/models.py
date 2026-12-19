from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

from mapa_fornecedores.settings import Settings


class DummyToolModel(BaseChatModel):
    """Modelo roteirizado de teste: não constitui evidência de raciocínio de LLM."""

    tool_names: list[str] = Field(default_factory=list)

    @property
    def _llm_type(self):
        return "dummy-deterministic-tool-model"

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"tool_names": [t.name for t in tools]})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any):
        from langchain_core.messages import HumanMessage

        latest = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1)
        done = {m.name for m in messages[latest + 1 :] if isinstance(m, ToolMessage)}
        next_tool = next((t for t in self.tool_names if t not in done), None)
        message = (
            AIMessage(content="", tool_calls=[{"id": f"call-{next_tool}", "name": next_tool, "args": {}}])
            if next_tool
            else AIMessage(
                content="Demonstração determinística: ferramentas executadas; consultar evidências."
            )
        )
        return ChatResult(generations=[ChatGeneration(message=message)])


def model(settings: Settings):
    if settings.mode == "dummy":
        return DummyToolModel()
    from mapa_fornecedores.adapters.configuration import load_config

    load_config()
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=settings.model, temperature=0, timeout=40, max_retries=1)
