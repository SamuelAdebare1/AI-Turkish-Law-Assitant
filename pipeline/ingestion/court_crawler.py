"""
Court decision ingestion pipeline.

Fetches decisions from Yargıtay, Danıştay, and Anayasa Mahkemesi,
converts them to ParsedDocument format, and saves to ./parsed/courts/.
The existing embed_and_store.py picks them up from there automatically.

Usage (via pipeline/run.py --courts):
    python -m pipeline.run --courts YARGITAY DANISTAY ANAYASA_MAHKEMESI \
        --court-start 01.01.2024 --court-end 31.12.2024
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid5, NAMESPACE_URL

from pipeline.ingestion.anayasa_client import AnayasaClient, AnayasaHit
from pipeline.ingestion.danistay_client import DanistayClient, DanistayHit
from pipeline.ingestion.yargitay_client import YargitayClient, YargitayHit
from pipeline.models.document import (
    DocumentType,
    MevzuatTur,
    ParsedArticle,
    ParsedDocument,
)

logger = logging.getLogger(__name__)

COURT_TYPES = {"YARGITAY", "DANISTAY", "ANAYASA_MAHKEMESI"}


@dataclass
class CourtCrawlResult:
    court: str
    total_fetched: int = 0
    total_stored: int = 0
    total_skipped: int = 0
    total_errors: int = 0


@dataclass
class CourtProgress:
    court: str
    last_completed_id: Optional[str] = None
    total_stored: int = 0
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class CourtCrawler:
    """
    Iterates decisions from court portals and saves ParsedDocuments to disk.
    Uses the same directory (./parsed/courts/) that embed_and_store.py reads.
    """

    def __init__(
        self,
        parsed_dir: str = "./parsed/courts",
        progress_dir: str = "./pipeline_state",
        requests_per_second: float = 0.5,
    ):
        self._parsed_dir = Path(parsed_dir)
        self._progress_dir = Path(progress_dir)
        self._rps = requests_per_second

        self._parsed_dir.mkdir(parents=True, exist_ok=True)
        self._progress_dir.mkdir(parents=True, exist_ok=True)

    async def run(
        self,
        courts: list[str],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[CourtCrawlResult]:
        results = []
        for court in courts:
            court = court.upper()
            if court not in COURT_TYPES:
                logger.error("Unknown court type: %s. Valid: %s", court, COURT_TYPES)
                continue

            logger.info("=" * 60)
            logger.info("Starting court crawl: %s", court)
            result = await self._crawl_court(court, start_date, end_date)
            results.append(result)
            logger.info(
                "Finished %s — fetched=%d stored=%d skipped=%d errors=%d",
                court,
                result.total_fetched,
                result.total_stored,
                result.total_skipped,
                result.total_errors,
            )

        return results

    async def _crawl_court(
        self,
        court: str,
        start_date: Optional[str],
        end_date: Optional[str],
    ) -> CourtCrawlResult:
        if court == "YARGITAY":
            return await self._crawl_yargitay(start_date, end_date)
        if court == "DANISTAY":
            return await self._crawl_danistay(start_date, end_date)
        if court == "ANAYASA_MAHKEMESI":
            return await self._crawl_anayasa(start_date, end_date)
        raise ValueError(f"Unknown court: {court}")

    # ------------------------------------------------------------------
    # Yargıtay
    # ------------------------------------------------------------------

    async def _crawl_yargitay(
        self, start_date: Optional[str], end_date: Optional[str]
    ) -> CourtCrawlResult:
        result = CourtCrawlResult(court="YARGITAY")
        progress = self._load_progress("YARGITAY")
        skip_until = progress.last_completed_id

        async with YargitayClient(requests_per_second=self._rps) as client:
            async for hit in client.iter_all(start_date=start_date, end_date=end_date):
                result.total_fetched += 1

                if skip_until:
                    if hit.id == skip_until:
                        skip_until = None
                    else:
                        result.total_skipped += 1
                        continue

                canonical_id = str(uuid5(NAMESPACE_URL, f"yargitay:{hit.id}"))
                if self._already_stored(canonical_id):
                    result.total_skipped += 1
                    continue

                try:
                    doc_result = await client.get_document(hit.id)
                    if doc_result.error or not doc_result.text:
                        logger.warning("Empty/error doc %s: %s", hit.id, doc_result.error)
                        result.total_errors += 1
                        continue

                    parsed = self._make_yargitay_doc(hit, doc_result.text)
                    self._save(parsed)
                    result.total_stored += 1
                    logger.info("Stored: %s", hit.label)
                except Exception as exc:
                    logger.error("Error processing Yargıtay %s: %s", hit.id, exc)
                    result.total_errors += 1

                progress.last_completed_id = hit.id
                self._save_progress(progress)

        return result

    def _make_yargitay_doc(self, hit: YargitayHit, text: str) -> ParsedDocument:
        canonical_id = str(uuid5(NAMESPACE_URL, f"yargitay:{hit.id}"))
        return ParsedDocument(
            canonical_id=canonical_id,
            mevzuat_id=hit.id,
            mevzuat_no=hit.esas_no,
            mevzuat_adi=hit.label,
            document_type=DocumentType.YARGITAY,
            mevzuat_tur=MevzuatTur.YARGITAY,
            resmi_gazete_tarihi=hit.karar_tarihi or None,
            articles=[
                ParsedArticle(
                    article_number=f"E.{hit.esas_no}-K.{hit.karar_no}",
                    article_title=f"{hit.birim} — {hit.karar_tarihi}",
                    article_text=text,
                    text_hash=hashlib.sha256(text.encode()).hexdigest(),
                )
            ],
            raw_object_key=f"https://karararama.yargitay.gov.tr/getDokuman?id={hit.id}",
            content_hash=hashlib.sha256(text.encode()).hexdigest(),
            parsed_at=datetime.now(timezone.utc),
            parser_version="court-1.0.0",
            parse_confidence=1.0,
        )

    # ------------------------------------------------------------------
    # Danıştay
    # ------------------------------------------------------------------

    async def _crawl_danistay(
        self, start_date: Optional[str], end_date: Optional[str]
    ) -> CourtCrawlResult:
        result = CourtCrawlResult(court="DANISTAY")
        progress = self._load_progress("DANISTAY")
        skip_until = progress.last_completed_id

        async with DanistayClient(requests_per_second=self._rps) as client:
            async for hit in client.iter_all(start_date=start_date, end_date=end_date):
                result.total_fetched += 1

                if skip_until:
                    if hit.id == skip_until:
                        skip_until = None
                    else:
                        result.total_skipped += 1
                        continue

                canonical_id = str(uuid5(NAMESPACE_URL, f"danistay:{hit.id}"))
                if self._already_stored(canonical_id):
                    result.total_skipped += 1
                    continue

                try:
                    doc_result = await client.get_document(hit.id)
                    if doc_result.error or not doc_result.text:
                        logger.warning("Empty/error doc %s: %s", hit.id, doc_result.error)
                        result.total_errors += 1
                        continue

                    parsed = self._make_danistay_doc(hit, doc_result.text)
                    self._save(parsed)
                    result.total_stored += 1
                    logger.info("Stored: %s", hit.label)
                except Exception as exc:
                    logger.error("Error processing Danıştay %s: %s", hit.id, exc)
                    result.total_errors += 1

                progress.last_completed_id = hit.id
                self._save_progress(progress)

        return result

    def _make_danistay_doc(self, hit: DanistayHit, text: str) -> ParsedDocument:
        canonical_id = str(uuid5(NAMESPACE_URL, f"danistay:{hit.id}"))
        return ParsedDocument(
            canonical_id=canonical_id,
            mevzuat_id=hit.id,
            mevzuat_no=hit.esas_no,
            mevzuat_adi=hit.label,
            document_type=DocumentType.DANISTAY,
            mevzuat_tur=MevzuatTur.DANISTAY,
            resmi_gazete_tarihi=hit.karar_tarihi or None,
            articles=[
                ParsedArticle(
                    article_number=f"E.{hit.esas_no}-K.{hit.karar_no}",
                    article_title=f"{hit.daire} — {hit.karar_tarihi}",
                    article_text=text,
                    text_hash=hashlib.sha256(text.encode()).hexdigest(),
                )
            ],
            raw_object_key=f"https://karararama.danistay.gov.tr/getDokuman?id={hit.id}&arananKelime=",
            content_hash=hashlib.sha256(text.encode()).hexdigest(),
            parsed_at=datetime.now(timezone.utc),
            parser_version="court-1.0.0",
            parse_confidence=1.0,
        )

    # ------------------------------------------------------------------
    # Anayasa Mahkemesi
    # ------------------------------------------------------------------

    async def _crawl_anayasa(
        self, start_date: Optional[str], end_date: Optional[str]
    ) -> CourtCrawlResult:
        result = CourtCrawlResult(court="ANAYASA_MAHKEMESI")
        progress = self._load_progress("ANAYASA_MAHKEMESI")
        skip_until = progress.last_completed_id

        async with AnayasaClient(requests_per_second=self._rps) as client:
            async for hit in client.iter_all(start_date=start_date, end_date=end_date):
                result.total_fetched += 1

                if skip_until:
                    if hit.url == skip_until:
                        skip_until = None
                    else:
                        result.total_skipped += 1
                        continue

                canonical_id = str(uuid5(NAMESPACE_URL, f"anayasa:{hit.url}"))
                if self._already_stored(canonical_id):
                    result.total_skipped += 1
                    continue

                try:
                    doc_result = await client.get_document(hit)
                    if doc_result.error or not doc_result.text:
                        logger.warning("Empty/error doc %s: %s", hit.url, doc_result.error)
                        result.total_errors += 1
                        continue

                    parsed = self._make_anayasa_doc(hit, doc_result.text)
                    self._save(parsed)
                    result.total_stored += 1
                    logger.info("Stored: %s", hit.reference)
                except Exception as exc:
                    logger.error("Error processing Anayasa %s: %s", hit.url, exc)
                    result.total_errors += 1

                progress.last_completed_id = hit.url
                self._save_progress(progress)

        return result

    def _make_anayasa_doc(self, hit: AnayasaHit, text: str) -> ParsedDocument:
        canonical_id = str(uuid5(NAMESPACE_URL, f"anayasa:{hit.url}"))
        return ParsedDocument(
            canonical_id=canonical_id,
            mevzuat_id=hit.url,
            mevzuat_no=hit.reference,
            mevzuat_adi=f"Anayasa Mahkemesi — {hit.reference}",
            document_type=DocumentType.ANAYASA_MAHKEMESI,
            mevzuat_tur=MevzuatTur.ANAYASA_MAHKEMESI,
            resmi_gazete_tarihi=hit.karar_tarihi or None,
            articles=[
                ParsedArticle(
                    article_number=hit.reference,
                    article_title=f"Anayasa Mahkemesi — {hit.karar_tarihi}",
                    article_text=text,
                    text_hash=hashlib.sha256(text.encode()).hexdigest(),
                )
            ],
            raw_object_key=hit.url,
            content_hash=hashlib.sha256(text.encode()).hexdigest(),
            parsed_at=datetime.now(timezone.utc),
            parser_version="court-1.0.0",
            parse_confidence=1.0,
        )

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    def _already_stored(self, canonical_id: str) -> bool:
        """Dedup by checking if the output JSON file already exists."""
        return (self._parsed_dir / f"{canonical_id}.json").exists()

    def _save(self, doc: ParsedDocument) -> None:
        path = self._parsed_dir / f"{doc.canonical_id}.json"
        path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")

    def _progress_path(self, court: str) -> Path:
        return self._progress_dir / f"progress_court_{court}.json"

    def _load_progress(self, court: str) -> CourtProgress:
        path = self._progress_path(court)
        if path.exists():
            return CourtProgress(**json.loads(path.read_text()))
        return CourtProgress(court=court)

    def _save_progress(self, progress: CourtProgress) -> None:
        progress.updated_at = datetime.now(timezone.utc).isoformat()
        self._progress_path(progress.court).write_text(
            json.dumps(asdict(progress), indent=2, ensure_ascii=False)
        )
