"""Servidor A2A SDK 1.4: tarefas e streaming reais, contratos do domínio em artefatos JSON."""

import asyncio
import json
import os
from contextlib import asynccontextmanager

from a2a.helpers.proto_helpers import new_task, new_text_part
from a2a.server.agent_execution import AgentExecutor
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes.agent_card_routes import create_agent_card_routes
from a2a.server.routes.jsonrpc_routes import create_jsonrpc_routes
from a2a.server.tasks import DatabaseTaskStore, TaskUpdater
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill, TaskState
from sqlalchemy.ext.asyncio import create_async_engine
from starlette.applications import Starlette

from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope, stable_id
from mapa_fornecedores.settings import Settings


class ResearchExecutor(AgentExecutor):
    def __init__(self, settings, store):
        self.settings, self.store = settings, store

    async def execute(self, context, event_queue):
        task = context.current_task or new_task(
            context.task_id, context.context_id, TaskState.TASK_STATE_SUBMITTED, history=[context.message]
        )
        if not context.current_task:
            await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.start_work()
        try:
            payload = json.loads(context.get_user_input())
            if "scope" not in payload or not payload.get("cnpjs"):
                await updater.requires_input(
                    updater.new_agent_message(
                        [new_text_part("Informe scope e cnpjs completos para consultar as fontes.")]
                    )
                )
                return
            scope = Scope.model_validate(payload["scope"])
            if payload.get("scope_hash") != stable_id(scope.model_dump()):
                raise ValueError("Hash do escopo divergente")
            result = await asyncio.to_thread(Research(self.settings, self.store).run, scope, payload["cnpjs"])
            result["evidence"] = [e.model_dump() for e in self.store.evidence(result["evidence_ids"])]
            result["scope_hash"] = stable_id(scope.model_dump())
            await updater.add_artifact(
                [new_text_part(json.dumps(result, ensure_ascii=False), media_type="application/json")],
                name="research.json",
            )
            await updater.complete()
        except (ValueError, KeyError) as exc:
            await updater.failed(updater.new_agent_message([new_text_part(str(exc))]))

    async def cancel(self, context, event_queue):
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        await updater.cancel()


def create_app(settings: Settings | None = None, base_url="http://127.0.0.1:8091"):
    settings = settings or Settings()
    store = Store(settings.database)
    card = AgentCard(
        name="Pesquisador de fornecedores da Câmara",
        version="0.1.0",
        description="Cadastro/QSA, CEIS/CNEP, autos Ibama/ICMBio, dívida ativa PGFN e normas CEAP; cobertura e fontes datadas.",
        supported_interfaces=[
            AgentInterface(url=base_url + "/rpc", protocol_binding="JSONRPC", protocol_version="1.0")
        ],
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text/plain"],
        default_output_modes=["application/json"],
        skills=[
            AgentSkill(
                id="research-supplier",
                name="Pesquisar fornecedor por CNPJ",
                description="Recebe recorte e CNPJs; retorna evidências datadas.",
                tags=["CEAP", "cadastro", "documentos", "Ibama", "ICMBio", "PGFN"],
            )
        ],
    )
    # Separate from evidence/checkpoint files: task artifacts and input_required state
    # must survive a serving-process restart as well.
    task_database = (settings.data_dir / "a2a-tasks.db").resolve()
    task_database.parent.mkdir(parents=True, exist_ok=True)
    engine = create_async_engine("sqlite+aiosqlite:///" + str(task_database))
    task_store = DatabaseTaskStore(engine)
    handler = DefaultRequestHandler(ResearchExecutor(settings, store), task_store, card)

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            await engine.dispose()

    app = Starlette(
        routes=[*create_agent_card_routes(card), *create_jsonrpc_routes(handler, "/rpc")],
        lifespan=lifespan,
    )
    app.state.task_store = task_store
    return app


app = create_app(base_url=os.getenv("MAPA_A2A_BASE_URL", "http://127.0.0.1:8091"))
