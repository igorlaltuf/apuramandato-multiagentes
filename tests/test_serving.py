import json

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from mapa_fornecedores.serving import create_app

TOKEN = "local-test-token-" + "x" * 40


def client_for(settings):
    return TestClient(create_app(settings.model_copy(update={"serve_token": SecretStr(TOKEN)})))


def headers():
    return {"Authorization": "Bearer " + TOKEN}


def body(thread="http-test", request="request-1"):
    return {
        "input": {
            "thread_id": thread,
            "request_id": request,
            "instruction": "Mapeie fornecedores e fontes",
            "scope": {"years": [2024, 2025], "deputy_id": 101},
        }
    }


def test_server_requires_credential_and_protects_operations(settings):
    with pytest.raises(ValueError, match="MAPA_SERVE_TOKEN"):
        create_app(settings.model_copy(update={"serve_token": SecretStr("")}))
    client = client_for(settings)
    assert client.get("/healthz").json()["deployment_scope"] == "local_single_operator"
    for path in ["/investigate/input_schema", "/threads/http-test", "/openapi.json"]:
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post("/investigate/invoke", json=body()).status_code == 401
    assert client.get("/investigate/input_schema", headers=headers()).status_code == 200
    assert client.get("/investigate/playground", headers=headers()).status_code == 404


def test_restart_hash_guard_queue_and_idempotent_request(settings):
    client = client_for(settings)
    first = client.post("/investigate/invoke", json=body(), headers=headers())
    assert first.status_code == 200, first.text
    result = first.json()["output"]
    assert result["status"] == "awaiting_review" and result["next"] == ["human"]
    assert result["verdict"]["outcome"] == "PASS"
    # Recreate the entire application, with a fresh graph/checkpoint connection.
    client = client_for(settings)
    current = client.get("/threads/http-test", headers=headers()).json()
    assert current["dossier_hash"] == result["dossier_hash"]
    stale = client.post(
        "/threads/http-test/decision",
        headers=headers(),
        json={
            "action": "reject",
            "reviewer": "Teste automático, não é revisão humana",
            "dossier_hash": "stale",
        },
    )
    assert stale.status_code == 409
    assert client.get("/threads/http-test", headers=headers()).json()["next"] == ["human"]
    queued = client.post("/investigate/invoke", headers=headers(), json=body(request="request-2"))
    assert queued.json()["output"]["status"] == "queued"
    assert queued.json()["output"]["dossier"] is None
    final = client.post(
        "/threads/http-test/decision",
        headers=headers(),
        json={
            "action": "reject",
            "reviewer": "Teste automático, não é revisão humana",
            "dossier_hash": result["dossier_hash"],
        },
    )
    assert final.status_code == 200 and final.json()["status"] == "rejected"
    repeated = client.post("/investigate/invoke", headers=headers(), json=body())
    assert repeated.json()["output"]["status"] == "rejected"
    assert repeated.json()["output"]["request_id"] == "request-1"
    second = client.post("/investigate/invoke", headers=headers(), json=body(request="request-2"))
    assert second.json()["output"]["status"] == "awaiting_review"
    historical = client.get("/requests/request-1", headers=headers())
    assert historical.status_code == 200 and historical.json()["status"] == "rejected"
    assert historical.json()["dossier_hash"] == result["dossier_hash"]
    assert client.get("/requests/request-1").status_code == 401


def test_stream_exposes_real_graph_progress_and_rejects_scope_changes(settings):
    client = client_for(settings)
    result = client.post("/investigate/stream", json=body(), headers=headers())
    assert result.status_code == 200, result.text
    events = [json.loads(line[6:]) for line in result.text.splitlines() if line.startswith("data: {")]
    progress = {e.get("node") for e in events}
    assert {"analyst", "researcher", "auditor"}.issubset(progress), progress
    assert any(e.get("status") == "awaiting_review" and e.get("next") == ["human"] for e in events)
    altered = body()
    altered["input"]["scope"]["deputy_id"] = 202
    assert client.post("/investigate/invoke", json=altered, headers=headers()).status_code == 409
    malformed = body(request="invalid")
    malformed["input"]["scope"]["years"] = [1990]
    assert client.post("/investigate/invoke", json=malformed, headers=headers()).status_code == 422
