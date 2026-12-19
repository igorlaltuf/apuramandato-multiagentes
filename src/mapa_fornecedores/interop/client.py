import asyncio
import json

import httpx
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.helpers.proto_helpers import get_artifact_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState
from google.protobuf.json_format import MessageToDict

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Evidence, Scope, stable_id


async def research_remote_async(url: str, scope: Scope, cnpjs: list[str], store: Store) -> dict:
    async with httpx.AsyncClient(timeout=60) as http:
        card = await A2ACardResolver(http, url).get_agent_card()
        client = ClientFactory(ClientConfig(httpx_client=http, streaming=True)).create(card)
        message = new_text_message(
            json.dumps(
                {"scope": scope.model_dump(), "scope_hash": stable_id(scope.model_dump()), "cnpjs": cnpjs}
            ),
            role=Role.ROLE_USER,
        )
        result = None
        events = []
        async for event in client.send_message(SendMessageRequest(message=message)):
            events.append(MessageToDict(event))
            if event.HasField("task"):
                for artifact in event.task.artifacts:
                    if artifact.name == "research.json":
                        result = json.loads(get_artifact_text(artifact))
            if event.HasField("artifact_update"):
                result = json.loads(get_artifact_text(event.artifact_update.artifact))
            if event.HasField("status_update") and event.status_update.status.state in {
                TaskState.TASK_STATE_FAILED,
                TaskState.TASK_STATE_INPUT_REQUIRED,
            }:
                raise ValueError("A2A exige esclarecimento ou falhou; resultado não confirmado")
        if not result or result["scope_hash"] != stable_id(scope.model_dump()):
            raise ValueError("Artefato A2A ausente ou fora do escopo")
        for raw in result.pop("evidence"):
            evidence = Evidence.model_validate(raw)
            if evidence.scope_hash != stable_id(scope.model_dump()):
                raise ValueError("Evidência remota fora do recorte")
            store.save(evidence)
        store.event("a2a:" + message.context_id, "a2a_exchange", {"agent": card.name, "events": events})
        return {"research": result["research"], "evidence_ids": result["evidence_ids"]}


def research_remote(url, scope, cnpjs, store):
    return asyncio.run(research_remote_async(url, scope, cnpjs, store))
