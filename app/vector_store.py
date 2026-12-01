from __future__ import annotations

import hashlib
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from app.config import get_settings
from app.ingestion import DocumentChunk


class VectorStore:
    def __init__(self) -> None:
        settings = get_settings()
        Path(settings.chroma_path).mkdir(parents=True, exist_ok=True)
        self.embedder = SentenceTransformer(settings.embedding_model)
        self.client = chromadb.PersistentClient(path=settings.chroma_path)
        self.collection = self.client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: list[DocumentChunk]) -> int:
        if not chunks:
            return 0
        ids, texts, metadatas = [], [], []
        for chunk in chunks:
            identity = f"{chunk.source}|{chunk.page}|{chunk.chunk_index}|{chunk.text}"
            ids.append(hashlib.sha256(identity.encode("utf-8")).hexdigest())
            texts.append(chunk.text)
            metadatas.append({
                "source": chunk.source,
                "page": int(chunk.page),
                "chunk_index": int(chunk.chunk_index),
            })
        embeddings = self.embedder.encode(texts, normalize_embeddings=True).tolist()
        self.collection.upsert(ids=ids, documents=texts, metadatas=metadatas, embeddings=embeddings)
        return len(texts)

    def search(self, question: str, top_k: int = 5) -> list[dict]:
        query_embedding = self.embedder.encode([question], normalize_embeddings=True).tolist()[0]
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=max(1, min(top_k, 12)),
            include=["documents", "metadatas", "distances"],
        )
        hits: list[dict] = []
        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        for document, metadata, distance in zip(docs, metas, distances):
            hits.append({"text": document, "source": metadata["source"], "page": metadata["page"], "distance": distance})
        return hits

    def count(self) -> int:
        return self.collection.count()
