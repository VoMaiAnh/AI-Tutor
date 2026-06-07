"""Document ingestion service for processing uploaded documents."""

from pathlib import Path

from loguru import logger
from sqlalchemy import delete, select

from ..core.database import async_session_maker
from ..models.schemas import Document, DocumentChunk
from .chunker import chunker
from .embedding import embedding_service
from .parser import parser
from .qdrant_client import qdrant_service


class DocumentIngestionService:
    """Service for ingesting and processing documents."""

    async def process_document(self, document_id: int, user_id: int, file_path: Path) -> bool:
        """
        Process a document: extract text, chunk, embed, and store in Qdrant.

        Args:
            document_id: Document ID in database
            user_id: Owner user ID
            file_path: Path to uploaded file

        Returns:
            True if successful, False otherwise
        """
        qdrant_upserted = False
        try:
            logger.info(f"Processing document {document_id}: {file_path}")

            async with async_session_maker() as db:
                result = await db.execute(
                    select(Document).where(
                        Document.id == document_id,
                        Document.user_id == user_id,
                    )
                )
                document = result.scalar_one_or_none()
                if not document:
                    logger.warning(f"Document {document_id} no longer exists")
                    return False

                document.status = "processing"
                document.error_message = None
                await db.commit()

            parsed_doc = parser.parse(file_path)
            chunks = chunker.chunk_document(parsed_doc)
            if not chunks:
                raise ValueError("Document did not contain extractable text")
            for chunk_index, chunk in enumerate(chunks):
                chunk["chunk_index"] = chunk_index

            embeddings = await embedding_service.embed_batch([chunk["content"] for chunk in chunks])
            await qdrant_service.delete_document_chunks(user_id, document_id)
            qdrant_ids = await qdrant_service.upsert_chunks(
                user_id=user_id,
                document_id=document_id,
                chunks=chunks,
                embeddings=embeddings,
            )
            qdrant_upserted = True

            async with async_session_maker() as db:
                result = await db.execute(
                    select(Document).where(
                        Document.id == document_id,
                        Document.user_id == user_id,
                    )
                )
                document = result.scalar_one_or_none()
                if not document:
                    await qdrant_service.delete_document_chunks(user_id, document_id)
                    logger.warning(f"Document {document_id} was deleted during ingestion")
                    return False

                await db.execute(
                    delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
                )
                for chunk, qdrant_id in zip(chunks, qdrant_ids):
                    metadata = chunk.get("metadata", {})
                    db.add(
                        DocumentChunk(
                            document_id=document_id,
                            qdrant_id=qdrant_id,
                            chunk_index=chunk["chunk_index"],
                            content=chunk["content"],
                            page_number=metadata.get("page_number"),
                            section=metadata.get("section"),
                            char_count=chunk["char_count"],
                        )
                    )

                document.status = "completed"
                document.chunk_count = len(chunks)
                document.error_message = None
                await db.commit()

            logger.info(f"Document {document_id} processing complete")
            return True

        except Exception as e:
            logger.error(f"Error processing document {document_id}: {e}")
            if qdrant_upserted:
                try:
                    await qdrant_service.delete_document_chunks(user_id, document_id)
                except Exception as cleanup_error:
                    logger.warning(
                        f"Could not clean up Qdrant chunks for failed document "
                        f"{document_id}: {cleanup_error}"
                    )
            async with async_session_maker() as db:
                result = await db.execute(
                    select(Document).where(
                        Document.id == document_id,
                        Document.user_id == user_id,
                    )
                )
                document = result.scalar_one_or_none()
                if document:
                    document.status = "failed"
                    document.error_message = str(e)[:2000]
                    await db.commit()
            return False


# Singleton instance
ingestion_service = DocumentIngestionService()
