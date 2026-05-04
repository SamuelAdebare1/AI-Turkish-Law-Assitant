"""
Refetch individual article content for laws where the Bedesten API returned
only a structural skeleton (low parse confidence).

For large kanunlar like Türk Borçlar Kanunu (6098) and Türk Medeni Kanunu (4721)
the full-document HTML endpoint only returns section headings. Each article must
be fetched individually using the madde_id from the article tree.

Usage:
    python refetch_articles.py              # processes 6098 and 4721
    python refetch_articles.py 6098         # specific law number(s)
    python refetch_articles.py 6098 4721 --rps 1.0

After this script completes, run:
    python embed_and_store.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from pipeline.chunking.chunker import LegalChunker
from pipeline.ingestion.bedesten_client import BedestenClient, MaddeTreeNode
from pipeline.models.document import ParsedArticle, ParsedDocument
from pipeline.parsing.madde_parser import MaddePageParser
from pipeline.parsing.normalizer import normalize, normalize_article_number

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

PARSED_DIR = Path("./parsed/laws")
CHUNKS_DIR = Path("./chunks")


def _find_parsed_file(mevzuat_no: str) -> tuple[Path, dict] | tuple[None, None]:
    for path in PARSED_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("mevzuat_no") == mevzuat_no:
                return path, data
        except Exception:
            continue
    return None, None


def _flatten_tree(nodes: list[MaddeTreeNode]) -> list[MaddeTreeNode]:
    """Depth-first flatten to leaf article nodes (those with madde_id and no children)."""
    result = []
    for node in nodes:
        if node.children:
            result.extend(_flatten_tree(node.children))
        elif node.madde_id and node.madde_no:
            result.append(node)
    return result


async def refetch_law(mevzuat_no: str, client: BedestenClient) -> bool:
    path, data = _find_parsed_file(mevzuat_no)
    if not path:
        logger.error("No parsed file found for mevzuat_no=%s in %s", mevzuat_no, PARSED_DIR)
        return False

    mevzuat_id = data["mevzuat_id"]
    title = data.get("mevzuat_adi", mevzuat_no)
    existing_count = len(data.get("articles", []))
    logger.info("Law %s — %s (mevzuat_id=%s, currently %d articles)", mevzuat_no, title, mevzuat_id, existing_count)

    logger.info("Fetching article tree...")
    tree, err = await client.get_article_tree(mevzuat_id)
    if err:
        logger.error("Failed to fetch article tree: %s", err)
        return False

    leaf_nodes = _flatten_tree(tree)
    logger.info("Tree has %d leaf articles to fetch", len(leaf_nodes))

    if not leaf_nodes:
        logger.warning("No leaf nodes found in tree — nothing to do")
        return False

    parser = MaddePageParser()
    articles: list[ParsedArticle] = []
    errors = 0

    for i, node in enumerate(leaf_nodes, start=1):
        content = await client.get_madde_content(node.madde_id)

        if content.error or not content.html:
            logger.warning("  [%d/%d] madde_id=%s no=%s — FAILED: %s",
                           i, len(leaf_nodes), node.madde_id, node.madde_no, content.error)
            errors += 1
            continue

        article_num = normalize_article_number(node.madde_no)
        text = parser.parse(content.html, expected_madde_no=article_num)

        if not text:
            logger.warning("  [%d/%d] madde_id=%s no=%s — empty after parsing",
                           i, len(leaf_nodes), node.madde_id, node.madde_no)
            errors += 1
            continue

        articles.append(ParsedArticle(
            article_number=article_num,
            article_title=normalize(node.madde_baslik) if node.madde_baslik else None,
            article_text=text,
            madde_id=node.madde_id,
            text_hash=ParsedArticle.compute_hash(text),
        ))

        if i % 50 == 0 or i == len(leaf_nodes):
            logger.info("  Progress: %d/%d  (errors so far: %d)", i, len(leaf_nodes), errors)

    if not articles:
        logger.error("No articles fetched — endpoint may be wrong or law unavailable")
        return False

    logger.info("Fetched %d/%d articles (%d errors)", len(articles), len(leaf_nodes), errors)

    # Rebuild ParsedDocument from existing data + new articles
    doc = ParsedDocument.model_validate(data)
    doc = doc.model_copy(update={
        "articles": articles,
        "parse_confidence": round(1.0 - (errors / max(len(leaf_nodes), 1)) * 0.5, 3),
        "parse_warnings": [f"Rebuilt via per-article fetch; {errors}/{len(leaf_nodes)} errors"],
        "parsed_at": datetime.now(timezone.utc),
        "parser_version": "1.1.0-refetch",
    })

    # Save updated parsed file
    path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
    logger.info("Saved parsed file: %s", path)

    # Re-chunk and save
    chunker = LegalChunker()
    chunks = chunker.chunk(doc)
    chunks_path = CHUNKS_DIR / f"{doc.canonical_id}.chunks.json"
    chunks_data = [c.model_dump(mode="json") for c in chunks]
    chunks_path.write_text(
        json.dumps(chunks_data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info("Saved %d chunks: %s", len(chunks), chunks_path)
    return True


async def main(mevzuat_nos: list[str], rps: float) -> None:
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)

    async with BedestenClient(requests_per_second=rps) as client:
        for no in mevzuat_nos:
            logger.info("=" * 60)
            ok = await refetch_law(no, client)
            if ok:
                logger.info("Law %s — DONE", no)
            else:
                logger.error("Law %s — FAILED", no)

    logger.info("=" * 60)
    logger.info("Finished. Next step: python embed_and_store.py")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    nos = args if args else ["6098", "4721"]

    rps = 1.0
    for i, a in enumerate(sys.argv[1:]):
        if a == "--rps" and i + 2 < len(sys.argv):
            rps = float(sys.argv[i + 2])

    logger.info("Refetching laws: %s at %.1f req/s", nos, rps)
    asyncio.run(main(nos, rps))
