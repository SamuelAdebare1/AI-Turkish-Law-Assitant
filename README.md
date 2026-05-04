# AvukatBey — Turkish Legal RAG API

A Retrieval-Augmented Generation (RAG) system for Turkish law. Ask questions in Turkish or English and get answers grounded in the Turkish Constitution, laws, regulations, presidential decrees, and court decisions from Yargıtay, Danıştay, and Anayasa Mahkemesi.

---

## Stack

| Layer         | Technology                                                      |
| ------------- | --------------------------------------------------------------- |
| Embeddings    | `paraphrase-multilingual-MiniLM-L12-v2` (sentence-transformers) |
| Vector store  | ChromaDB (persistent, local)                                    |
| LLM           | GPT4All — `Meta-Llama-3.1-8B-Instruct-128k-Q4_0.gguf`           |
| API           | FastAPI                                                         |
| UI            | React 18 + Vite                                                 |
| Data pipeline | Async crawlers → Bedesten API + court portals                   |

---

## Data Sources

### Legislation (Bedesten API — `bedesten.adalet.gov.tr`)

| Type            | Description                  |
| --------------- | ---------------------------- |
| `KANUN`         | Laws                         |
| `CB_KARARNAME`  | Presidential decrees         |
| `YONETMELIK`    | Regulations                  |
| `CB_YONETMELIK` | Presidential regulations     |
| `KKY`           | Council of Ministers decrees |
| `UY`            | Implementation regulations   |

### Court Decisions (court portals)

| Court               | Portal                                    |
| ------------------- | ----------------------------------------- |
| Yargıtay            | `karararama.yargitay.gov.tr`              |
| Danıştay            | `karararama.danistay.gov.tr`              |
| Anayasa Mahkemesi   | `normkararlarbilgibankasi.anayasa.gov.tr` |

---

## Project Structure

```
AvukatBey/
├── config.py                  # Central config (model names, paths, RAG settings)
├── embed_and_store.py         # One-time indexing: parse → embed → ChromaDB
├── rag.py                     # Core RAG logic: retrieval + generation
├── main.py                    # FastAPI app
├── frontend/                  # React + Vite frontend
│   ├── src/
│   │   ├── App.jsx            # Main application component
│   │   ├── App.css            # Styles
│   │   ├── main.jsx           # Entry point
│   │   └── translations.js    # EN/TR translation strings
│   ├── index.html
│   ├── vite.config.js
│   └── package.json
├── pipeline/                  # Async data ingestion pipeline
│   ├── run.py                 # Pipeline CLI entry point
│   ├── ingestion/
│   │   ├── bedesten_client.py # Bedesten API client (legislation)
│   │   ├── crawler.py         # Legislation crawler
│   │   ├── yargitay_client.py # Yargıtay decision client
│   │   ├── danistay_client.py # Danıştay decision client
│   │   ├── anayasa_client.py  # Anayasa Mahkemesi decision client
│   │   └── court_crawler.py   # Court decision crawler
│   ├── parsing/               # HTML parsers and text normalizers
│   ├── chunking/              # Legal-aware document chunker
│   ├── storage/               # Raw document store
│   └── models/                # Pydantic document models
├── parsed/                    # Parsed JSON legal documents (gitignored)
│   ├── constitution/
│   ├── laws/
│   ├── regulations/
│   ├── presidential_decrees/
│   └── courts/                # Court decisions (Yargıtay, Danıştay, Anayasa)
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

Install frontend dependencies:

```bash
cd frontend
npm install
```

---

## Usage

### 1. Ingest legislation

Fetch and parse documents from the Bedesten API:

```bash
# Full ingestion (all legislation types)
python -m pipeline.run

# Specific types only
python -m pipeline.run --types KANUN CB_KARARNAME

# Fetch specific laws by mevzuat number
python -m pipeline.run --mevzuat-no 4857 4721 6098

# Dry run — fetch first page per type, no storage
python -m pipeline.run --dry-run

# Count documents per type (no download)
python -m pipeline.run --count-only
```

Legislation pipeline options:

| Flag           | Default            | Description                         |
| -------------- | ------------------ | ----------------------------------- |
| `--types`      | all                | Document types to ingest            |
| `--mevzuat-no` | —                  | Fetch specific KANUN laws by number |
| `--raw-dir`    | `./raw_store`      | Raw HTML storage                    |
| `--parsed-dir` | `./parsed`         | Parsed JSON output                  |
| `--chunks-dir` | `./chunks`         | Chunk JSON output                   |
| `--state-dir`  | `./pipeline_state` | Crawl progress state                |
| `--rps`        | `0.2`              | Requests per second to Bedesten API |

### 2. Ingest court decisions

Fetch decisions from Yargıtay, Danıştay, and/or Anayasa Mahkemesi:

```bash
# All three courts (no date filter — very large, use a date range first)
python -m pipeline.run --courts

