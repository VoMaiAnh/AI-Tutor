"""LangGraph orchestration for the language tutor chat."""

from collections.abc import Sequence
from typing import Any, TypedDict

import httpx
from langgraph.graph import END, StateGraph
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import settings
from ..models.schemas import Message, User
from ..services.llm import ChatMessages, llm_service
from ..services.retrieval import retrieval_service

SYSTEM_PROMPT = """You are a patient, encouraging language tutor.
Help the learner with vocabulary, grammar, pronunciation hints, and practice exercises.
Use your own knowledge of the language. Explain clearly and concisely, give short
natural example sentences, and use Markdown (lists, tables for conjugations) when it helps.
When the learner writes in the target language, gently point out mistakes and show the
corrected version. If a question is ambiguous, ask one short clarifying question."""

CONTEXT_INSTRUCTIONS = """The learner selected study material. Relevant excerpts are
included with their message, numbered [1], [2], ... Use them when they are relevant and
cite them with those markers. If they do not cover the question, answer from your own
knowledge and say so briefly."""

# Learner profile keys read from User.preferences (all optional).
_PROFILE_LABELS = {
    "target_language": "Target language",
    "native_language": "Native language",
    "cefr_level": "Level (CEFR)",
    "explanation_language": "Explain in",
}


class TutorState(TypedDict, total=False):
    """State passed between the tutor graph nodes."""

    db: AsyncSession
    user: User
    message: str
    document_ids: list[int]
    history: list[dict[str, str]]
    citations: list[dict[str, Any]]
    answer: str
    error: str


def build_system_prompt(preferences: dict[str, Any] | None, has_context: bool) -> str:
    """Base tutor prompt plus the learner profile and context instructions."""
    parts = [SYSTEM_PROMPT]
    profile = [
        f"- {label}: {preferences[key]}"
        for key, label in _PROFILE_LABELS.items()
        if preferences and preferences.get(key)
    ]
    if profile:
        parts.append("Learner profile:\n" + "\n".join(profile))
    if has_context:
        parts.append(CONTEXT_INSTRUCTIONS)
    return "\n\n".join(parts)


def build_user_prompt(message: str, citations: list[dict[str, Any]]) -> str:
    """The learner's message, preceded by numbered excerpts when there are any."""
    if not citations:
        return message

    context_blocks = []
    for index, citation in enumerate(citations, start=1):
        location = ""
        if citation.get("page_number"):
            location = f" p.{citation['page_number']}"
        if citation.get("section"):
            location = f"{location} {citation['section']}".strip()
        context_blocks.append(
            f"[{index}] {citation['document_title']}{location}\n{citation['content']}"
        )
    context = "\n\n".join(context_blocks)
    return f"Study material excerpts:\n{context}\n\nLearner message:\n{message}"


def history_from_messages(
    messages: Sequence[Message],
    max_messages: int | None = None,
    char_budget: int | None = None,
) -> list[dict[str, str]]:
    """Most recent user/assistant turns that fit the message and character budgets."""
    max_messages = settings.CHAT_HISTORY_MESSAGES if max_messages is None else max_messages
    char_budget = settings.CHAT_HISTORY_CHAR_BUDGET if char_budget is None else char_budget
    if max_messages <= 0:
        return []

    turns = [
        {"role": message.role, "content": message.content}
        for message in messages
        if message.role in ("user", "assistant") and message.content.strip()
    ][-max_messages:]

    # Drop the oldest turns until the history fits the budget.
    while turns and sum(len(turn["content"]) for turn in turns) > char_budget:
        turns.pop(0)
    # A reply without the question it answers only confuses the model.
    while turns and turns[0]["role"] == "assistant":
        turns.pop(0)
    return turns


def build_messages(
    message: str,
    citations: list[dict[str, Any]],
    history: list[dict[str, str]] | None = None,
    preferences: dict[str, Any] | None = None,
) -> ChatMessages:
    """Full /api/chat message list: system prompt, history, current turn."""
    return [
        {"role": "system", "content": build_system_prompt(preferences, bool(citations))},
        *(history or []),
        {"role": "user", "content": build_user_prompt(message, citations)},
    ]


def fallback_answer(message: str, citations: list[dict[str, Any]]) -> str:
    """Return a useful response when Ollama is unavailable."""
    lines = [
        "I couldn't reach the local language model, so I can't answer right now. "
        "Check that Ollama is running (`docker ps`, or http://localhost:11434) "
        "and that the model in `OLLAMA_MODEL` is installed (`ollama list`)."
    ]
    if citations:
        lines.append("Meanwhile, here are the most relevant excerpts from your material:")
        for index, citation in enumerate(citations[:3], start=1):
            excerpt = citation["content"].replace("\n", " ").strip()
            if len(excerpt) > 500:
                excerpt = f"{excerpt[:497]}..."
            lines.append(f"[{index}] {excerpt}")
    return "\n\n".join(lines)


async def retrieve_node(state: TutorState) -> TutorState:
    """Retrieve chunks from the documents the learner selected (none selected: skip)."""
    document_ids = state.get("document_ids") or []
    if not document_ids:
        return {**state, "citations": []}

    citations = await retrieval_service.retrieve(
        db=state["db"],
        user_id=state["user"].id,
        query=state["message"],
        document_ids=document_ids,
    )
    return {**state, "citations": citations}


async def answer_node(state: TutorState) -> TutorState:
    """Generate the tutor reply from history, excerpts, and the learner profile."""
    citations = state.get("citations", [])
    messages = build_messages(
        state["message"],
        citations,
        state.get("history"),
        state["user"].preferences,
    )
    try:
        answer = await llm_service.chat(messages)
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        logger.warning(f"Tutor generation failed: {exc!r}")
        return {**state, "answer": fallback_answer(state["message"], citations), "error": str(exc)}
    if not answer:
        answer = "I didn't manage to produce an answer. Could you rephrase or ask again?"
    return {**state, "answer": answer}


def build_tutor_graph():
    """Build the retrieval -> answer graph."""
    graph = StateGraph(TutorState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("answer", answer_node)
    graph.set_entry_point("retrieve")
    graph.add_edge("retrieve", "answer")
    graph.add_edge("answer", END)
    return graph.compile()


tutor_graph = build_tutor_graph()
