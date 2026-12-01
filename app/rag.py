from __future__ import annotations

from openai import OpenAI

from app.config import get_settings
from app.vector_store import VectorStore

SYSTEM_PROMPT = """You are UniMind AI, a careful university document assistant.
Answer using only the supplied context. If the context does not contain the answer,
say that you could not find it in the uploaded documents. Do not invent dates,
policies, deadlines, fees, or requirements. Cite sources using [S1], [S2], etc.
when making claims. Keep the answer clear and concise."""


class RAGService:
    def __init__(self, store: VectorStore | None = None) -> None:
        self.settings = get_settings()
        self.store = store or VectorStore()
        client_args = {"api_key": self.settings.openai_api_key or "missing-api-key"}
        if self.settings.openai_base_url:
            client_args["base_url"] = self.settings.openai_base_url
        self.client = OpenAI(**client_args)

    def answer(self, question: str, top_k: int = 5) -> dict:
        if not question.strip():
            raise ValueError("Question cannot be empty")
        hits = self.store.search(question, top_k=top_k)
        if not hits:
            return {"answer": "I couldn't find any relevant information. Please upload university documents first.", "sources": []}

        context_parts, sources = [], []
        for index, hit in enumerate(hits, start=1):
            source_id = f"S{index}"
            context_parts.append(f"[{source_id}] File: {hit['source']} | Page: {hit['page']}\n{hit['text']}")
            sources.append({"id": source_id, "source": hit["source"], "page": hit["page"], "distance": hit["distance"], "text": hit["text"]})

        response = self.client.chat.completions.create(
            model=self.settings.openai_model,
            temperature=0.1,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"QUESTION:\n{question}\n\nCONTEXT:\n" + "\n\n".join(context_parts)},
            ],
        )
        answer_text = response.choices[0].message.content or "No answer was generated."
        return {"answer": answer_text, "sources": sources}