# Specific courts only
python -m pipeline.run --courts YARGITAY DANISTAY

# With a date window (recommended for initial runs)
python -m pipeline.run --courts YARGITAY DANISTAY ANAYASA_MAHKEMESI \
    --court-start 01.01.2024 --court-end 31.12.2024
```

Court pipeline options:

| Flag            | Default   | Description                                              |
| --------------- | --------- | -------------------------------------------------------- |
| `--courts`      | all three | `YARGITAY`, `DANISTAY`, `ANAYASA_MAHKEMESI`              |
| `--court-start` | —         | Start date `DD.MM.YYYY` (no lower bound if omitted)      |
| `--court-end`   | —         | End date `DD.MM.YYYY` (no upper bound if omitted)        |

Court decisions are saved to `./parsed/courts/` and picked up automatically by `embed_and_store.py`.

### 3. Build the vector index

Embed all parsed documents (legislation + court decisions) and store in ChromaDB:

```bash
python embed_and_store.py
```

Reads from `./parsed/` (all subfolders including `courts/`) and writes to `./constitution_db/`. Re-run whenever parsed data changes.

### 4. Start the API

```bash
uvicorn main:app --reload
```

API will be available at `http://127.0.0.1:8000`. Interactive docs at `/docs`.

### 5. Start the UI (optional)

```bash
cd frontend
npm run dev
```

Requires the FastAPI server to be running first. The dev server starts at `http://localhost:3001` by default.

To build for production:

```bash
cd frontend
npm run build
```

---

## REST API

The API is open and designed to be called by any external program — web apps, mobile apps, scripts, or other servers.

### Endpoints

#### `POST /ask` — Ask a legal question

Returns an LLM-generated answer grounded in retrieved articles.

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What does the constitution say about freedom of expression?", "top_k": 3}'
```

Response:

```json
{
  "question": "...",
  "answer": "...",
  "cited_articles": [
    "Article 26 — Türkiye Cumhuriyeti Anayasası (CONSTITUTION)"
  ],
  "retrieved_context": ["..."]
}
```

#### `POST /search` — Semantic search (no LLM)

Returns raw matching articles without generating an answer.

```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "freedom of speech", "top_k": 5, "doc_type": "CONSTITUTION"}'
```

`doc_type` filter options:

| Value                | Source                        |
| -------------------- | ----------------------------- |
| `CONSTITUTION`       | Turkish Constitution          |
| `LAW`                | KANUN                         |
| `REGULATION`         | YONETMELIK / CB_YONETMELIK    |
| `PRESIDENTIAL_DECREE`| CB_KARARNAME                  |
| `YARGITAY`           | Yargıtay decisions            |
| `DANISTAY`           | Danıştay decisions            |
| `ANAYASA_MAHKEMESI`  | Anayasa Mahkemesi decisions   |

#### `GET /article/{number}` — Fetch a specific constitution article

```bash
curl http://localhost:8000/article/26
```

Use `0` for the preamble.

#### `GET /health` — Server status

Returns model name, collection name, and document count.

#### `GET /docs` — Interactive API documentation

Browser-based UI to explore and test all endpoints.

### Calling from Python

```python
import requests

response = requests.post(
    "http://your-server:8000/ask",
    json={"question": "İfade özgürlüğü nedir?"}
)
print(response.json()["answer"])
```

---

## RAG Settings (config.py)

| Setting           | Value                                       | Description                      |
| ----------------- | ------------------------------------------- | -------------------------------- |
| `EMBEDDING_MODEL` | `paraphrase-multilingual-MiniLM-L12-v2`     | Multilingual sentence embeddings |
| `TOP_K_RESULTS`   | `3`                                         | Articles retrieved per query     |
| `MAX_TOKENS`      | `512`                                       | Max LLM output tokens            |
| `TEMPERATURE`     | `0.1`                                       | LLM temperature (low = factual)  |
| `GPT4ALL_MODEL`   | `Meta-Llama-3.1-8B-Instruct-128k-Q4_0.gguf` | ~4.3 GB, downloaded on first run |
