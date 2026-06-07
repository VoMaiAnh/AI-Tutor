"""Chat and conversation API routes."""

import json

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...agents.tutor_graph import SYSTEM_PROMPT, build_prompt, fallback_answer, tutor_graph
from ...core.database import async_session_maker, get_db
from ...models.schemas import Conversation, Message, User
from ...services.llm import llm_service
from ...services.retrieval import retrieval_service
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
) -> Conversation:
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
        return conversation

    title = request.message[:80].strip() or "New conversation"
    conversation = Conversation(
        user_id=user_id,
        title=title,
        document_ids=request.document_ids,
        message_count=0,
    )
    db.add(conversation)
    await db.flush()
    return conversation


async def _create_chat_response(
    request: ChatRequest,
    current_user: User,
    db: AsyncSession,
    stream: bool = False,
) -> tuple[Conversation, Message, list[dict], str]:
    conversation = await _get_or_create_conversation(db, current_user.id, request)

    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=request.message,
        citations=[],
    )
    db.add(user_message)
    await db.flush()

    if stream:
        citations = await retrieval_service.retrieve(
            db=db,
            user_id=current_user.id,
            query=request.message,
            document_ids=request.document_ids,
        )
        prompt = build_prompt(request.message, citations)
        conversation.message_count += 1
        await db.commit()
        await db.refresh(conversation)
        return conversation, user_message, citations, prompt

    graph_state = await tutor_graph.ainvoke(
        {
            "db": db,
            "user": current_user,
            "message": request.message,
            "document_ids": request.document_ids,
        }
    )
    citations = graph_state.get("citations", [])
    answer = graph_state.get("answer", "")
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        citations=citations,
    )
    db.add(assistant_message)
    conversation.message_count += 2
    await db.commit()
    await db.refresh(assistant_message)
    await db.refresh(conversation)
    return conversation, assistant_message, citations, answer


@router.post("/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    """Send a message and get a document-grounded tutor response."""
    conversation, assistant_message, citations, answer = await _create_chat_response(
        request=request,
        current_user=current_user,
        db=db,
    )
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


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Send a message and get a streamed document-grounded tutor response."""
    conversation, _user_message, citations, prompt = await _create_chat_response(
        request=request,
        current_user=current_user,
        db=db,
        stream=True,
    )
    conversation_id = conversation.id
    user_id = current_user.id

    async def generate():
        answer_parts = []
        try:
            async for token in llm_service.stream_generate(prompt=prompt, system=SYSTEM_PROMPT):
                answer_parts.append(token)
                yield f"data: {json.dumps({'token': token})}\n\n"
            answer = "".join(answer_parts).strip()
        except httpx.HTTPError:
            answer = fallback_answer(request.message, citations)
            yield f"data: {json.dumps({'token': answer})}\n\n"

        async with async_session_maker() as stream_db:
            assistant_message = Message(
                conversation_id=conversation_id,
                role="assistant",
                content=answer,
                citations=citations,
            )
            stream_db.add(assistant_message)
            result = await stream_db.execute(
                select(Conversation).where(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
            )
            stream_conversation = result.scalar_one_or_none()
            if stream_conversation:
                stream_conversation.message_count += 1
            await stream_db.commit()
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
