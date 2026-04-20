# AvukatBey — Turkish Legal RAG API

A Retrieval-Augmented Generation (RAG) system for Turkish law. Ask questions in Turkish or English and get answers grounded in the Turkish Constitution, laws, regulations, and presidential decrees.

---

## Stack

| Layer | Technology |
|---|---|
| Embeddings | `paraphrase-multilingual-MiniLM-L12-v2` (sentence-transformers) |
| Vector store | ChromaDB (persistent, local) |
| LLM | GPT4All — `DeepSeek-R1-Distill-Qwen-14B-Q4_0.gguf` |
| API | FastAPI |
| UI | Streamlit |
| Data pipeline | Async crawler → Bedesten API |

---

## Project Structure

```
AvukatBey/
├── config.py                  # Central config (model names, paths, RAG settings)
├── embed_and_store.py         # One-time indexing: parse → embed → ChromaDB
├── rag.py                     # Core RAG logic: retrieval + generation
├── main.py                    # FastAPI app
├── ui.py                      # Streamlit frontend
├── pipeline/                  # Async data ingestion pipeline
│   └── run.py                 # Pipeline CLI entry point
├── parsed/                    # Parsed JSON legal documents (gitignored)
│   ├── constitution/
│   ├── laws/
│   ├── regulations/
│   └── presidential_decrees/
├── raw_store/                 # Raw HTML from Bedesten API (gitignored)
├── chunks/                    # Chunked documents (gitignored)
├── constitution_db/           # ChromaDB vector store (gitignored)
└── pipeline_state/            # Crawler progress state (gitignored)
```

---

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Usage

### 1. Ingest legal data

Run the pipeline to fetch and parse documents from the Bedesten API:

```bash
# Full ingestion (all document types)
python -m pipeline.run

# Specific types only
python -m pipeline.run --types KANUN CB_KARARNAME

# Dry run — fetch first page per type, no storage
python -m pipeline.run --dry-run

# Count documents per type (no download)
python -m pipeline.run --count-only
```

Pipeline options:

| Flag | Default | Description |
|---|---|---|
| `--types` | all | Document types to ingest |
| `--raw-dir` | `./raw_store` | Raw HTML storage |
| `--parsed-dir` | `./parsed` | Parsed JSON output |
| `--chunks-dir` | `./chunks` | Chunk JSON output |
| `--state-dir` | `./pipeline_state` | Crawl progress state |
| `--rps` | `0.2` | Requests per second to Bedesten API |

### 2. Build the vector index

Embed all parsed documents and store them in ChromaDB:

```bash
python embed_and_store.py
```

This reads from `./parsed/` and writes to `./constitution_db/`. Re-run whenever the parsed data changes.

### 3. Start the API

```bash
uvicorn main:app --reload
```

API will be available at `http://127.0.0.1:8000`. Interactive docs at `/docs`.

### 4. Start the UI (optional)

```bash
streamlit run ui.py
```

Requires the FastAPI server to be running first.

---

## API Endpoints

### `POST /ask`

Ask a legal question. Returns an LLM-generated answer grounded in retrieved articles.

```json
{ "question": "What does the constitution say about freedom of expression?", "top_k": 3 }
```

Response:
```json
{
  "question": "...",
  "answer": "...",
  "cited_articles": ["Article 26 — Türkiye Cumhuriyeti Anayasası (CONSTITUTION)"],
  "retrieved_context": ["..."]
}
```

### `POST /search`

Semantic search without LLM — returns raw matching articles.

```json
{ "query": "freedom of speech", "top_k": 5, "doc_type": "CONSTITUTION" }
```

`doc_type` filter options: `CONSTITUTION`, `LAW`, `REGULATION`, `PRESIDENTIAL_DECREES`

### `GET /article/{number}`

Fetch a specific constitutional article by number. Use `0` for the preamble.

```
GET /article/26
```

### `GET /health`

Returns API status, model name, collection name, and document count.

---

## RAG Settings (config.py)

| Setting | Value | Description |
|---|---|---|
| `EMBEDDING_MODEL` | `paraphrase-multilingual-MiniLM-L12-v2` | Multilingual sentence embeddings |
| `TOP_K_RESULTS` | `3` | Articles retrieved per query |
| `MAX_TOKENS` | `512` | Max LLM output tokens |
| `TEMPERATURE` | `0.1` | LLM temperature (low = factual) |
| `GPT4ALL_MODEL` | `DeepSeek-R1-Distill-Qwen-14B-Q4_0.gguf` | ~4.66 GB, downloaded on first run |
