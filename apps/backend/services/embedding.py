"""Embedded generation service using Ollama models."""

from typing import List
import httpx
from loguru import logger

from ..core.config import settings


class EmbeddingService:
    """Service for generating embeddings using Ollama."""

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_EMBED_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT

    async def embed_text(self, text: str) -> List[float]:
        """Generate embeddings for a single text string."""
        if not text or not text.strip():
            raise ValueError("Cannot embed empty text")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": text},
            )
            response.raise_for_status()
            data = response.json()
            return data["embeddings"][0]

    async def embed_batch(self, texts: List[str], batch_size: int = None) -> List[List[float]]:
        """
        Generate embeddings for a batch of texts.
        
        Args:
            texts: List of text strings to embed
            batch_size: Number of texts per API call
        
        Returns:
            List of embedding vectors
        """
        if not texts:
            return []

        batch_size = batch_size or settings.INGESTION_BATCH_SIZE
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            logger.info(f"Embedding batch {i//batch_size + 1}/{(len(texts) + batch_size - 1)//batch_size}")

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/api/embed",
                    json={"model": self.model, "input": batch},
                )
                response.raise_for_status()
                data = response.json()
                all_embeddings.extend(data["embeddings"])

        return all_embeddings


# Singleton instance
embedding_service = EmbeddingService()
