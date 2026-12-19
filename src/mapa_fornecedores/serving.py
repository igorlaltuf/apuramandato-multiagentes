"""LangServe para operação local de um revisor, com o runtime/checkpoint existentes."""

import asyncio
import json
import secrets
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Path
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langchain_core.runnables import Runnable, RunnableConfig
from langserve import add_routes
from langsmith import traceable
from pydantic import Field, StringConstraints

from mapa_fornecedores import runtime
from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Contract, Dossier, HumanDecision, Scope
from mapa_fornecedores.settings import Settings

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]


class InvestigateRequest(Contract):
    thread_id: Identifier
    request_id: Identifier
    instruction: str = Field(min_length=1, max_length=6000)
    scope: Scope


class ServingResponse(Contract):
    thread_id: str
    request_id: str | None = None
    status: str
    node: str | None = None
    dossier: Dossier | None = None
    dossier_hash: str | None = None
    next: list[str] = Field(default_factory=list)
    verdict: dict | None = None
    semantic_verdict: dict | None = None
    request_resolution: dict | None = None


class ServingConflict(ValueError):
    pass


def response(settings: Settings, thread_id: str, request_id=None) -> ServingResponse:
    snapshot = runtime.state(settings, thread_id)
    values = snapshot["values"]
    return project_response(thread_id, request_id, values, snapshot["next"])


def project_response(thread_id, request_id, values, next_nodes=()) -> ServingResponse:
    dossier = Dossier.model_validate(values["dossier"]) if values.get("dossier") else None
    return ServingResponse(
        thread_id=thread_id,
        request_id=request_id,
        status=values.get("status", "empty"),
        next=list(next_nodes),
        dossier=dossier,
        dossier_hash=dossier.content_hash() if dossier else None,
        verdict=values.get("verdict"),
        semantic_verdict=values.get("semantic_verdict"),
        request_resolution=values.get("request_resolution"),
    )


class InvestigationRunnable(Runnable[InvestigateRequest, ServingResponse]):
    def __init__(self, settings: Settings):
        self.settings = settings

    @traceable(
        name="langserve-investigation",
        tags=["local-serving", "single-operator"],
        process_inputs=lambda value: {
            "thread_id": InvestigateRequest.model_validate(value["input"]).thread_id,
            "scope": InvestigateRequest.model_validate(value["input"]).scope.model_dump(),
        },
    )
    def execute(self, input, on_event=None):
        request = InvestigateRequest.model_validate(input)
        try:
            previous = runtime.submit(
                self.settings,
                request.thread_id,
                request.instruction,
                request.scope,
                request_id=request.request_id,
            )
        except ValueError as exc:
            raise ServingConflict("Identificador já utilizado para outro pedido") from exc
        if previous["status"] in {"approved", "rejected"} and previous.get("result"):
            return project_response(request.thread_id, request.request_id, json.loads(previous["result"]))
        if previous["status"] == "failed":
            return ServingResponse(
                thread_id=request.thread_id, request_id=request.request_id, status="failed"
            )
        out = runtime.run_next(self.settings, request.thread_id, on_event=on_event)
        # A queued second message must not be presented as the first message's dossier.
        if out.get("request_id") != request.request_id:
            return ServingResponse(
                thread_id=request.thread_id, request_id=request.request_id, status="queued"
            )
        return response(self.settings, request.thread_id, request.request_id)

    def invoke(self, input, config: RunnableConfig | None = None, **kwargs):
        return self.execute(input)

    async def astream(
        self, input, config: RunnableConfig | None = None, **kwargs
    ) -> AsyncIterator[ServingResponse]:
        request = InvestigateRequest.model_validate(input)
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()

        def on_event(event):
            for node in event:
                if node != "__interrupt__":
                    value = ServingResponse(
                        thread_id=request.thread_id,
                        request_id=request.request_id,
                        status="running",
                        node=node,
                    )
                    loop.call_soon_threadsafe(queue.put_nowait, ("progress", value))

        def produce():
            try:
                value = self.execute(request, on_event)
                loop.call_soon_threadsafe(queue.put_nowait, ("final", value))
            except Exception as exc:
                loop.call_soon_threadsafe(queue.put_nowait, ("error", exc))

        worker = asyncio.create_task(asyncio.to_thread(produce))
        try:
            while True:
                kind, value = await queue.get()
                if kind == "error":
                    raise value
                yield value
                if kind == "final":
                    break
        finally:
            # A disconnected client cannot abandon a half-written local checkpoint.
            await asyncio.shield(worker)


def create_app(settings: Settings | None = None) -> FastAPI:
    load_config()
    settings = settings or Settings()
    token = settings.serve_token.get_secret_value()
    if len(token) < 32:
        raise ValueError("Configure MAPA_SERVE_TOKEN com pelo menos 32 caracteres")
    if settings.mode == "dummy":
        runtime.setup_sample(settings)
    else:
        if not settings.database.is_file():
            raise ValueError("Base CEAP não preparada para o serviço integrado")
        Store(settings.database)
    bearer = HTTPBearer(auto_error=False)

    def authenticate(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        if credentials is None or not secrets.compare_digest(
            credentials.credentials.encode(), token.encode()
        ):
            raise HTTPException(
                status_code=401, detail="Credencial necessária", headers={"WWW-Authenticate": "Bearer"}
            )

    app = FastAPI(
        title="ApuraMandato — LangServe local",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    private = APIRouter(dependencies=[Depends(authenticate)])

    @app.get("/healthz")
    def health():
        return {
            "status": "ok",
            "serving": "langserve",
            "mode": settings.mode,
            "deployment_scope": "local_single_operator",
        }

    @app.exception_handler(ServingConflict)
    async def conflict(request, exc):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def invalid_operation(request, exc):
        return JSONResponse(
            status_code=409, content={"detail": "Operação incompatível com o estado ou a versão do dossiê"}
        )

    @app.exception_handler(Exception)
    async def failure(request, exc):
        return JSONResponse(
            status_code=500, content={"detail": "Falha de execução; consultar o trace do pedido"}
        )

    add_routes(
        private,
        InvestigationRunnable(settings),
        path="/investigate",
        input_type=InvestigateRequest,
        output_type=ServingResponse,
        config_keys=[],
        enabled_endpoints=["invoke", "stream", "input_schema", "output_schema"],
    )

    @private.get("/threads/{thread_id}", response_model=ServingResponse)
    def inspect_thread(thread_id: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,128}$")]):
        return response(settings, thread_id)

    @private.get("/requests/{request_id}", response_model=ServingResponse)
    def inspect_request(request_id: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,128}$")]):
        with Store(settings.database).connect(readonly=True) as connection:
            row = connection.execute(
                "SELECT thread_id,status,result FROM requests WHERE request_id=?", (request_id,)
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Pedido não encontrado")
        values = json.loads(row["result"]) if row["result"] else {"status": row["status"]}
        return project_response(row["thread_id"], request_id, values)

    @private.post("/threads/{thread_id}/decision", response_model=ServingResponse)
    def decide(thread_id: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,128}$")], decision: HumanDecision):
        out = runtime.resume(settings, thread_id, decision)
        return response(settings, thread_id, out["request_id"])

    @private.get("/openapi.json")
    def schema():
        return app.openapi()

    app.include_router(private)
    return app
