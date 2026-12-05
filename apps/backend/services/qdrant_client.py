"""Qdrant vector database client service."""

from typing import Any, Dict, List, Optional
from uuid import uuid4

from loguru import logger
from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models as qmodels
from qdrant_client.http.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    MatchAny,
)

from ..core.config import settings


class QdrantService:
    """Service for interacting with Qdrant vector database."""

    def __init__(self):
        self.client = AsyncQdrantClient(
            url=settings.QDRANT_URL,
            api_key=settings.QDRANT_API_KEY or None,
        )
        self.collection_name = settings.QDRANT_COLLECTION_NAME
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize collection if it doesn't exist."""
        if self._initialized:
            return

        collections = await self.client.get_collections()
        collection_names = [c.name for c in collections.collections]

        vector_size = settings.EMBED_VECTOR_SIZE
        if self.collection_name not in collection_names:
            logger.info(f"Creating Qdrant collection: {self.collection_name}")
            await self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
            logger.info(f"Collection {self.collection_name} created ({vector_size} dims)")
        else:
            info = await self.client.get_collection(self.collection_name)
            vectors = info.config.params.vectors
            existing_size = vectors.size if isinstance(vectors, VectorParams) else None
            if existing_size is not None and existing_size != vector_size:
                raise RuntimeError(
                    f"Qdrant collection '{self.collection_name}' stores {existing_size}-dim "
                    f"vectors but EMBED_VECTOR_SIZE is {vector_size}. This happens after "
                    "changing OLLAMA_EMBED_MODEL. Either set QDRANT_COLLECTION_NAME to a new "
                    "name, or delete the collection, then reprocess your documents."
                )
            logger.info(f"Collection {self.collection_name} already exists")

        self._initialized = True

    async def upsert_chunks(
        self,
        user_id: int,
        document_id: int,
        chunks: List[Dict[str, Any]],
        embeddings: List[List[float]],
    ) -> List[str]:
        """
        Upsert document chunks with embeddings into Qdrant.
        
        Args:
            user_id: Owner user ID
            document_id: Document ID
            chunks: List of chunk dicts with 'content' and 'metadata'
            embeddings: List of embedding vectors
        
        Returns:
            List of Qdrant point IDs (as strings)
        """
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks must match number of embeddings")

        await self.initialize()

        points = []
        point_ids = []

        for chunk, embedding in zip(chunks, embeddings):
            point_id = str(uuid4())
            point_ids.append(point_id)

            points.append(PointStruct(
                id=point_id,
                vector=embedding,
                payload={
                    "user_id": user_id,
                    "document_id": document_id,
                    "chunk_index": chunk.get("chunk_index"),
                    "content": chunk["content"],
                    "char_count": chunk.get("char_count"),
                    "page_number": chunk.get("metadata", {}).get("page_number"),
                    "section": chunk.get("metadata", {}).get("section"),
                    "file_name": chunk.get("metadata", {}).get("file_name"),
                },
            ))

        # Batch upsert
        await self.client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )

        logger.info(f"Upserted {len(points)} chunks for document {document_id}")
        return point_ids

    async def search(
        self,
        user_id: int,
        query_embedding: List[float],
        limit: int = 5,
        document_ids: Optional[List[int]] = None,
        score_threshold: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        Search for similar chunks by embedding vector.
        
        Args:
            user_id: Owner user ID
            query_embedding: Query vector
            limit: Maximum number of results
            document_ids: Filter to specific documents (optional)
            score_threshold: Minimum similarity score
        
        Returns:
            List of search results with 'id', 'score', and 'payload'
        """
        await self.initialize()

        must_conditions = [
            FieldCondition(key="user_id", match=MatchValue(value=user_id)),
        ]
        if document_ids:
            must_conditions.append(
                FieldCondition(key="document_id", match=MatchAny(any=document_ids))
            )
        query_filter = Filter(must=must_conditions)

        search_results = await self._search_points(
            query_embedding=query_embedding,
            limit=limit,
            score_threshold=score_threshold,
            query_filter=query_filter,
        )

        return [
            {
                "id": str(result.id),
                "score": result.score,
                "payload": result.payload,
            }
            for result in search_results
        ]

    async def _search_points(
        self,
        query_embedding: List[float],
        limit: int,
        score_threshold: float,
        query_filter: Filter,
    ) -> list[Any]:
        """Run vector search across qdrant-client API versions."""
        if hasattr(self.client, "search"):
            return await self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=limit,
                score_threshold=score_threshold,
                query_filter=query_filter,
                with_payload=True,
            )

        response = await self.client.query_points(
            collection_name=self.collection_name,
            query=query_embedding,
            limit=limit,
            score_threshold=score_threshold,
            query_filter=query_filter,
            with_payload=True,
        )
        return list(response.points)

    async def delete_document_chunks(self, user_id: int, document_id: int) -> int:
        """Delete all chunks for a specific document."""
        await self.initialize()

        await self.client.delete(
            collection_name=self.collection_name,
            points_selector=qmodels.FilterSelector(
                filter=Filter(
                    must=[
                        FieldCondition(key="user_id", match=MatchValue(value=user_id)),
                        FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                    ]
                )
            ),
        )

        logger.info(f"Deleted chunks for document {document_id}")
        return document_id


# Singleton instance
qdrant_service = QdrantService()
