from __future__ import annotations

import os
from typing import Optional

import chromadb
from gpt4all import GPT4All
from sentence_transformers import SentenceTransformer

from config import (
    CHROMA_DB_PATH,
    COLLECTION_NAME,
    EMBEDDING_MODEL,
    GPT4ALL_MODEL,
    MAX_TOKENS,
    SYSTEM_PROMPT,
    TEMPERATURE,
    TOP_K_RESULTS,
)

_model: Optional[GPT4All] = None
_embedder: Optional[SentenceTransformer] = None
_collection = None


def get_model() -> GPT4All:
    global _model
    if _model is None:
        _model = GPT4All(
            GPT4ALL_MODEL,
            model_path=os.path.expanduser("~/Library/Application Support/nomic.ai/GPT4All"),
        )
    return _model


def get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformer(EMBEDDING_MODEL)
    return _embedder


def get_collection():
    global _collection
    if _collection is None:
        try:
            client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
            _collection = client.get_collection(name=COLLECTION_NAME)
        except Exception as e:
            raise RuntimeError(
                f"Failed to load ChromaDB collection '{COLLECTION_NAME}': {e}. "
                "Run: python embed_and_store.py"
            )
    return _collection


def _clean(text: str) -> str:
    return text.replace("\u0000", "").replace("\x00", "").strip()


def retrieve_articles(
    question: str,
    top_k: int = TOP_K_RESULTS,
    doc_type: Optional[str] = None,
) -> list[dict]:
    """
    Embed the question and query ChromaDB for the most relevant articles.
    All documents are in Turkish; cross-lingual retrieval works via the
    multilingual embedding model.

    Args:
        question: The user's question (Turkish or English).
        top_k:    Number of results to return.
        doc_type: Optional filter — e.g. "CONSTITUTION", "LAW", "REGULATION".
    """
    embedder = get_embedder()
    collection = get_collection()

    query_embedding = embedder.encode([question])[0].tolist()

    query_kwargs: dict = {
        "query_embeddings": [query_embedding],
        "n_results": top_k,
        "include": ["documents", "metadatas"],
    }

    if doc_type is not None:
        query_kwargs["where"] = {"doc_type": doc_type}

    results = collection.query(**query_kwargs)

    articles: list[dict] = []
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    for doc, meta in zip(documents, metadatas):
        articles.append(
            {
                "text": _clean(doc),
                "article_number": meta.get("article_number", "?"),
                "article_type": meta.get("article_type", "main"),
                "doc_type": meta.get("doc_type", ""),
                "title": meta.get("title", ""),
                "source": meta.get("source", ""),
            }
        )

    return articles


def ask(question: str, top_k: int = TOP_K_RESULTS) -> dict:
    """
    Full RAG pipeline:
    1. Retrieve top-k relevant Turkish articles via multilingual embedding.
    2. Build a grounded prompt with the retrieved context.
    3. Generate an answer via GPT4All in the same language as the question.
    """
    retrieved = retrieve_articles(question, top_k=top_k)

    context_parts: list[str] = []
    cited_articles: list[str] = []
    retrieved_context: list[str] = []

    for art in retrieved:
        number = art["article_number"]
        article_type = art["article_type"]
        title = art["title"]
        doc_type = art["doc_type"]
        text = art["text"]

        label = "Preamble" if article_type == "preamble" else f"Article {number}"
        source_label = f"{title} ({doc_type})" if title else doc_type

        context_parts.append(f"[{label} — {source_label}]\n{text}")
        cited_articles.append(f"{label} — {source_label}")
        retrieved_context.append(text[:300])

    context_block = "\n\n".join(context_parts)

    grounded_prompt = (
        f"The following legal articles are provided as context (in Turkish):\n\n"
        f"{context_block}\n\n"
        f"Based ONLY on the above articles, answer the following question:\n"
        f"{question}"
    )

    model = get_model()

    with model.chat_session(system_prompt=SYSTEM_PROMPT):
        answer: str = model.generate(
            grounded_prompt,
            max_tokens=MAX_TOKENS,
            temp=TEMPERATURE,
        )

    return {
        "question": question,
        "answer": answer.strip(),
        "cited_articles": cited_articles,
        "retrieved_context": retrieved_context,
    }
