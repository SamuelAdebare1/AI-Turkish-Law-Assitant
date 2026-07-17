from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from functools import partial
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import rag
from config import COLLECTION_NAME, GPT4ALL_MODEL, MAX_TOKENS, TOP_K_RESULTS

# Origins allowed to call the API.  Override in production via the
# CORS_ORIGINS environment variable (comma-separated list of URLs).
_cors_origins_env = os.getenv("CORS_ORIGINS", "")
CORS_ORIGINS: list[str] = (
    [o.strip() for o in _cors_origins_env.split(",") if o.strip()]
    if _cors_origins_env
    else ["http://localhost:3001", "http://localhost:5173"]
)


# ---------------------------------------------------------------------------
# Pydantic request models
# ---------------------------------------------------------------------------

class AskRequest(BaseModel):
    question: str
    top_k: int = TOP_K_RESULTS
    max_tokens: int = MAX_TOKENS


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    doc_type: Optional[str] = None  # e.g. "CONSTITUTION", "LAW", "REGULATION"


# ---------------------------------------------------------------------------
# Lifespan (startup check)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Check ChromaDB on startup and warn if it is empty."""
    try:
        collection = rag.get_collection()
        count = collection.count()
        if count == 0:
            print(
                "WARNING: ChromaDB is empty. Run: python embed_and_store.py first"
            )
        else:
            print(f"Ready. {count} legal documents loaded.")
    except Exception:
        print(
            "WARNING: ChromaDB is empty. Run: python embed_and_store.py first"
        )
    yield


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="AvukatBey — Turkish Legal RAG API",
    description=(
        "A Retrieval-Augmented Generation API grounded in Turkish law. "
        "Supports questions in both Turkish and English."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Allow any external origin to reach the API (browsers, mobile apps, etc.).
# Tighten `allow_origins` to a specific domain list in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Serializes all /ask requests so only one inference runs at a time.
# run_in_executor() keeps the event loop unblocked but does not provide
# parallel inference — the model is not thread-safe under concurrent load.
# Queuing is the honest behaviour; a hidden race condition is worse.
model_lock = asyncio.Lock()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/")
def root():
    """Return API metadata and a list of available endpoints."""
    return {
        "api": "AvukatBey — Turkish Constitutional Law API",
        "version": "1.0.0",
        "endpoints": [
            "POST /ask",
            "GET  /article/{number}",
            "POST /search",
            "GET  /health",
            "GET  /docs",
        ],
        "interactive_docs": "/docs",
    }


@app.get("/health")
def health():
    """Return server status, model name, collection name, and document count."""
    try:
        collection = rag.get_collection()
        count = collection.count()
        status = "ok"
    except Exception as exc:
        return {
            "status": "degraded",
            "model": GPT4ALL_MODEL,
            "collection": COLLECTION_NAME,
            "document_count": 0,
            "error": str(exc),
        }

    return {
        "status": status,
        "model": GPT4ALL_MODEL,
        "collection": COLLECTION_NAME,
        "document_count": count,
    }


@app.post("/ask")
async def ask_question(request: AskRequest):
    """
    Ask a legal question grounded in Turkish law.

    The question can be in Turkish or English. The API auto-detects the
    language, retrieves the most relevant legal articles, and generates a
    grounded answer via GPT4All.
    """
    try:
        async with model_lock:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                partial(
                    rag.ask,
                    question=request.question,
                    top_k=request.top_k,
                    max_tokens=request.max_tokens,
                ),
            )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return result


@app.get("/article/{number}")
def get_article(number: str):
    """
    Retrieve a constitution article by its number.

    - **number**: Article number as a string (e.g. "26", "0" for preamble).

    Tries article types in order: main → preamble → provisional.
    Returns HTTP 404 if no matching article is found.
    """
    try:
        collection = rag.get_collection()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    for article_type in ["main", "preamble", "provisional"]:
        chunk_id = f"constitution_{article_type}_{number}"
        try:
            result = collection.get(ids=[chunk_id], include=["documents", "metadatas"])
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"ChromaDB error: {exc}")

        documents = result.get("documents", [])
        metadatas = result.get("metadatas", [])

        if documents and documents[0]:
            content = documents[0].replace("\u0000", "").replace("\x00", "").strip()
            meta = metadatas[0] if metadatas else {}
            return {
                "article_number": meta.get("article_number", number),
                "article_type": meta.get("article_type", article_type),
                "title": meta.get("title", ""),
                "content": content,
            }

    raise HTTPException(status_code=404, detail=f"Article {number} not found.")


@app.post("/search")
def search_articles(request: SearchRequest):
    """
    Search for relevant legal articles without calling the LLM.

    - **query**: The search query (Turkish or English).
    - **top_k**: Number of results to return (default: 5).
    - **doc_type**: Optional filter — "CONSTITUTION", "LAW", "REGULATION", "PRESIDENTIAL_DECREE", "YARGITAY", "DANISTAY", "ANAYASA_MAHKEMESI".
    """
    try:
        results = rag.retrieve_articles(
            question=request.query,
            top_k=request.top_k,
            doc_type=request.doc_type,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return results
