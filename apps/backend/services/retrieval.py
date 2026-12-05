"""Retrieval and citation helpers for document-grounded chat."""

from typing import Any

import httpx
from loguru import logger
from qdrant_client.http.exceptions import ApiException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.config import settings
from ..models.schemas import Document
from .embedding import embedding_service
from .qdrant_client import qdrant_service


class RetrievalService:
    """Search user-owned document chunks and format citations."""

    async def retrieve(
        self,
        db: AsyncSession,
        user_id: int,
        query: str,
        document_ids: list[int] | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant chunks for a query.

        Returns an empty list when the user has no completed documents in scope, or
        when the embedding model or Qdrant is unavailable, so callers can still
        answer without excerpts.
        """
        allowed_document_ids = await self._allowed_document_ids(db, user_id, document_ids)
        if not allowed_document_ids:
            return []

        try:
            query_embedding = await embedding_service.embed_text(query, is_query=True)
            results = await qdrant_service.search(
                user_id=user_id,
                query_embedding=query_embedding,
                limit=limit or settings.RETRIEVAL_TOP_K,
                document_ids=allowed_document_ids,
                score_threshold=settings.RETRIEVAL_SCORE_THRESHOLD,
            )
        except (httpx.HTTPError, ApiException, RuntimeError, ValueError) as exc:
            logger.warning(f"Retrieval failed, answering without excerpts: {exc!r}")
            return []

        titles = await self._document_titles(
            db,
            user_id,
            [result["payload"]["document_id"] for result in results if result.get("payload")],
        )
        citations = []
        for result in results:
            payload = result.get("payload") or {}
            document_id = payload.get("document_id")
            citations.append(
                {
                    "chunk_id": result["id"],
                    "document_id": document_id,
                    "document_title": titles.get(document_id, "Unknown document"),
                    "page_number": payload.get("page_number"),
                    "section": payload.get("section"),
                    "content": payload.get("content", ""),
                    "score": result["score"],
                }
            )
        return citations

    async def _allowed_document_ids(
        self,
        db: AsyncSession,
        user_id: int,
        document_ids: list[int] | None,
    ) -> list[int]:
        query = select(Document.id).where(
            Document.user_id == user_id,
            Document.status == "completed",
        )
        if document_ids:
            query = query.where(Document.id.in_(document_ids))
        result = await db.execute(query)
        return list(result.scalars().all())

    async def _document_titles(
        self,
        db: AsyncSession,
        user_id: int,
        document_ids: list[int],
    ) -> dict[int, str]:
        if not document_ids:
            return {}
        result = await db.execute(
            select(Document.id, Document.title).where(
                Document.user_id == user_id,
                Document.id.in_(set(document_ids)),
            )
        )
        return {document_id: title for document_id, title in result.all()}


retrieval_service = RetrievalService()
