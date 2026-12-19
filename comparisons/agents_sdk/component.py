"""Mesmo componente com dois runtimes: coordenação e pesquisa por ferramenta de agente.

No modo dummy os modelos são adaptadores roteirizados, mas os runtimes e ferramentas são reais.
"""

import asyncio
import json
from threading import Lock

from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, RunConfig, Runner, function_tool
from agents.models.interface import Model, ModelResponse
from agents.usage import Usage
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from openai import AsyncOpenAI
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.contracts import stable_id
from mapa_fornecedores.graphs.react import build_react, run_agent


class DummySDKModel(Model):
    async def get_response(
        self, system_instructions, input, model_settings, tools, output_schema, handoffs, tracing, **kwargs
    ):
        values = input if isinstance(input, list) else []
        outputs = [x for x in values if isinstance(x, dict) and x.get("type") == "function_call_output"]
        if outputs:
            text = outputs[-1]["output"]
            if not isinstance(text, str):
                text = json.dumps(text)
            output = [
                ResponseOutputMessage(
                    id="msg-" + stable_id(text)[:16],
                    type="message",
                    role="assistant",
                    status="completed",
                    content=[ResponseOutputText(type="output_text", text=text, annotations=[])],
                )
            ]
        else:
            t = tools[0]
            required = t.params_json_schema.get("required", [])
            args = {key: ("Consulta de teste" if key == "input" else {}) for key in required}
            identity = stable_id([t.name, args, str(input)])[:20]
            output = [
                ResponseFunctionToolCall(
                    id="fc-" + identity,
                    type="function_call",
                    name=t.name,
                    arguments=json.dumps(args),
                    call_id="call-" + identity,
                )
            ]
        return ModelResponse(output=output, usage=Usage(), response_id="dummy")

    async def stream_response(self, *args, **kwargs):
        raise NotImplementedError("PoC dummy mede execução completa, não streaming de tokens")
        yield


def langgraph_component(settings, store, scope, docs, metrics=None, research_service=None):
    cache = {}
    lock = Lock()

    @tool
    def consult_sources() -> dict:
        """Consulta cadastro/QSA, CEIS/CNEP, normas, autos Ibama/ICMBio e dívida ativa PGFN por CNPJ."""
        with lock:
            if not cache:
                cache.update((research_service or Research(settings, store)).run(scope, docs))
            return cache

    specialist = build_react(settings, [consult_sources])
    g = StateGraph(dict)

    def delegate(s):
        out = run_agent(specialist, s["instruction"], config={"callbacks": [metrics]} if metrics else {})
        return {"result": out["outputs"][-1]}

    g.add_node("delegate_to_researcher", delegate)
    g.add_edge(START, "delegate_to_researcher")
    g.add_edge("delegate_to_researcher", END)
    return g.compile().invoke({"instruction": "Pesquise os fornecedores selecionados"})["result"]


async def sdk_component_async(settings, store, scope, docs, metrics=None, research_service=None):
    artifact = {}
    lock = Lock()

    @function_tool
    def consult_sources() -> str:
        """Consulta cadastro/QSA, CEIS/CNEP, normas, autos Ibama/ICMBio e dívida ativa PGFN por CNPJ."""
        with lock:
            if not artifact:
                artifact.update((research_service or Research(settings, store)).run(scope, docs))
        if metrics:
            metrics.tools.append("consult_sources")
        # The original artifact is returned by the component, never reconstructed by model prose.
        return json.dumps(
            {
                "evidence_ids": artifact["evidence_ids"],
                "consulted_companies": list(artifact["research"]),
                "result": "Consultas executadas; resultado integral preservado no artefato",
            },
            ensure_ascii=False,
        )

    if settings.mode == "dummy":
        llm = DummySDKModel()
    else:
        from mapa_fornecedores.adapters.configuration import load_config

        load_config()
        from langsmith.wrappers import wrap_openai

        llm = OpenAIChatCompletionsModel(model=settings.model, openai_client=wrap_openai(AsyncOpenAI()))
    cfg = RunConfig(tracing_disabled=True)
    hooks = metrics.sdk_hooks() if metrics else None
    researcher = Agent(
        name="researcher",
        instructions="Execute consult_sources para o recorte autorizado e confirme a conclusão. Não reescreva o artefato JSON.",
        model=llm,
        tools=[consult_sources],
        model_settings=ModelSettings(temperature=0),
    )
    manager = Agent(
        name="manager",
        instructions="Delegue a pesquisa ao pesquisador e confirme a conclusão. O artefato original é preservado pelo sistema.",
        model=llm,
        tools=[
            researcher.as_tool(
                tool_name="researcher",
                tool_description="Pesquisador especializado de fornecedores",
                run_config=cfg,
                hooks=hooks,
            )
        ],
        model_settings=ModelSettings(temperature=0),
    )
    await Runner.run(
        manager, "Pesquise os fornecedores selecionados", run_config=cfg, max_turns=6, hooks=hooks
    )
    if not artifact.get("evidence_ids") and docs:
        raise ValueError("SDK não executou a consulta de fontes")
    return artifact


def sdk_component(settings, store, scope, docs, metrics=None, research_service=None):
    return asyncio.run(sdk_component_async(settings, store, scope, docs, metrics, research_service))
