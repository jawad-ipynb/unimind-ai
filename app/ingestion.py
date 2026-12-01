from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Iterable

from pypdf import PdfReader


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    source: str
    page: int
    chunk_index: int


def extract_pdf_pages(pdf_bytes: bytes, filename: str) -> list[tuple[str, str, int]]:
    """Extract non-empty text from each PDF page; page numbers are 1-based."""
    reader = PdfReader(BytesIO(pdf_bytes))
    pages: list[tuple[str, str, int]] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append((text, Path(filename).name, page_number))
    return pages


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[str]:
    """Split text into overlapping character chunks, preferring word boundaries."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and smaller than chunk_size")

    normalized = " ".join(text.split())
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + chunk_size, len(normalized))
        if end < len(normalized):
            boundary = normalized.rfind(" ", start, end)
            if boundary > start + chunk_size // 2:
                end = boundary
        piece = normalized[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(normalized):
            break
        start = max(end - overlap, start + 1)
    return chunks


def make_chunks(pages: Iterable[tuple[str, str, int]], chunk_size: int, overlap: int) -> list[DocumentChunk]:
    output: list[DocumentChunk] = []
    for page_text, source, page_number in pages:
        for index, text in enumerate(chunk_text(page_text, chunk_size, overlap)):
            output.append(DocumentChunk(text, source, page_number, index))
    return output
