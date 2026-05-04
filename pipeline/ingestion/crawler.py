"""
Crawler orchestration layer.

Responsibilities:
- Walk all pages for each legislation type via BedestenClient
- Dedup via content hash before storing
- Fetch article tree for structure-aware parsing
- Emit RawDocument + ParsedDocument + Chunks to disk
- Track progress so runs are resumable

This is the entry point for the pipeline runtime.
"""

from __future__ import annotations

import json
import logging
import asyncio
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pipeline.chunking.chunker import LegalChunker
from pipeline.ingestion.bedesten_client import BedestenClient, SearchHit
from pipeline.models.document import MevzuatTur, RawDocument
from pipeline.parsing.html_parser import HtmlParser
from pipeline.storage.raw_store import RawStore

# Specific laws to always include when running a targeted ingestion.
# MevzuatNo → human-readable name (for logging only)
PRIORITY_LAWS: dict[str, str] = {
    "6098": "Türk Borçlar Kanunu",
    "4721": "Türk Medeni Kanunu",
    "4857": "İş Kanunu",
}

logger = logging.getLogger(__name__)

# Level 1 types — all valid Bedesten API legislation types
# Court decisions (Anayasa Mahkemesi, Yargıtay, Danıştay) are not served by
# this API; they require separate scrapers against their own portals.
LEVEL_1_TYPES: list[MevzuatTur] = [
    MevzuatTur.KANUN,
    MevzuatTur.CB_KARARNAME,
    MevzuatTur.YONETMELIK,
    MevzuatTur.CB_YONETMELIK,
    MevzuatTur.KKY,
    MevzuatTur.UY,
]


@dataclass
class CrawlProgress:
    """Persisted progress state — allows resuming interrupted crawls."""
    mevzuat_tur: str
    last_completed_mevzuat_id: Optional[str] = None
    total_fetched: int = 0
    total_stored: int = 0
    total_skipped: int = 0
    total_errors: int = 0
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class CrawlResult:
    mevzuat_tur: str
    total_fetched: int = 0
    total_stored: int = 0
    total_skipped: int = 0
    total_errors: int = 0
    error_ids: list[str] = field(default_factory=list)


