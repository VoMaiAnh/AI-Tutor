"""Chunking, text decoding, upload storage, retrieval resilience, and settings."""

import io
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException, UploadFile
from pydantic import ValidationError

from apps.backend.api.routes.documents import _store_upload
from apps.backend.core.config import Settings
from apps.backend.services import retrieval
from apps.backend.services.chunker import ChunkingService
from apps.backend.services.parser import DocumentParser, decode_text


def test_chunker_splits_chinese_at_sentence_ends() -> None:
    text = "我喜欢学习中文。" * 20  # 8 characters per sentence, no spaces
    chunker = ChunkingService(chunk_size=50, chunk_overlap=0)

    chunks = chunker.chunk_text(text)

    assert len(chunks) > 1
    assert all(chunk["content"].endswith("。") for chunk in chunks)


def test_chunker_prefers_latest_sentence_end_and_avoids_mid_word_cuts() -> None:
    chunker = ChunkingService(chunk_size=40, chunk_overlap=0)

    sentences = chunker.chunk_text("Hola. Me llamo Ana! Vivo en Madrid? Sí. " * 3)
    words = chunker.chunk_text("palabra " * 30)

    assert all(chunk["content"][-1] in ".!?" for chunk in sentences[:-1])
    assert all(chunk["content"].split()[-1] == "palabra" for chunk in words)


@pytest.mark.parametrize(
    ("raw", "expected_encoding"),
    [
        ("Él está aquí".encode("utf-8"), "utf-8-sig"),
        ("﻿Él está aquí".encode("utf-8"), "utf-8-sig"),
        ("Él está aquí".encode("cp1252"), "cp1252"),
        ("Él está aquí".encode("utf-16"), "utf-16"),
    ],
)
def test_decode_text_handles_common_encodings(raw: bytes, expected_encoding: str) -> None:
    text, encoding = decode_text(raw)

    assert text == "Él está aquí"
    assert encoding == expected_encoding


def test_text_parser_reads_cp1252_file(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    path.write_bytes("Ça va? Très bien, merci.".encode("cp1252"))

    parsed = DocumentParser().parse(path)

    assert parsed["text"] == "Ça va? Très bien, merci."


async def test_store_upload_writes_file_within_limit(tmp_path: Path) -> None:
    destination = tmp_path / "ok.txt"
    upload = UploadFile(io.BytesIO(b"x" * 3000), filename="ok.txt")

    size = await _store_upload(upload, destination, max_bytes=5000)

    assert size == 3000
    assert destination.read_bytes() == b"x" * 3000


async def test_store_upload_rejects_large_and_empty_files(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("apps.backend.api.routes.documents.UPLOAD_READ_CHUNK", 1024)
    too_big = tmp_path / "big.txt"
    empty = tmp_path / "empty.txt"

    with pytest.raises(HTTPException) as too_big_error:
        await _store_upload(UploadFile(io.BytesIO(b"x" * 5000), filename="b"), too_big, 2048)
    with pytest.raises(HTTPException) as empty_error:
        await _store_upload(UploadFile(io.BytesIO(b""), filename="e"), empty, 2048)

    assert too_big_error.value.status_code == 413
    assert empty_error.value.status_code == 400
    assert not too_big.exists() and not empty.exists()


async def test_retrieval_returns_nothing_when_embeddings_are_unavailable(monkeypatch) -> None:
    async def allowed(*_args):
        return [1]

    async def unavailable(*_args, **_kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(retrieval.retrieval_service, "_allowed_document_ids", allowed)
    monkeypatch.setattr(retrieval.embedding_service, "embed_text", unavailable)

    citations = await retrieval.retrieval_service.retrieve(
        db=None, user_id=1, query="hola", document_ids=[1]
    )

    assert citations == []


async def test_retrieval_skips_search_without_completed_documents(monkeypatch) -> None:
    async def none_allowed(*_args):
        return []

    async def fail(*_args, **_kwargs):
        raise AssertionError("should not embed")

    monkeypatch.setattr(retrieval.retrieval_service, "_allowed_document_ids", none_allowed)
    monkeypatch.setattr(retrieval.embedding_service, "embed_text", fail)

    assert await retrieval.retrieval_service.retrieve(db=None, user_id=1, query="hola") == []


def test_settings_reject_placeholder_secrets_outside_development() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT="production")

    Settings(_env_file=None, ENVIRONMENT="development")
    Settings(
        _env_file=None,
        ENVIRONMENT="production",
        JWT_SECRET_KEY="a-real-secret",
        SECRET_KEY="another-real-secret",
    )


def test_sql_echo_is_independent_of_debug() -> None:
    settings = Settings(_env_file=None, DEBUG=True)

    assert settings.SQL_ECHO is False
