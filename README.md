# UniMind AI — University Knowledge Assistant

A document-grounded university assistant built with Retrieval-Augmented Generation (RAG). Upload course outlines, policies, handouts, and assignment PDFs; ask questions and receive answers with source citations.

> **Status:** Initial MVP scaffold. PDF ingestion, semantic retrieval, API endpoints, and a Streamlit interface are implemented. A compatible LLM API key is required for generated answers.

## Features

- PDF text extraction with page metadata
- Chunking with configurable size and overlap
- Semantic embeddings using Sentence Transformers
- Persistent vector storage using ChromaDB
- Similarity retrieval with source/page citations
- FastAPI backend
- Streamlit frontend
- Docker Compose setup
- Basic tests

## Architecture

```text
PDF upload
   │
   ▼
PyPDF → text by page → overlapping chunks
   │
   ▼
Sentence Transformers embeddings → ChromaDB
                                      │
User question → question embedding → top-k chunks
                                      │
                                      ▼
                              LLM answer + citations
```

## Quick start

### 1. Create an environment

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Set `OPENAI_API_KEY` in `.env`. The app uses the OpenAI API by default; configure `OPENAI_BASE_URL` and `OPENAI_MODEL` for a compatible provider.

### 3. Run the API

```bash
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

### 4. Run the web UI

In a second terminal:

```bash
streamlit run app/ui.py
```

## Example workflow

1. Open the Streamlit page.
2. Upload one or more university PDF documents.
3. Wait for ingestion to complete.
4. Ask a question grounded in the uploaded material.
5. Review the answer and its source/page citations.

## API

- `GET /health` — service status
- `POST /documents/ingest` — upload one or more PDFs
- `POST /query` — ask a question

Example query:

```json
{
  "question": "What are the submission requirements?",
  "top_k": 5
}
```

## Configuration

See `.env.example` for all environment variables.

## Important limitations

- The assistant can only answer from documents that have been ingested.
- A source citation identifies the retrieved PDF page; always verify critical academic or administrative information in the original document.
- Scanned PDFs without a text layer need OCR, which is not included in this MVP.
- This project does not include authentication or user-level document isolation yet. Do not deploy it publicly with private documents until those features are added.

## Roadmap

- [ ] Add OCR for scanned PDFs
- [ ] Add document deletion and collection management
- [ ] Add chat history
- [ ] Add authentication and per-user document access
- [ ] Add hybrid search (BM25 + semantic)
- [ ] Add evaluation dataset and RAG quality metrics
- [ ] Add CI workflow and deployment guide

## License
MIT — see `LICENSE`.
