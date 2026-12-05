"""Document management API routes."""

import re
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.config import settings
from ...core.database import get_db
from ...models.schemas import Document, User
from ...services.ingestion import ingestion_service
from ...services.qdrant_client import qdrant_service
from ..deps import get_current_active_user
from ..schemas import DocumentListResponse, DocumentResponse

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_TYPES = {".pdf", ".docx", ".txt", ".md"}
UPLOAD_READ_CHUNK = 1024 * 1024


async def _store_upload(file: UploadFile, destination: Path, max_bytes: int) -> int:
    """Copy an upload to disk in chunks, stopping as soon as it exceeds max_bytes.

    Returns the size in bytes. On any error the partial file is removed.
    """
    size = 0
    try:
        with open(destination, "wb") as out:
            while chunk := await file.read(UPLOAD_READ_CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File too large. Max size: {settings.MAX_UPLOAD_SIZE_MB}MB",
                    )
                out.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return size


def _safe_upload_name(filename: str) -> str:
    """Return a basename-only filename with conservative characters."""
    original_name = Path(filename or "").name
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", original_name).strip("._")
    if not safe_name:
        raise HTTPException(status_code=400, detail="Uploaded file must have a valid filename")
    return safe_name


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    description: str = Form(None),
    tags: str = Form(""),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    """
    Upload a new document and enqueue ingestion.

    Args:
        background_tasks: FastAPI background task queue
        file: Uploaded file
        title: Document title
        description: Optional description
        tags: Comma-separated tags
        current_user: Authenticated user
        db: Database session

    Returns:
        Created document metadata
    """
    safe_name = _safe_upload_name(file.filename or "")
    file_ext = Path(safe_name).suffix.lower()
    if file_ext not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Allowed: {', '.join(sorted(ALLOWED_TYPES))}",
        )

    upload_dir = settings.upload_dir_path / str(current_user.id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid4().hex}_{safe_name}"
    file_path = upload_dir / stored_name

    file_size = await _store_upload(file, file_path, settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024)

    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else []
    document = Document(
        user_id=current_user.id,
        title=title,
        description=description,
        tags=tag_list,
        file_path=str(file_path),
        file_name=safe_name,
        file_size=file_size,
        file_type=file_ext,
        status="pending",
    )

    db.add(document)
    await db.commit()
    await db.refresh(document)

    background_tasks.add_task(
        ingestion_service.process_document,
        document.id,
        current_user.id,
        file_path,
    )

    return DocumentResponse.model_validate(document)


@router.get("/", response_model=DocumentListResponse)
async def list_documents(
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentListResponse:
    """List user's documents with pagination."""
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    offset = (page - 1) * page_size

    query = (
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(query)
    documents = result.scalars().all()

    count_query = select(func.count()).select_from(Document).where(
        Document.user_id == current_user.id
    )
    count_result = await db.execute(count_query)
    total = count_result.scalar() or 0

    return DocumentListResponse(
        documents=[DocumentResponse.model_validate(d) for d in documents],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    """Get document by ID."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    return DocumentResponse.model_validate(document)


@router.get("/{document_id}/status", response_model=DocumentResponse)
async def get_document_status(
    document_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    """Get document ingestion status."""
    return await get_document(document_id, current_user, db)


@router.post("/{document_id}/reprocess", response_model=DocumentResponse)
async def reprocess_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentResponse:
    """Queue ingestion again, e.g. after a failure or an embedding model change."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if document.status in ("pending", "processing"):
        raise HTTPException(status_code=409, detail="Document is already being processed")

    file_path = Path(document.file_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=410,
            detail=(
                "The uploaded file is no longer on disk. "
                "Delete the document and upload it again."
            ),
        )

    document.status = "pending"
    document.error_message = None
    await db.commit()
    await db.refresh(document)

    background_tasks.add_task(
        ingestion_service.process_document,
        document.id,
        current_user.id,
        file_path,
    )
    return DocumentResponse.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a document, its stored file, and its vector chunks."""
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        await qdrant_service.delete_document_chunks(current_user.id, document_id)
    except Exception as exc:
        logger.warning(f"Could not delete Qdrant chunks for document {document_id}: {exc}")

    file_path = Path(document.file_path)
    if file_path.exists():
        try:
            file_path.unlink()
        except OSError as exc:
            logger.warning(f"Could not delete uploaded file {file_path}: {exc}")

    await db.delete(document)
    await db.commit()
