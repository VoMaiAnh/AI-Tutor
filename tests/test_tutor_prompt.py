"""Tutor prompt building: system prompt, learner profile, history, fallback."""

from types import SimpleNamespace

import httpx

from apps.backend.agents import tutor_graph
from apps.backend.agents.tutor_graph import (
    answer_node,
    build_messages,
    history_from_messages,
    retrieve_node,
)


def _message(role: str, content: str) -> SimpleNamespace:
    return SimpleNamespace(role=role, content=content)


CITATION = {
    "document_title": "Unit 3",
    "page_number": 2,
    "section": None,
    "content": "El pretérito indefinido se usa para acciones terminadas.",
}


def test_system_prompt_allows_general_knowledge_without_documents() -> None:
    messages = build_messages("Explain ser vs estar", citations=[])

    assert messages[0]["role"] == "system"
    assert "only the provided context" not in messages[0]["content"]
    assert "own knowledge" in messages[0]["content"]
    assert "[1]" not in messages[0]["content"]
    assert messages[-1] == {"role": "user", "content": "Explain ser vs estar"}


def test_citations_and_profile_are_included() -> None:
    preferences = {"target_language": "Spanish", "native_language": "English", "cefr_level": "B1"}

    messages = build_messages("When do I use it?", [CITATION], preferences=preferences)

    system = messages[0]["content"]
    assert "Target language: Spanish" in system
    assert "Level (CEFR): B1" in system
    assert "cite them" in system
    assert "[1] Unit 3 p.2" in messages[-1]["content"]
    assert messages[-1]["content"].endswith("When do I use it?")


def test_history_is_placed_between_system_and_current_turn() -> None:
    history = [
        {"role": "user", "content": "What does 'quedar' mean?"},
        {"role": "assistant", "content": "To remain, or to meet up."},
    ]

    messages = build_messages("Give me another example", [], history)

    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]


def test_history_respects_message_and_character_budgets() -> None:
    stored = [
        _message("user", "a" * 100),
        _message("assistant", "b" * 100),
        _message("user", "c" * 100),
        _message("assistant", "d" * 100),
        _message("system", "ignored"),
        _message("user", "   "),
    ]

    assert len(history_from_messages(stored, max_messages=10, char_budget=10_000)) == 4
    trimmed = history_from_messages(stored, max_messages=10, char_budget=250)
    assert [turn["content"][0] for turn in trimmed] == ["c", "d"]
    assert history_from_messages(stored, max_messages=0, char_budget=10_000) == []


def test_history_never_starts_with_an_assistant_turn() -> None:
    stored = [_message("user", "q1"), _message("assistant", "a1"), _message("user", "q2")]

    history = history_from_messages(stored, max_messages=2, char_budget=10_000)

    assert history == [{"role": "user", "content": "q2"}]


async def test_retrieval_is_skipped_without_selected_documents(monkeypatch) -> None:
    async def fail(**_kwargs):
        raise AssertionError("retrieval should not run")

    monkeypatch.setattr(tutor_graph.retrieval_service, "retrieve", fail)

    state = await retrieve_node({"message": "hola", "document_ids": [], "user": None, "db": None})

    assert state["citations"] == []


async def test_answer_node_falls_back_when_ollama_is_down(monkeypatch) -> None:
    async def unavailable(_messages):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(tutor_graph.llm_service, "chat", unavailable)
    user = SimpleNamespace(id=1, preferences={})

    state = await answer_node({"message": "hola", "citations": [CITATION], "user": user})

    assert "couldn't reach the local language model" in state["answer"]
    assert "[1] El pretérito" in state["answer"]
    assert "connection refused" in state["error"]
