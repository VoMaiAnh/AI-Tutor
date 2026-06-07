"""Document upload utility tests."""

from pathlib import Path

import pytest
from fastapi import HTTPException

from apps.backend.api.routes.documents import ALLOWED_TYPES, _safe_upload_name


def test_safe_upload_name_strips_path_segments() -> None:
    assert _safe_upload_name("../notes/chapter 1.pdf") == "chapter_1.pdf"


def test_safe_upload_name_rejects_empty_filename() -> None:
    with pytest.raises(HTTPException):
        _safe_upload_name("")


def test_docx_suffix_is_allowed() -> None:
    safe_name = _safe_upload_name("lesson.docx")

    assert Path(safe_name).suffix.lower() in ALLOWED_TYPES
