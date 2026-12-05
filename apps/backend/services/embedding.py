"""Embedding generation service using Ollama models."""

from typing import List

import httpx
from loguru import logger

from ..core.config import settings


def _task_prefixes(model: str) -> tuple[str, str]:
    """(query, document) prefixes a model was trained with; empty if it needs none."""
    if "nomic-embed-text" in model:
        return "search_query: ", "search_document: "
    return "", ""


class EmbeddingService:
    """Service for generating embeddings using Ollama."""

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_EMBED_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT
        self.query_prefix, self.document_prefix = _task_prefixes(self.model)

    async def _embed(self, client: httpx.AsyncClient, inputs: List[str]) -> List[List[float]]:
        response = await client.post(
            f"{self.base_url}/api/embed",
            json={"model": self.model, "input": inputs},
        )
        response.raise_for_status()
        embeddings = response.json()["embeddings"]
        if embeddings and len(embeddings[0]) != settings.EMBED_VECTOR_SIZE:
            raise RuntimeError(
                f"Embedding model {self.model} returned {len(embeddings[0])}-dimensional "
                f"vectors but EMBED_VECTOR_SIZE is {settings.EMBED_VECTOR_SIZE}. "
                "Update EMBED_VECTOR_SIZE to match the model."
            )
        return embeddings

    async def embed_text(self, text: str, is_query: bool = True) -> List[float]:
        """Generate an embedding for one string (a search query by default)."""
        if not text or not text.strip():
            raise ValueError("Cannot embed empty text")

        prefix = self.query_prefix if is_query else self.document_prefix
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            return (await self._embed(client, [prefix + text]))[0]

    async def embed_batch(self, texts: List[str], batch_size: int = None) -> List[List[float]]:
        """
        Generate document embeddings for a batch of texts.

        Args:
            texts: List of text strings to embed
            batch_size: Number of texts per API call

        Returns:
            List of embedding vectors
        """
        if not texts:
            return []

        batch_size = batch_size or settings.INGESTION_BATCH_SIZE
        total_batches = (len(texts) + batch_size - 1) // batch_size
        all_embeddings = []

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for i in range(0, len(texts), batch_size):
                batch = [self.document_prefix + text for text in texts[i:i + batch_size]]
                logger.info(f"Embedding batch {i // batch_size + 1}/{total_batches}")
                all_embeddings.extend(await self._embed(client, batch))

        return all_embeddings


# Singleton instance
embedding_service = EmbeddingService()
