import json
import math
import os

from sentence_transformers import SentenceTransformer
import chromadb

from config import (
    CHROMA_DB_PATH,
    COLLECTION_NAME,
    EMBEDDING_MODEL,
    PARSED_DIR,
)

SUBFOLDERS = ["constitution", "laws", "regulations", "presidential_decrees", "courts"]


def _load_constitution(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    chunks = []
    source = data.get("source", os.path.basename(path))

    for article in data.get("articles", []):
        content = (article.get("content", "") or "").replace("\x00", "").strip()
        if not content or len(content) < 20:
            continue

        article_type = article.get("type", "main")
        number = str(article.get("number", "0"))

        chunks.append({
            "id": f"constitution_{article_type}_{number}",
            "content": content,
            "doc_type": "CONSTITUTION",
            "title": "Türkiye Cumhuriyeti Anayasası",
            "article_number": number,
            "article_type": article_type,
            "source": source,
        })

    return chunks


def _load_legal_doc(path: str, doc_category: str, seen_ids: set) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    canonical_id = data.get("canonical_id", os.path.splitext(os.path.basename(path))[0])
    doc_type = data.get("document_type", doc_category.upper())
    title = data.get("mevzuat_adi", "")
    source = data.get("raw_object_key", os.path.basename(path))

    chunks = []

    prefix = f"{doc_category}_{canonical_id}"

    preamble = (data.get("preamble", "") or "").replace("\x00", "").strip()
    if preamble and len(preamble) >= 20:
        chunk_id = f"{prefix}_preamble"
        if chunk_id not in seen_ids:
            seen_ids.add(chunk_id)
            chunks.append({
                "id": chunk_id,
                "content": preamble,
                "doc_type": doc_type,
                "title": title,
                "article_number": "0",
                "article_type": "preamble",
                "source": source,
            })

    for article in data.get("articles", []):
        content = (article.get("article_text", "") or "").replace("\x00", "").strip()
        if not content or len(content) < 20:
            continue

        number = str(article.get("article_number", "0"))
        chunk_id = f"{prefix}_{number}"
        if chunk_id not in seen_ids:
            seen_ids.add(chunk_id)
            chunks.append({
                "id": chunk_id,
                "content": content,
                "doc_type": doc_type,
                "title": title,
                "article_number": number,
                "article_type": "main",
                "source": source,
            })

    return chunks


def load_all_chunks(parsed_dir: str) -> list[dict]:
    all_chunks: list[dict] = []
    seen_ids: set = set()

    for subfolder in SUBFOLDERS:
        folder_path = os.path.join(parsed_dir, subfolder)
        if not os.path.isdir(folder_path):
            print(f"  Skipping missing folder: {folder_path}")
            continue

        files = [f for f in os.listdir(folder_path) if f.endswith(".json")]
        before = len(all_chunks)

        for filename in files:
            filepath = os.path.join(folder_path, filename)
            try:
                if subfolder == "constitution":
                    chunks = _load_constitution(filepath)
                else:
                    # Skip any file that is actually the constitution — it is
                    # already loaded from parsed/constitution/ with canonical IDs.
                    with open(filepath, "r", encoding="utf-8") as _f:
                        _peek = json.load(_f)
                    if _peek.get("document_type", "").upper() == "CONSTITUTION":
                        print(f"  Skipping duplicate constitution file: {filename}")
                        continue
                    chunks = _load_legal_doc(filepath, subfolder, seen_ids)
                all_chunks.extend(chunks)
            except Exception as e:
                print(f"  WARNING: Failed to load {filepath}: {e}")

        loaded = len(all_chunks) - before
        print(f"  [{subfolder}] {loaded} chunks from {len(files)} files.")

    return all_chunks


def embed_and_store(chunks: list[dict], full_reset: bool = False) -> None:
    print(f"Loading embedding model: {EMBEDDING_MODEL} ...")
    embedder = SentenceTransformer(EMBEDDING_MODEL)

    print(f"Connecting to ChromaDB at: {CHROMA_DB_PATH}")
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

    if full_reset:
        try:
            client.delete_collection(name=COLLECTION_NAME)
            print(f"Full reset: deleted existing collection '{COLLECTION_NAME}'.")
        except Exception:
            pass
        collection = client.create_collection(name=COLLECTION_NAME)
        print(f"Created collection '{COLLECTION_NAME}'.")
    else:
        collection = client.get_or_create_collection(name=COLLECTION_NAME)
        existing_count = collection.count()
        print(f"Using existing collection '{COLLECTION_NAME}' ({existing_count} docs). Upserting...")

    batch_size = 50
    total_batches = math.ceil(len(chunks) / batch_size)

    for batch_idx in range(total_batches):
        start = batch_idx * batch_size
        end = min(start + batch_size, len(chunks))
        batch = chunks[start:end]

        texts = [c["content"] for c in batch]
        embeddings = embedder.encode(texts, show_progress_bar=False)

        # upsert adds new documents and updates existing ones without data loss
        collection.upsert(
            ids=[c["id"] for c in batch],
            embeddings=[e.tolist() for e in embeddings],
            documents=texts,
            metadatas=[
                {
                    "doc_type": c["doc_type"],
                    "title": c["title"],
                    "article_number": c["article_number"],
                    "article_type": c["article_type"],
                    "source": c["source"],
                }
                for c in batch
            ],
        )

        print(f"  Upserted batch {batch_idx + 1}/{total_batches}...")

    print(f"\nDone. {collection.count()} chunks stored in ChromaDB.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--full-reset",
        action="store_true",
        help="Delete and recreate the collection before indexing (destructive).",
    )
    args = parser.parse_args()

    print("Loading chunks from parsed/ ...")
    chunks = load_all_chunks(PARSED_DIR)
    print(f"Total chunks to embed: {len(chunks)}")
    print("Embedding and storing in ChromaDB...")
    embed_and_store(chunks, full_reset=args.full_reset)
    print("Done. You can now run: uvicorn main:app --reload")
