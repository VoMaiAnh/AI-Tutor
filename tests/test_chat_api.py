"""Chat routes end to end on in-memory SQLite, with Ollama mocked."""

import json

import httpx
from sqlalchemy import select

from apps.backend.models import Message
from apps.backend.services.llm import llm_service


async def test_chat_sends_history_and_persists_messages(client, monkeypatch) -> None:
    calls: list[list[dict]] = []

    async def fake_chat(messages):
        calls.append(messages)
        return f"reply {len(calls)}"

    monkeypatch.setattr(llm_service, "chat", fake_chat)

    first = await client.post("/api/v1/chat/", json={"message": "¿Qué es 'quedar'?"})
    conversation_id = first.json()["conversation_id"]
    second = await client.post(
        "/api/v1/chat/",
        json={"message": "Otro ejemplo", "conversation_id": conversation_id},
    )

    assert first.status_code == second.status_code == 200
    assert second.json()["content"] == "reply 2"
    # Second call: system, previous user + assistant turns, current turn.
    assert [m["role"] for m in calls[1]] == ["system", "user", "assistant", "user"]
    assert calls[1][1]["content"] == "¿Qué es 'quedar'?"
    assert calls[1][2]["content"] == "reply 1"
    assert "Target language: Spanish" in calls[1][0]["content"]

    detail = (await client.get(f"/api/v1/chat/conversations/{conversation_id}")).json()
    assert detail["message_count"] == 4
    assert [m["content"] for m in detail["messages"]] == [
        "¿Qué es 'quedar'?",
        "reply 1",
        "Otro ejemplo",
        "reply 2",
    ]


async def test_chat_returns_fallback_when_ollama_is_down(client, monkeypatch) -> None:
    async def unavailable(_messages):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(llm_service, "chat", unavailable)

    response = await client.post("/api/v1/chat/", json={"message": "hola"})

    assert response.status_code == 200
    assert "couldn't reach the local language model" in response.json()["content"]
    async with client.session_maker() as session:
        result = await session.execute(select(Message).where(Message.role == "assistant"))
        stored = result.scalar_one()
    assert "connection refused" in stored.metadata_["error"]


def _events(body: str) -> list[tuple[str | None, str]]:
    events = []
    for block in body.strip().split("\n\n"):
        event = None
        data = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event = line[len("event: "):]
            elif line.startswith("data: "):
                data = line[len("data: "):]
        events.append((event, data))
    return events


async def test_stream_keeps_partial_answer_and_reports_error(client, monkeypatch) -> None:
    async def flaky_stream(_messages):
        yield "Se dice "
        yield "«hola»"
        raise httpx.ReadTimeout("model stopped")

    monkeypatch.setattr(llm_service, "stream_chat", flaky_stream)

    response = await client.post("/api/v1/chat/stream", json={"message": "How do I say hi?"})

    events = _events(response.text)
    tokens = [json.loads(data)["token"] for event, data in events if data.startswith('{"token"')]
    assert tokens[:2] == ["Se dice ", "«hola»"]
    assert "cut off" in tokens[2]
    assert any(event == "error" for event, _ in events)
    done = json.loads(events[-2][1])
    assert done["done"] is True and done["message_id"]
    assert events[-1][1] == "[DONE]"

    async with client.session_maker() as session:
        stored = await session.get(Message, done["message_id"])
    assert stored.content.startswith("Se dice «hola»")
    assert "cut off" in stored.content
    assert stored.metadata_["error"] == "model stopped"
