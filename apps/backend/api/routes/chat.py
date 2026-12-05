"""Chat and conversation API routes."""

import json

import anyio
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...agents.tutor_graph import (
    TutorState,
    build_messages,
    fallback_answer,
    history_from_messages,
    retrieve_node,
    tutor_graph,
)
from ...core.database import async_session_maker, get_db
from ...models.schemas import Conversation, Message, User
from ...services.llm import llm_service
from ..deps import get_current_active_user
from ..schemas import (
    ChatRequest,
    ChatResponse,
    Citation,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
)

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationListResponse:
    """List the authenticated user's recent conversation threads."""
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    offset = (page - 1) * page_size

    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    conversations = result.scalars().all()

    count_result = await db.execute(
        select(func.count()).select_from(Conversation).where(
            Conversation.user_id == current_user.id
        )
    )
    total = count_result.scalar() or 0

    return ConversationListResponse(
        conversations=[
            ConversationResponse.model_validate(conversation)
            for conversation in conversations
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationDetailResponse:
    """Get a conversation thread with ordered messages."""
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    conversation = result.scalar_one_or_none()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return ConversationDetailResponse(
        id=conversation.id,
        user_id=conversation.user_id,
        title=conversation.title,
        document_ids=conversation.document_ids or [],
        message_count=conversation.message_count,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=[
            {
                "id": message.id,
                "conversation_id": message.conversation_id,
                "role": message.role,
                "content": message.content,
                "citations": message.citations or [],
                "metadata": message.metadata_ or {},
                "created_at": message.created_at,
            }
            for message in conversation.messages
        ],
    )


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete one conversation thread."""
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    conversation = result.scalar_one_or_none()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    await db.delete(conversation)
    await db.commit()


async def _get_or_create_conversation(
    db: AsyncSession,
    user_id: int,
    request: ChatRequest,
) -> tuple[Conversation, list[Message]]:
    """Return the conversation and its existing messages (empty for a new one)."""
    if request.conversation_id:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == request.conversation_id,
                Conversation.user_id == user_id,
            )
        )
        conversation = result.scalar_one_or_none()
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        # Keep the latest source selection so reopening the thread restores it.
        conversation.document_ids = request.document_ids
        return conversation, list(conversation.messages)

    title = request.message[:80].strip() or "New conversation"
    conversation = Conversation(
        user_id=user_id,
        title=title,
        document_ids=request.document_ids,
        message_count=0,
    )
    db.add(conversation)
    await db.flush()
    return conversation, []


async def _start_turn(
    request: ChatRequest,
    current_user: User,
    db: AsyncSession,
) -> tuple[Conversation, TutorState]:
    """Save the user's message and gather what the model needs for its reply."""
    conversation, previous_messages = await _get_or_create_conversation(
        db, current_user.id, request
    )
    db.add(
        Message(
            conversation_id=conversation.id,
            role="user",
            content=request.message,
            citations=[],
        )
    )
    conversation.message_count += 1
    await db.flush()

    state: TutorState = {
        "db": db,
        "user": current_user,
        "message": request.message,
        "document_ids": request.document_ids,
        "history": history_from_messages(previous_messages),
    }
    return conversation, state


@router.post("/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    """Send a message and get the complete tutor reply."""
    conversation, state = await _start_turn(request, current_user, db)
    graph_state = await tutor_graph.ainvoke(state)
    citations = graph_state.get("citations", [])
    answer = graph_state.get("answer", "")

    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        citations=citations,
        metadata_={"error": graph_state["error"]} if graph_state.get("error") else {},
    )
    db.add(assistant_message)
    conversation.message_count += 1
    await db.commit()
    await db.refresh(assistant_message)

    return ChatResponse(
        message_id=assistant_message.id,
        conversation_id=conversation.id,
        content=answer,
        citations=[Citation.model_validate(citation) for citation in citations],
        sources=[
            {
                "document_id": str(citation["document_id"]),
                "title": citation["document_title"],
            }
            for citation in citations
        ],
    )


def _sse(payload: dict, event: str | None = None) -> str:
    prefix = f"event: {event}\n" if event else ""
    return f"{prefix}data: {json.dumps(payload)}\n\n"


async def _save_assistant_message(
    conversation_id: int,
    user_id: int,
    content: str,
    citations: list[dict],
    metadata: dict,
) -> int | None:
    """Persist a streamed reply in its own session (the request session is closed)."""
    async with async_session_maker() as stream_db:
        result = await stream_db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        conversation = result.scalar_one_or_none()
        if not conversation:
            return None
        message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            citations=citations,
            metadata_=metadata,
        )
        stream_db.add(message)
        conversation.message_count += 1
        await stream_db.commit()
        return message.id


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Send a message and stream the tutor reply as server-sent events.

    Events: `data: {"token": ...}` for text, `event: error` if generation fails,
    `data: {"done": true, "conversation_id", "message_id", "citations"}` at the end.
    """
    conversation, state = await _start_turn(request, current_user, db)
    state = await retrieve_node(state)
    citations = state.get("citations", [])
    messages = build_messages(
        request.message, citations, state.get("history"), current_user.preferences
    )
    await db.commit()

    conversation_id = conversation.id
    user_id = current_user.id

    async def generate():
        answer_parts: list[str] = []
        metadata: dict = {}
        try:
            try:
                async for text in llm_service.stream_chat(messages):
                    answer_parts.append(text)
                    yield _sse({"token": text})
            except Exception as exc:  # keep whatever was generated, then explain
                logger.warning(f"Streaming generation failed: {exc!r}")
                metadata["error"] = str(exc) or exc.__class__.__name__
                note = (
                    "\n\n_(The answer was cut off because the local model stopped responding.)_"
                    if answer_parts
                    else fallback_answer(request.message, citations)
                )
                answer_parts.append(note)
                yield _sse({"token": note})
                yield _sse({"error": metadata["error"]}, event="error")

            if not "".join(answer_parts).strip():
                empty = "I didn't manage to produce an answer. Could you rephrase or ask again?"
                answer_parts.append(empty)
                yield _sse({"token": empty})
        finally:
            # Save even if the client disconnected mid-stream; shield the database
            # work from the cancellation that disconnect triggers.
            with anyio.CancelScope(shield=True):
                message_id = await _save_assistant_message(
                    conversation_id,
                    user_id,
                    "".join(answer_parts).strip() or "_(No answer: the request was interrupted.)_",
                    citations,
                    metadata,
                )
        yield _sse(
            {
                "done": True,
                "conversation_id": conversation_id,
                "message_id": message_id,
                "citations": citations,
            }
        )
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
