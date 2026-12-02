
import os
import json
import uuid
import sqlite3
from pathlib import Path
from datetime import datetime

import numpy as np
import requests
from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer


# =========================================================
# CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "unimind.db"

DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

app = FastAPI(
    title="UniMind AI",
    description="Persistent university knowledge assistant",
    version="2.0"
)

embedding_model = None


# =========================================================
# DATABASE
# =========================================================

def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_db() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                summary TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                sources_json TEXT DEFAULT '[]',
                created_at TEXT NOT NULL,
                FOREIGN KEY(chat_id) REFERENCES chats(id)
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                chat_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(chat_id) REFERENCES chats(id)
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                document_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                page_number INTEGER,
                chunk_text TEXT NOT NULL,
                embedding_json TEXT NOT NULL,
                FOREIGN KEY(chat_id) REFERENCES chats(id)
            )
        """)


@app.on_event("startup")
def startup():
    initialize_database()


# =========================================================
# HELPERS
# =========================================================

def now():
    return datetime.now().isoformat(timespec="seconds")


def get_embedding_model():
    global embedding_model

    if embedding_model is None:
        embedding_model = SentenceTransformer(
            EMBEDDING_MODEL_NAME
        )

    return embedding_model


def create_embedding(text):
    model = get_embedding_model()

    vector = model.encode(
        text,
        normalize_embeddings=True
    )

    return vector.tolist()


def split_text(text, chunk_size=900, overlap=150):
    """
    Split document text into overlapping chunks.
    """
    text = " ".join(text.split())

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])

        start += chunk_size - overlap

    return chunks


def verify_chat(chat_id):
    with get_db() as db:
        chat = db.execute(
            "SELECT * FROM chats WHERE id = ?",
            (chat_id,)
        ).fetchone()

    if not chat:
        raise HTTPException(
            status_code=404,
            detail="Chat not found"
        )

    return dict(chat)


def save_message(chat_id, role, content, sources=None):
    sources = sources or []

    with get_db() as db:
        db.execute("""
            INSERT INTO messages
            (chat_id, role, content, sources_json, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            chat_id,
            role,
            content,
            json.dumps(sources),
            now()
        ))

        db.execute("""
            UPDATE chats
            SET updated_at = ?
            WHERE id = ?
        """, (now(), chat_id))


def get_chat_messages(chat_id, limit=30):
    with get_db() as db:
        rows = db.execute("""
            SELECT *
            FROM messages
            WHERE chat_id = ?
            ORDER BY id ASC
        """, (chat_id,)).fetchall()

    messages = [dict(row) for row in rows]

    return messages[-limit:]


def get_chat_documents(chat_id):
    with get_db() as db:
        rows = db.execute("""
            SELECT id, filename, created_at
            FROM documents
            WHERE chat_id = ?
            ORDER BY created_at DESC
        """, (chat_id,)).fetchall()

    return [dict(row) for row in rows]


# =========================================================
# RETRIEVAL
# =========================================================

def retrieve_chunks(chat_id, question, top_k=5):
    question_embedding = np.array(
        create_embedding(question),
        dtype=np.float32
    )

    with get_db() as db:
        rows = db.execute("""
            SELECT filename, page_number, chunk_text, embedding_json
            FROM chunks
            WHERE chat_id = ?
        """, (chat_id,)).fetchall()

    if not rows:
        return []

    scored = []

    for row in rows:
        stored_embedding = np.array(
            json.loads(row["embedding_json"]),
            dtype=np.float32
        )

        # Embeddings are normalized, so dot product = cosine similarity.
        score = float(
            np.dot(question_embedding, stored_embedding)
        )

        scored.append({
            "filename": row["filename"],
            "page": row["page_number"],
            "text": row["chunk_text"],
            "score": score
        })

    scored.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return scored[:top_k]


# =========================================================
# ANSWER GENERATION
# =========================================================

def generate_answer(question, history, retrieved_chunks):
    context = "\n\n".join([
        (
            f"Source: {item['filename']}, "
            f"Page: {item['page']}\n"
            f"{item['text']}"
        )
        for item in retrieved_chunks
    ])

    if not context:
        return (
            "I couldn't find any uploaded documents in this chat yet. "
            "Upload a PDF first, then ask your question."
        )

    # If an OpenAI API key is configured, generate a grounded answer.
    if OPENAI_API_KEY:

        conversation = []

        for message in history[-10:]:
            if message["role"] in ["user", "assistant"]:
                conversation.append({
                    "role": message["role"],
                    "content": message["content"]
                })

        conversation.append({
            "role": "user",
            "content": f"""
Use the following document excerpts to answer the question.

Rules:
- Answer using the provided document context.
- If the context does not contain the answer, say so.
- Do not invent facts or citations.
- Cite sources using the filename and page number.
- Use earlier chat messages to understand follow-up questions.

DOCUMENT CONTEXT:
{context}

QUESTION:
{question}
"""
        })

        try:
            response = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": OPENAI_MODEL,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are UniMind AI, a helpful university "
                                "study assistant. Give clear, accurate, "
                                "document-grounded answers."
                            )
                        },
                        *conversation
                    ],
                    "temperature": 0.2
                },
                timeout=120
            )

            response.raise_for_status()

            data = response.json()

            return data["choices"][0]["message"]["content"]

        except Exception as error:
            print("OpenAI generation error:", error)

    # Local fallback: show relevant retrieved passages.
    excerpts = []

    for item in retrieved_chunks:
        excerpts.append(
            f"**{item['filename']} — Page {item['page']}**\n\n"
            f"{item['text']}"
        )

    return (
        "I found these relevant passages in your uploaded documents. "
        "Configure an OpenAI API key to enable generated conversational "
        "answers.\n\n"
        + "\n\n---\n\n".join(excerpts)
    )