class Crawler:
    """
    Orchestrates the full ingestion pipeline for one or more legislation types.

    Usage:
        crawler = Crawler(raw_store=RawStore("./raw_store"))
        await crawler.run(types=[MevzuatTur.KANUN])
    """

    def __init__(
        self,
        raw_store: Optional[RawStore] = None,
        progress_dir: str = "./pipeline_state",
        chunks_dir: str = "./chunks",
        parsed_dir: str = "./parsed",
        requests_per_second: float = 0.2,
    ):
        self._raw_store = raw_store or RawStore()
        self._parser = HtmlParser()
        self._chunker = LegalChunker()
        self._progress_dir = Path(progress_dir)
        self._chunks_dir = Path(chunks_dir)
        self._parsed_dir = Path(parsed_dir)
        self._rps = requests_per_second

        for d in [self._progress_dir, self._chunks_dir, self._parsed_dir]:
            d.mkdir(parents=True, exist_ok=True)

    async def run(
        self,
        types: Optional[list[MevzuatTur]] = None,
        mevzuat_nos: Optional[list[str]] = None,
    ) -> list[CrawlResult]:
        """Run the full pipeline for the given legislation types (default: Level 1).

        If mevzuat_nos is provided, only fetch those specific law numbers (KANUN type).
        """
        results = []
        async with BedestenClient(requests_per_second=self._rps) as client:
            if mevzuat_nos:
                for no in mevzuat_nos:
                    logger.info("=" * 60)
                    label = PRIORITY_LAWS.get(no, no)
                    logger.info("Fetching specific law: %s (%s)", no, label)
                    result = await self._crawl_type(client, MevzuatTur.KANUN, mevzuat_no=no)
                    result.mevzuat_tur = f"KANUN:{no}"
                    results.append(result)
                    logger.info(
                        "Finished %s — fetched=%d stored=%d skipped=%d errors=%d",
                        no,
                        result.total_fetched,
                        result.total_stored,
                        result.total_skipped,
                        result.total_errors,
                    )
            else:
                for tur in (types or LEVEL_1_TYPES):
                    logger.info("=" * 60)
                    logger.info("Starting crawl: %s", tur.value)
                    result = await self._crawl_type(client, tur)
                    results.append(result)
                    logger.info(
                        "Finished %s — fetched=%d stored=%d skipped=%d errors=%d",
                        tur.value,
                        result.total_fetched,
                        result.total_stored,
                        result.total_skipped,
                        result.total_errors,
                    )

        return results

    async def _crawl_type(
        self,
        client: BedestenClient,
        tur: MevzuatTur,
        mevzuat_no: Optional[str] = None,
    ) -> CrawlResult:
        progress = self._load_progress(mevzuat_no or tur.value)
        result = CrawlResult(mevzuat_tur=tur.value)
        skip_until = progress.last_completed_mevzuat_id

        async for hit in client.iter_all(tur.value, mevzuat_no=mevzuat_no):
            result.total_fetched += 1

            # Resume: skip documents already processed in a previous run
            if skip_until:
                if hit.mevzuat_id == skip_until:
                    skip_until = None
                else:
                    result.total_skipped += 1
                    continue

            try:
                stored = await self._process_hit(client, hit, tur)
                if stored:
                    result.total_stored += 1
                else:
                    result.total_skipped += 1
            except Exception as exc:
                logger.error("Error processing %s (%s): %s", hit.mevzuat_id, hit.mevzuat_adi, exc)
                result.total_errors += 1
                result.error_ids.append(hit.mevzuat_id)

            # Persist progress after each document
            progress.last_completed_mevzuat_id = hit.mevzuat_id
            progress.total_fetched = result.total_fetched
            progress.total_stored = result.total_stored
            progress.total_skipped = result.total_skipped
            progress.total_errors = result.total_errors
            progress.updated_at = datetime.now(timezone.utc).isoformat()
            self._save_progress(progress)

        return result

    async def _process_hit(
        self,
        client: BedestenClient,
        hit: SearchHit,
        tur: MevzuatTur,
    ) -> bool:
        """
        Full pipeline for one document:
        1. Fetch content
        2. Dedup
        3. Store raw
        4. Fetch article tree
        5. Parse
        6. Chunk
        7. Save parsed + chunks to disk
        Returns True if stored (new), False if skipped (duplicate).
        """
        # 1. Fetch HTML content
        content = await client.get_document_content(hit.mevzuat_id)
        if content.error:
            raise RuntimeError(f"Content fetch failed: {content.error}")
        if not content.html:
            raise RuntimeError("Empty HTML content returned")

        # 2. Dedup — skip if we have this exact content already
        content_hash = RawDocument.compute_hash(content.html)
        scraped_at = datetime.now(timezone.utc)

        if self._raw_store.exists(content_hash, tur.value, scraped_at):
            logger.debug("Duplicate content, skipping: %s", hit.mevzuat_id)
            return False

        # 3. Build RawDocument and store
        raw = RawDocument(
            mevzuat_id=hit.mevzuat_id,
            mevzuat_no=hit.mevzuat_no,
            mevzuat_adi=hit.mevzuat_adi,
            mevzuat_tur=tur,
            mevzuat_tertip=hit.mevzuat_tertip,
            gerekce_id=hit.gerekce_id,
            resmi_gazete_tarihi=hit.resmi_gazete_tarihi,
            resmi_gazete_sayisi=hit.resmi_gazete_sayisi,
            raw_html=content.html,
            content_hash=content_hash,
            scraped_at=scraped_at,
        )
        object_key = self._raw_store.save(raw)

        # 4. Fetch article tree (best-effort — parse without it if unavailable)
        tree, tree_err = await client.get_article_tree(hit.mevzuat_id)
        if tree_err:
            logger.warning("Article tree unavailable for %s: %s", hit.mevzuat_id, tree_err)

        # 5. Parse
        parsed = self._parser.parse(raw, object_key, tree or None)

        if parsed.parse_confidence < 0.5:
            logger.warning(
                "Low parse confidence %.2f for %s (%s): %s",
                parsed.parse_confidence,
                hit.mevzuat_id,
                hit.mevzuat_adi,
                "; ".join(parsed.parse_warnings),
            )

        # 6. Chunk
        chunks = self._chunker.chunk(parsed)

        # 7. Persist parsed doc + chunks (JSON, ready for the indexing stage)
        self._save_parsed(parsed)
        self._save_chunks(chunks, raw.canonical_id)

        logger.info(
            "Stored: [%s] %s — %d articles, %d chunks (confidence=%.2f)",
            tur.value,
            hit.mevzuat_adi[:50],
            len(parsed.articles),
            len(chunks),
            parsed.parse_confidence,
        )
        return True

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    def _save_parsed(self, parsed) -> None:
        path = self._parsed_dir / f"{parsed.canonical_id}.json"
        path.write_text(
            parsed.model_dump_json(indent=2),
            encoding="utf-8",
        )

    def _save_chunks(self, chunks: list, canonical_id: str) -> None:
        path = self._chunks_dir / f"{canonical_id}.chunks.json"
        data = [c.model_dump(mode="json") for c in chunks]
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _progress_path(self, tur_value: str) -> Path:
        return self._progress_dir / f"progress_{tur_value}.json"

    def _load_progress(self, tur_value: str) -> CrawlProgress:
        path = self._progress_path(tur_value)
        if path.exists():
            data = json.loads(path.read_text())
            return CrawlProgress(**data)
        return CrawlProgress(mevzuat_tur=tur_value)

    def _save_progress(self, progress: CrawlProgress) -> None:
        path = self._progress_path(progress.mevzuat_tur)
        path.write_text(json.dumps(asdict(progress), indent=2, ensure_ascii=False))
