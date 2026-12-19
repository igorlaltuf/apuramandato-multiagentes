"""Exercita assistant, thread, run e streaming do servidor LOCAL de desenvolvimento."""

import asyncio
import json
from pathlib import Path

from langgraph_sdk import get_client


async def main():
    client = get_client(url="http://127.0.0.1:2024")
    assistants = await client.assistants.search(graph_id="mapa_fornecedores")
    thread = await client.threads.create()
    events = []
    async for event in client.runs.stream(
        thread["thread_id"],
        "mapa_fornecedores",
        input={
            "instruction": "Mapeie fornecedores e fontes",
            "thread_id": thread["thread_id"],
            "scope": {"years": [2024, 2025], "deputy_id": 101},
        },
        stream_mode="updates",
        multitask_strategy="enqueue",
    ):
        events.append({"event": event.event, "data": event.data})
    state = await client.threads.get_state(thread["thread_id"])
    assert state["next"] == ["human"]
    assert state["values"]["verdict"]["outcome"] == "PASS"
    record = {
        "environment": "local_development",
        "thread": thread["thread_id"],
        "assistants": len(assistants),
        "events": events,
        "next": state["next"],
        "status": state["values"].get("status"),
    }
    Path("entregaveis/agent-server-local.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print({k: v for k, v in record.items() if k != "events"})


if __name__ == "__main__":
    asyncio.run(main())
