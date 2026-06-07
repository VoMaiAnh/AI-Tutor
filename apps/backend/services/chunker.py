"""Text chunking service for splitting documents into manageable chunks."""

from typing import List, Dict, Any
from loguru import logger

from ..core.config import settings


class ChunkingService:
    """Service for splitting documents into overlapping chunks."""

    def __init__(
        self,
        chunk_size: int = None,
        chunk_overlap: int = None,
    ):
        self.chunk_size = chunk_size if chunk_size is not None else settings.INGESTION_CHUNK_SIZE
        self.chunk_overlap = (
            chunk_overlap if chunk_overlap is not None else settings.INGESTION_CHUNK_OVERLAP
        )

    def chunk_text(self, text: str, metadata: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """
        Split text into overlapping chunks with preserved metadata.
        
        Args:
            text: Text to split
            metadata: Metadata to attach to each chunk
        
        Returns:
            List of chunk dictionaries with 'content', 'metadata', and 'char_count'
        """
        if not text or not text.strip():
            return []

        chunks = []
        start = 0
        text_length = len(text)
        chunk_index = 0

        while start < text_length:
            end = start + self.chunk_size

            # Find sentence boundary if possible
            if end < text_length:
                # Try to find sentence ending
                for punct in [".\n", ". ", "!\n", "! ", "?\n", "? ", "\n\n"]:
                    last_punct = text.rfind(punct, start, end)
                    if last_punct > start + self.chunk_size * 0.5:
                        end = last_punct + len(punct)
                        break

            # Extract chunk content
            chunk_text = text[start:end].strip()
            
            if chunk_text:
                chunk = {
                    "content": chunk_text,
                    "chunk_index": chunk_index,
                    "char_count": len(chunk_text),
                    "metadata": metadata or {},
                }
                chunks.append(chunk)
                chunk_index += 1

            # Move to next chunk with overlap
            next_start = end - self.chunk_overlap
            if next_start <= start:
                next_start = end
            start = next_start

        logger.info(f"Created {len(chunks)} chunks from {text_length} characters")
        return chunks

    def chunk_document(self, parsed_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Chunk a parsed document with page-level metadata.
        
        Args:
            parsed_doc: Parsed document with 'text', 'metadata', and 'pages'
        
        Returns:
            List of chunks with document metadata
        """
        all_chunks = []

        for page in parsed_doc["pages"]:
            page_metadata = {
                **parsed_doc["metadata"],
                "page_number": page.get("page_number"),
                "section": page.get("section"),
                **(page.get("metadata") or {}),
            }

            page_chunks = self.chunk_text(page["text"], page_metadata)
            page_offset = len(all_chunks)
            for index, page_chunk in enumerate(page_chunks):
                page_chunk["chunk_index"] = page_offset + index
            all_chunks.extend(page_chunks)

        return all_chunks


# Singleton instance
chunker = ChunkingService()
