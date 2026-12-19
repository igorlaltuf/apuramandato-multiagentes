import json
import os
import socket
import subprocess
import sys
import time

import httpx
import pytest
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.helpers.proto_helpers import new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from mapa_fornecedores.contracts import Scope, stable_id
from mapa_fornecedores.interop.client import research_remote_async


@pytest.fixture
def a2a_process(settings, tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {
        **os.environ,
        "MAPA_MODE": "dummy",
        "MAPA_DATA_DIR": str(settings.data_dir),
        "MAPA_SAMPLE_DIR": str(settings.sample_dir.resolve()),
        "MAPA_A2A_BASE_URL": f"http://127.0.0.1:{port}",
    }
    log = (tmp_path / "a2a.log").open("w")
    url = f"http://127.0.0.1:{port}"

    class Server:
        process = None

        def start(self):
            self.process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "mapa_fornecedores.interop.server:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                env=env,
                stdout=log,
                stderr=log,
            )
            for _ in range(100):
                if self.process.poll() is not None:
                    raise RuntimeError("A2A encerrou antes de ficar disponível")
                try:
                    if httpx.get(url + "/.well-known/agent-card.json", timeout=0.2).status_code == 200:
                        return
                except httpx.HTTPError:
                    pass
                time.sleep(0.05)
            raise RuntimeError("A2A não ficou disponível")

        def stop(self):
            if self.process and self.process.poll() is None:
                self.process.terminate()
                self.process.wait(timeout=10)

        def restart(self):
            self.stop()
            self.start()

    server = Server()
    server.url = url
    try:
        server.start()
        yield server
    finally:
        server.stop()
        log.close()


@pytest.fixture
def a2a_server(a2a_process):
    return a2a_process.url


@pytest.mark.asyncio
async def test_a2a_discovery_and_streamed_artifact(a2a_server, settings, store, docs):
    scope = Scope(years=[2024], cnpjs=[docs["a"]])
    result = await research_remote_async(a2a_server, scope, [docs["a"]], store)
    assert result["research"][docs["a"]]["company"]["status"] == "validated"
    evidence = store.evidence(result["evidence_ids"])
    assert all(e.scope_hash == stable_id(scope.model_dump()) for e in evidence)


@pytest.mark.asyncio
async def test_a2a_input_required_then_resume(a2a_server, docs):
    async with httpx.AsyncClient(timeout=10) as http:
        card = await A2ACardResolver(http, a2a_server).get_agent_card()
        client = ClientFactory(ClientConfig(httpx_client=http)).create(card)
        events = [
            event
            async for event in client.send_message(
                SendMessageRequest(message=new_text_message("{}", role=Role.ROLE_USER))
            )
        ]
        status = [e.status_update for e in events if e.HasField("status_update")][-1]
        assert status.status.state == TaskState.TASK_STATE_INPUT_REQUIRED
        scope = Scope(years=[2024])
        text = json.dumps(
            {"scope": scope.model_dump(), "scope_hash": stable_id(scope.model_dump()), "cnpjs": [docs["a"]]}
        )
        reply = new_text_message(
            text, role=Role.ROLE_USER, task_id=status.task_id, context_id=status.context_id
        )
        events = [event async for event in client.send_message(SendMessageRequest(message=reply))]
        assert any(
            e.HasField("status_update") and e.status_update.status.state == TaskState.TASK_STATE_COMPLETED
            for e in events
        )


@pytest.mark.asyncio
async def test_a2a_rejects_wrong_scope(a2a_server):
    async with httpx.AsyncClient(timeout=10) as http:
        card = await A2ACardResolver(http, a2a_server).get_agent_card()
        client = ClientFactory(ClientConfig(httpx_client=http)).create(card)
        text = json.dumps({"scope": {"years": [2024]}, "scope_hash": "wrong", "cnpjs": ["123"]})
        events = [
            event
            async for event in client.send_message(
                SendMessageRequest(message=new_text_message(text, role=Role.ROLE_USER))
            )
        ]
        assert any(
            e.HasField("status_update") and e.status_update.status.state == TaskState.TASK_STATE_FAILED
            for e in events
        )


@pytest.mark.asyncio
async def test_a2a_pending_task_survives_server_restart(a2a_process, docs):
    async with httpx.AsyncClient(timeout=10) as http:
        card = await A2ACardResolver(http, a2a_process.url).get_agent_card()
        client = ClientFactory(ClientConfig(httpx_client=http)).create(card)
        events = [
            event
            async for event in client.send_message(
                SendMessageRequest(message=new_text_message("{}", role=Role.ROLE_USER))
            )
        ]
        status = [e.status_update for e in events if e.HasField("status_update")][-1]
        assert status.status.state == TaskState.TASK_STATE_INPUT_REQUIRED
        original_pid = a2a_process.process.pid
        a2a_process.restart()
        assert a2a_process.process.pid != original_pid
        scope = Scope(years=[2024])
        reply = new_text_message(
            json.dumps(
                {
                    "scope": scope.model_dump(),
                    "scope_hash": stable_id(scope.model_dump()),
                    "cnpjs": [docs["a"]],
                }
            ),
            role=Role.ROLE_USER,
            task_id=status.task_id,
            context_id=status.context_id,
        )
        # A fresh process must find the old task; otherwise A2A rejects this task_id.
        events = [event async for event in client.send_message(SendMessageRequest(message=reply))]
        completed = [
            e.status_update
            for e in events
            if e.HasField("status_update") and e.status_update.status.state == TaskState.TASK_STATE_COMPLETED
        ]
        assert completed and completed[-1].task_id == status.task_id
        assert any(e.HasField("artifact_update") for e in events)
