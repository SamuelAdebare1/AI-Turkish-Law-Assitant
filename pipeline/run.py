"""
Pipeline CLI entry point.

Usage:
    # Run Level 1 full ingestion (all types)
    python -m pipeline.run

    # Run specific types only
    python -m pipeline.run --types KANUN CB_KARARNAME

    # Dry-run: fetch first page of each type and report counts
    python -m pipeline.run --dry-run

    # Check how many documents exist per type (no download)
    python -m pipeline.run --count-only
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Logging setup — structured, readable in both terminal and log files
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("pipeline.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("pipeline.run")

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AvukatBey legal data ingestion pipeline"
    )
    parser.add_argument(
        "--types",
        nargs="+",
        help="Legislation types to ingest (e.g. KANUN CB_KARARNAME). Default: all Level 1.",
        default=None,
    )
    parser.add_argument(
        "--mevzuat-no",
        nargs="+",
        dest="mevzuat_nos",
        metavar="NO",
        help="Fetch specific KANUN laws by mevzuat number (e.g. 4857 4721 6098).",
        default=None,
    )
    parser.add_argument(
        "--raw-dir",
        default="./raw_store",
        help="Directory for raw HTML storage (default: ./raw_store)",
    )
    parser.add_argument(
        "--parsed-dir",
        default="./parsed",
        help="Directory for parsed JSON output (default: ./parsed)",
    )
    parser.add_argument(
        "--chunks-dir",
        default="./chunks",
        help="Directory for chunk JSON output (default: ./chunks)",
    )
    parser.add_argument(
        "--state-dir",
        default="./pipeline_state",
        help="Directory for crawl progress state (default: ./pipeline_state)",
    )
    parser.add_argument(
        "--rps",
        type=float,
        default=0.2,
        help="Requests per second to bedesten API (default: 0.2 = 1 req/5s)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch first page of each type and report, do not store anything",
    )
    parser.add_argument(
        "--count-only",
        action="store_true",
        help="Print document counts per type from the API and exit",
    )
    parser.add_argument(
        "--courts",
        nargs="+",
        metavar="COURT",
        help=(
            "Crawl court decisions instead of legislation. "
            "Valid values: YARGITAY DANISTAY ANAYASA_MAHKEMESI (default: all three)."
        ),
        default=None,
    )
    parser.add_argument(
        "--court-start",
        dest="court_start",
        metavar="DD.MM.YYYY",
        help="Start date for court decision crawl.",
        default=None,
    )
    parser.add_argument(
        "--court-end",
        dest="court_end",
        metavar="DD.MM.YYYY",
        help="End date for court decision crawl.",
        default=None,
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Async entrypoints
# ---------------------------------------------------------------------------

async def count_only() -> None:
    """Report document counts for all types without downloading anything."""
    from pipeline.ingestion.bedesten_client import BedestenClient
    from pipeline.ingestion.crawler import LEVEL_1_TYPES

    async with BedestenClient() as client:
        print(f"\n{'Type':<30} {'Count':>8}")
        print("-" * 40)
        for tur in LEVEL_1_TYPES:
            page = await client.search_page(tur.value, page=1, page_size=1)
            if page.error:
                print(f"{tur.value:<30} {'ERROR':>8}  ({page.error})")
            else:
                print(f"{tur.value:<30} {page.total:>8,}")
        print()


async def dry_run(types_filter: list[str] | None) -> None:
    """Fetch first page of each type and show sample documents."""
    from pipeline.ingestion.bedesten_client import BedestenClient
    from pipeline.ingestion.crawler import LEVEL_1_TYPES
    from pipeline.models.document import MevzuatTur

    types = _resolve_types(types_filter)

    async with BedestenClient() as client:
        for tur in types:
            print(f"\n--- {tur.value} ---")
            page = await client.search_page(tur.value, page=1, page_size=5)
            if page.error:
                print(f"  ERROR: {page.error}")
                continue
            print(f"  Total: {page.total:,}")
            for hit in page.hits:
                print(f"  [{hit.mevzuat_no}] {hit.mevzuat_adi[:70]}")
    print()


async def main_run(args: argparse.Namespace) -> None:
    from pipeline.ingestion.crawler import Crawler, LEVEL_1_TYPES
    from pipeline.models.document import MevzuatTur
    from pipeline.storage.raw_store import RawStore

    types = _resolve_types(args.types)

    crawler = Crawler(
        raw_store=RawStore(args.raw_dir),
        progress_dir=args.state_dir,
        chunks_dir=args.chunks_dir,
        parsed_dir=args.parsed_dir,
        requests_per_second=args.rps,
    )

    logger.info(
        "Starting pipeline — types: %s | rps: %.2f",
        [t.value for t in types],
        args.rps,
    )

    results = await crawler.run(types=types, mevzuat_nos=args.mevzuat_nos)

    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE")
    print("=" * 60)
    for r in results:
        print(
            f"  {r.mevzuat_tur:<30} "
            f"fetched={r.total_fetched:>6} "
            f"stored={r.total_stored:>6} "
            f"skipped={r.total_skipped:>6} "
            f"errors={r.total_errors:>4}"
        )
    print()


def _resolve_types(types_filter: list[str] | None):
    from pipeline.ingestion.crawler import LEVEL_1_TYPES
    from pipeline.models.document import MevzuatTur

    if not types_filter:
        return LEVEL_1_TYPES

    resolved = []
    for t in types_filter:
        try:
            resolved.append(MevzuatTur(t))
        except ValueError:
            logger.error("Unknown type: %s. Valid types: %s", t, [m.value for m in MevzuatTur])
            sys.exit(1)
    return resolved


async def court_run(args: argparse.Namespace) -> None:
    from pipeline.ingestion.court_crawler import CourtCrawler, COURT_TYPES

    courts = args.courts or list(COURT_TYPES)

    crawler = CourtCrawler(
        parsed_dir="./parsed/courts",
        progress_dir=args.state_dir if hasattr(args, "state_dir") else "./pipeline_state",
        requests_per_second=args.rps if hasattr(args, "rps") else 0.5,
    )

    logger.info(
        "Starting court crawl — courts: %s | start: %s | end: %s",
        courts, args.court_start, args.court_end,
    )

    results = await crawler.run(
        courts=courts,
        start_date=args.court_start,
        end_date=args.court_end,
    )

    print("\n" + "=" * 60)
    print("COURT CRAWL COMPLETE")
    print("=" * 60)
    for r in results:
        print(
            f"  {r.court:<30} "
            f"fetched={r.total_fetched:>6} "
            f"stored={r.total_stored:>6} "
            f"skipped={r.total_skipped:>6} "
            f"errors={r.total_errors:>4}"
        )
    print("\nNext step: python embed_and_store.py")
    print()


# ---------------------------------------------------------------------------
# Entry
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    args = parse_args()

    if args.count_only:
        asyncio.run(count_only())
    elif args.dry_run:
        asyncio.run(dry_run(args.types))
    elif args.courts is not None:
        asyncio.run(court_run(args))
    else:
        asyncio.run(main_run(args))
