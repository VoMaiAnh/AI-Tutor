"""Minimal LangGraph orchestration for document-grounded tutoring."""

from typing import Any, TypedDict

import httpx
from langgraph.graph import END, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.schemas import User
from ..services.llm import llm_service
from ..services.retrieval import retrieval_service

SYSTEM_PROMPT = """You are a Socratic AI tutor. Answer using only the provided context.
If the context is insufficient, say what is missing and ask a focused follow-up question.
Use citation markers like [1], [2] when referring to source material."""


class TutorState(TypedDict, total=False):
    """State passed between the minimal tutor graph nodes."""

    db: AsyncSession
    user: User
    message: str
    document_ids: list[int]
    citations: list[dict[str, Any]]
    answer: str


def build_prompt(message: str, citations: list[dict[str, Any]]) -> str:
    """Build a grounded tutor prompt from retrieved citations."""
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

    context = "\n\n".join(context_blocks) or "No relevant document context was found."
    return f"Context:\n{context}\n\nStudent question:\n{message}\n\nTutor answer:"


def fallback_answer(message: str, citations: list[dict[str, Any]]) -> str:
    """Return a useful response when Ollama is unavailable."""
    if not citations:
        return (
            "I could not find relevant completed document chunks for that question yet. "
            "Upload a document and wait for ingestion to complete, or choose a completed document."
        )

    lines = [
        "I found relevant source material, but the local Ollama model was unavailable. "
        "Here are the best excerpts to work from:"
    ]
    for index, citation in enumerate(citations[:3], start=1):
        excerpt = citation["content"].replace("\n", " ").strip()
        if len(excerpt) > 500:
            excerpt = f"{excerpt[:497]}..."
        lines.append(f"[{index}] {excerpt}")
    lines.append(f"Question to answer from these sources: {message}")
    return "\n\n".join(lines)


async def retrieve_node(state: TutorState) -> TutorState:
    """Retrieve relevant user-owned document chunks."""
    user = state["user"]
    citations = await retrieval_service.retrieve(
        db=state["db"],
        user_id=user.id,
        query=state["message"],
        document_ids=state.get("document_ids", []),
    )
    return {**state, "citations": citations}


async def answer_node(state: TutorState) -> TutorState:
    """Generate a grounded tutor answer from retrieved context."""
    citations = state.get("citations", [])
    prompt = build_prompt(state["message"], citations)
    try:
        answer = await llm_service.generate(prompt=prompt, system=SYSTEM_PROMPT)
    except httpx.HTTPError:
        answer = fallback_answer(state["message"], citations)
    return {**state, "answer": answer}


def build_tutor_graph():
    """Build the minimal retrieval -> answer graph."""
    graph = StateGraph(TutorState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("answer", answer_node)
    graph.set_entry_point("retrieve")
    graph.add_edge("retrieve", "answer")
    graph.add_edge("answer", END)
    return graph.compile()


tutor_graph = build_tutor_graph()
