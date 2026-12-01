import pytest

from app.ingestion import chunk_text, make_chunks


def test_chunk_text_empty_input():
    assert chunk_text("   ") == []


def test_chunk_text_respects_overlap_and_reconstructs_content():
    text = "alpha beta gamma delta epsilon zeta eta theta"
    chunks = chunk_text(text, chunk_size=20, overlap=5)
    assert len(chunks) > 1
    assert all(chunk for chunk in chunks)
    joined = " ".join(chunks)
    for word in text.split():
        assert word in joined


def test_invalid_overlap_raises():
    with pytest.raises(ValueError):
        chunk_text("hello", chunk_size=10, overlap=10)


def test_make_chunks_keeps_page_metadata():
    pages = [("Some university information here.", "handbook.pdf", 4)]
    chunks = make_chunks(pages, chunk_size=50, overlap=5)
    assert chunks[0].source == "handbook.pdf"
    assert chunks[0].page == 4
    assert chunks[0].chunk_index == 0
