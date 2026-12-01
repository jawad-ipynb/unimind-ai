from functools import lru_cache

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.config import get_settings
from app.ingestion import extract_pdf_pages, make_chunks
from app.rag import RAGService
from app.vector_store import VectorStore

app = FastAPI(title="UniMind AI API", version="0.1.0", description="University document RAG assistant")


@lru_cache
def get_store() -> VectorStore:
    return VectorStore()


@lru_cache
def get_rag() -> RAGService:
    return RAGService(store=get_store())


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=12)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "indexed_chunks": get_store().count()}


@app.post("/documents/ingest")
async def ingest(files: list[UploadFile] = File(...)) -> dict:
    settings = get_settings()
    total_chunks = 0
    file_results = []
    for upload in files:
        if not upload.filename or not upload.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")
        content = await upload.read()
        try:
            pages = extract_pdf_pages(content, upload.filename)
            chunks = make_chunks(pages, settings.chunk_size, settings.chunk_overlap)
            count = get_store().add_chunks(chunks)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Could not process {upload.filename}: {exc}") from exc
        total_chunks += count
        file_results.append({"filename": upload.filename, "pages_with_text": len(pages), "chunks_indexed": count})
    return {"message": "Ingestion complete", "total_chunks_indexed": total_chunks, "files": file_results}


@app.post("/query")
def query(request: QueryRequest) -> dict:
    try:
        return get_rag().answer(request.question, request.top_k)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