# =========================================================
# REQUEST MODELS
# =========================================================

class CreateChatRequest(BaseModel):
    title: str = "New Chat"


class AskRequest(BaseModel):
    question: str
    top_k: int = 5


# =========================================================
# API ROUTES
# =========================================================

@app.get("/")
def root():
    return {
        "name": "UniMind AI",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "ai_enabled": bool(OPENAI_API_KEY)
    }


# ---------------- CREATE CHAT ----------------

@app.post("/chats")
def create_chat(request: CreateChatRequest):
    chat_id = str(uuid.uuid4())
    timestamp = now()

    title = request.title.strip() or "New Chat"

    with get_db() as db:
        db.execute("""
            INSERT INTO chats
            (id, title, summary, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            chat_id,
            title,
            "",
            timestamp,
            timestamp
        ))

    return {
        "id": chat_id,
        "title": title,
        "created_at": timestamp,
        "updated_at": timestamp
    }


# ---------------- LIST RECENT CHATS ----------------

@app.get("/chats")
def list_chats():
    with get_db() as db:
        rows = db.execute("""
            SELECT
                c.id,
                c.title,
                c.created_at,
                c.updated_at,
                (
                    SELECT content
                    FROM messages m
                    WHERE m.chat_id = c.id
                    ORDER BY m.id DESC
                    LIMIT 1
                ) AS last_message
            FROM chats c
            ORDER BY c.updated_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


# ---------------- GET CHAT HISTORY ----------------

@app.get("/chats/{chat_id}")
def get_chat(chat_id: str):
    chat = verify_chat(chat_id)

    messages = get_chat_messages(chat_id, limit=1000)
    documents = get_chat_documents(chat_id)

    for message in messages:
        try:
            message["sources"] = json.loads(
                message.pop("sources_json", "[]")
            )
        except Exception:
            message["sources"] = []

    return {
        "chat": chat,
        "messages": messages,
        "documents": documents
    }


# ---------------- DELETE CHAT ----------------

@app.delete("/chats/{chat_id}")
def delete_chat(chat_id: str):
    verify_chat(chat_id)

    with get_db() as db:
        db.execute(
            "DELETE FROM messages WHERE chat_id = ?",
            (chat_id,)
        )

        db.execute(
            "DELETE FROM chunks WHERE chat_id = ?",
            (chat_id,)
        )

        db.execute(
            "DELETE FROM documents WHERE chat_id = ?",
            (chat_id,)
        )

        db.execute(
            "DELETE FROM chats WHERE id = ?",
            (chat_id,)
        )

    return {"success": True}


# ---------------- UPLOAD DOCUMENTS ----------------

@app.post("/chats/{chat_id}/documents")
async def upload_documents(
    chat_id: str,
    files: list[UploadFile] = File(...)
):
    verify_chat(chat_id)

    processed_files = []

    for file in files:

        if not file.filename.lower().endswith(".pdf"):
            continue

        document_id = str(uuid.uuid4())

        safe_filename = Path(file.filename).name

        stored_path = (
            UPLOAD_DIR
            / f"{document_id}_{safe_filename}"
        )

        content = await file.read()

        with open(stored_path, "wb") as output_file:
            output_file.write(content)

        try:
            reader = PdfReader(str(stored_path))
        except Exception:
            stored_path.unlink(missing_ok=True)

            raise HTTPException(
                status_code=400,
                detail=f"Could not read PDF: {safe_filename}"
            )

        timestamp = now()

        with get_db() as db:
            db.execute("""
                INSERT INTO documents
                (id, chat_id, filename, stored_path, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                document_id,
                chat_id,
                safe_filename,
                str(stored_path),
                timestamp
            ))

        total_chunks = 0

        for page_index, page in enumerate(reader.pages, start=1):

            page_text = page.extract_text() or ""

            text_chunks = split_text(page_text)

            for chunk in text_chunks:

                embedding = create_embedding(chunk)

                with get_db() as db:
                    db.execute("""
                        INSERT INTO chunks
                        (
                            chat_id,
                            document_id,
                            filename,
                            page_number,
                            chunk_text,
                            embedding_json
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        chat_id,
                        document_id,
                        safe_filename,
                        page_index,
                        chunk,
                        json.dumps(embedding)
                    ))

                total_chunks += 1

        processed_files.append({
            "filename": safe_filename,
            "pages": len(reader.pages),
            "chunks": total_chunks
        })

    return {
        "success": True,
        "files": processed_files
    }


# ---------------- CHAT / ASK QUESTION ----------------

@app.post("/chats/{chat_id}/messages")
def send_message(chat_id: str, request: AskRequest):
    chat = verify_chat(chat_id)

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    # Rename chat using the first question.
    if chat["title"] == "New Chat":
        title = question[:55]

        if len(question) > 55:
            title += "..."

        with get_db() as db:
            db.execute("""
                UPDATE chats
                SET title = ?, updated_at = ?
                WHERE id = ?
            """, (title, now(), chat_id))

    save_message(
        chat_id,
        "user",
        question
    )

    # Get earlier conversation for follow-up context.
    history = get_chat_messages(
        chat_id,
        limit=20
    )

    retrieved_chunks = retrieve_chunks(
        chat_id,
        question,
        top_k=max(1, min(request.top_k, 10))
    )

    answer = generate_answer(
        question,
        history[:-1],
        retrieved_chunks
    )

    sources = [
        {
            "filename": item["filename"],
            "page": item["page"],
            "score": round(item["score"], 4),
            "text": item["text"][:500]
        }
        for item in retrieved_chunks
    ]

    save_message(
        chat_id,
        "assistant",
        answer,
        sources
    )

    return {
        "answer": answer,
        "sources": sources
    }
