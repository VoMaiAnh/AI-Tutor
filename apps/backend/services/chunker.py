"""Text chunking service for splitting documents into manageable chunks."""

from typing import List, Dict, Any
from loguru import logger

from ..core.config import settings

# Sentence endings in Latin, CJK (no trailing space needed), Arabic, and Devanagari text.
SENTENCE_ENDINGS = (
    ". ", ".\n", "! ", "!\n", "? ", "?\n", "… ",
    "。", "！", "？", "؟", "।",
)
# Used when no sentence ending falls in the second half of the window.
FALLBACK_BREAKS = ("\n\n", "\n", " ")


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

            if end < text_length:
                end = self._find_break(text, start, end)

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

    def _find_break(self, text: str, start: int, end: int) -> int:
        """Best split point in text[start:end]: the latest sentence end in the second
        half of the window, else a paragraph/line/word break, else end itself."""
        min_end = start + int(self.chunk_size * 0.5)

        sentence_end = max(
            (
                position + len(ending)
                for ending in SENTENCE_ENDINGS
                if (position := text.rfind(ending, start, end)) != -1
            ),
            default=-1,
        )
        if sentence_end > min_end:
            return sentence_end

        for separator in FALLBACK_BREAKS:
            position = text.rfind(separator, start, end)
            if position != -1 and position + len(separator) > min_end:
                return position + len(separator)
        return end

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
