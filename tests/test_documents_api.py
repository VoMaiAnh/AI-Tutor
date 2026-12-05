"""Document recovery after restart and the reprocess endpoint."""

from pathlib import Path

from apps.backend.models import Document
from apps.backend.services.ingestion import INTERRUPTED_MESSAGE, ingestion_service


async def _add_document(client, status: str, file_path: Path) -> int:
    async with client.session_maker() as session:
        document = Document(
            user_id=client.user.id,
            title="Unit 1",
            file_path=str(file_path),
            file_name=file_path.name,
            file_size=10,
            file_type=".txt",
            status=status,
        )
        session.add(document)
        await session.commit()
        return document.id


async def test_recover_interrupted_marks_stuck_documents_failed(client, tmp_path: Path) -> None:
    stuck = await _add_document(client, "processing", tmp_path / "a.txt")
    queued = await _add_document(client, "pending", tmp_path / "b.txt")
    done = await _add_document(client, "completed", tmp_path / "c.txt")

    assert await ingestion_service.recover_interrupted() == 2

    async with client.session_maker() as session:
        statuses = {
            document_id: (await session.get(Document, document_id)).status
            for document_id in (stuck, queued, done)
        }
        message = (await session.get(Document, stuck)).error_message
    assert statuses == {stuck: "failed", queued: "failed", done: "completed"}
    assert message == INTERRUPTED_MESSAGE


async def test_reprocess_requeues_failed_document(client, tmp_path: Path, monkeypatch) -> None:
    file_path = tmp_path / "notes.txt"
    file_path.write_text("Hola")
    document_id = await _add_document(client, "failed", file_path)
    queued: list[tuple] = []

    async def fake_process(*args):
        queued.append(args)

    monkeypatch.setattr(ingestion_service, "process_document", fake_process)

    response = await client.post(f"/api/v1/documents/{document_id}/reprocess")

    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert response.json()["error_message"] is None
    assert queued == [(document_id, client.user.id, file_path)]


async def test_reprocess_rejects_busy_or_missing_files(client, tmp_path: Path) -> None:
    busy = await _add_document(client, "processing", tmp_path / "busy.txt")
    missing = await _add_document(client, "failed", tmp_path / "gone.txt")

    assert (await client.post(f"/api/v1/documents/{busy}/reprocess")).status_code == 409
    assert (await client.post(f"/api/v1/documents/{missing}/reprocess")).status_code == 410
    assert (await client.post("/api/v1/documents/9999/reprocess")).status_code == 404
