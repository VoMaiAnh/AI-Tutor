"""Document parsing utilities for extracting text from various formats."""

from pathlib import Path
from typing import Dict, Any

import fitz  # PyMuPDF
from docx import Document as DocxDocument
from loguru import logger


def decode_text(raw: bytes) -> tuple[str, str]:
    """Decode text files saved as UTF-8 (with or without BOM), UTF-16, or Windows-1252.

    Notes written on Windows are often cp1252, which strict UTF-8 decoding rejects.
    Undecodable bytes are replaced rather than failing the whole document.
    """
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "utf-16"
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8 (lossy)"


class DocumentParser:
    """Parser for extracting text and metadata from documents."""

    def parse(self, file_path: Path) -> Dict[str, Any]:
        """
        Parse document and extract text and metadata.

        Args:
            file_path: Path to document file

        Returns:
            Dictionary with 'text', 'metadata', and 'pages' keys
        """
        file_ext = file_path.suffix.lower()

        if file_ext == ".pdf":
            return self._parse_pdf(file_path)
        elif file_ext == ".docx":
            return self._parse_docx(file_path)
        elif file_ext in [".txt", ".md"]:
            return self._parse_text(file_path)
        else:
            raise ValueError(f"Unsupported file format: {file_ext}")

    def _parse_pdf(self, file_path: Path) -> Dict[str, Any]:
        """Parse PDF document using PyMuPDF."""
        logger.info(f"Parsing PDF: {file_path}")

        doc = fitz.open(str(file_path))
        pages = []
        full_text = []

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            pages.append({
                "page_number": page_num + 1,
                "text": text,
                "metadata": {
                    "width": page.rect.width,
                    "height": page.rect.height,
                }
            })
            full_text.append(text)

        doc.close()

        return {
            "text": "\n\n".join(full_text),
            "metadata": {
                "format": "pdf",
                "page_count": len(pages),
                "file_name": file_path.name,
            },
            "pages": pages,
        }

    def _parse_docx(self, file_path: Path) -> Dict[str, Any]:
        """Parse DOCX document using python-docx."""
        logger.info(f"Parsing DOCX: {file_path}")

        doc = DocxDocument(str(file_path))
        paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
        full_text = "\n\n".join(paragraphs)

        return {
            "text": full_text,
            "metadata": {
                "format": "docx",
                "paragraph_count": len(paragraphs),
                "file_name": file_path.name,
            },
            "pages": [{
                "page_number": 1,
                "text": full_text,
            }],
        }

    def _parse_text(self, file_path: Path) -> Dict[str, Any]:
        """Parse plain text or markdown file."""
        logger.info(f"Parsing text: {file_path}")

        text, encoding = decode_text(file_path.read_bytes())

        return {
            "text": text,
            "metadata": {
                "format": file_path.suffix[1:],
                "file_name": file_path.name,
                "char_count": len(text),
                "encoding": encoding,
            },
            "pages": [{
                "page_number": 1,
                "text": text,
            }],
        }


# Singleton instance
parser = DocumentParser()
