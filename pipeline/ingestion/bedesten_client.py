"""
Async HTTP client for bedesten.adalet.gov.tr/mevzuat.

This is the raw network layer — no business logic, no parsing, no caching.
It returns exactly what the API returns, decoded from base64 where applicable.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Optional

import httpx

logger = logging.getLogger(__name__)

BASE_URL = "https://bedesten.adalet.gov.tr/mevzuat"

HEADERS = {
    "Content-Type": "application/json; charset=utf-8",
    "AdaletApplicationName": "UyapMevzuat",
    "Origin": "https://mevzuat.adalet.gov.tr",
    "Referer": "https://mevzuat.adalet.gov.tr/",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}

APP_NAME = "UyapMevzuat"


def _wrap(data: dict) -> dict:
    return {"data": data, "applicationName": APP_NAME}


def _wrap_paging(data: dict) -> dict:
    return {"data": data, "applicationName": APP_NAME, "paging": True}


def _decode_b64(raw: str) -> str:
    try:
        return base64.b64decode(raw).decode("utf-8", errors="replace")
    except Exception:
        return raw


# ---------------------------------------------------------------------------
# Response dataclasses — thin wrappers, no Pydantic overhead at network layer
# ---------------------------------------------------------------------------

@dataclass
class SearchHit:
    mevzuat_id: str
    mevzuat_no: str
    mevzuat_adi: str
    mevzuat_tur: Optional[Any]
    mevzuat_tertip: Optional[str]
    gerekce_id: Optional[str]
    resmi_gazete_tarihi: Optional[str]
    resmi_gazete_sayisi: Optional[str]


@dataclass
class SearchPage:
    hits: list[SearchHit]
    total: int
    start: int
    error: Optional[str] = None


@dataclass
class DocumentContent:
    html: str          # decoded HTML string
    mime_type: str
    error: Optional[str] = None


@dataclass
class MaddeTreeNode:
    madde_id: Optional[str]
    madde_no: Optional[str]
    madde_baslik: Optional[str]
    gerekce_id: Optional[str]
    children: list[MaddeTreeNode] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

class BedestenClient:
    """
    Rate-limited async client for bedesten.adalet.gov.tr.

    Use as an async context manager:
        async with BedestenClient() as client:
            page = await client.search_page("KANUN", page=1)
    """

    # Conservative: 10 req/min observed to be safe. Adjust if you see 429s.
    _RATE_LIMIT_RPS = 0.2          # requests per second (1 every 5 seconds)
    _RETRY_ATTEMPTS = 5
    _RETRY_BASE_DELAY = 2.0        # seconds, doubles each retry
    _RETRY_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self, requests_per_second: float = _RATE_LIMIT_RPS):
        self._rps = requests_per_second
        self._min_interval = 1.0 / requests_per_second
        self._last_request_time = 0.0
        self._lock = asyncio.Lock()
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self) -> BedestenClient:
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers=HEADERS,
            timeout=45.0,
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, *_) -> None:
        if self._client:
            await self._client.aclose()

    # ------------------------------------------------------------------
    # Rate limiting + retry
    # ------------------------------------------------------------------

    async def _post(self, endpoint: str, body: dict) -> dict:
        """Rate-limited POST with exponential backoff retry."""
        assert self._client, "Use BedestenClient as async context manager"

        async with self._lock:
            now = asyncio.get_event_loop().time()
            wait = self._min_interval - (now - self._last_request_time)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request_time = asyncio.get_event_loop().time()

        for attempt in range(1, self._RETRY_ATTEMPTS + 1):
            try:
                resp = await self._client.post(endpoint, json=body)

                if resp.status_code in self._RETRY_STATUS_CODES:
                    delay = self._RETRY_BASE_DELAY * (2 ** (attempt - 1))
                    logger.warning(
                        "HTTP %s from %s, attempt %d/%d, retrying in %.1fs",
                        resp.status_code, endpoint, attempt, self._RETRY_ATTEMPTS, delay,
                    )
                    await asyncio.sleep(delay)
                    continue

                resp.raise_for_status()
                return resp.json()

            except httpx.TimeoutException:
                delay = self._RETRY_BASE_DELAY * (2 ** (attempt - 1))
                logger.warning("Timeout on %s, attempt %d/%d, retrying in %.1fs",
                               endpoint, attempt, self._RETRY_ATTEMPTS, delay)
                await asyncio.sleep(delay)

            except httpx.HTTPStatusError as exc:
                logger.error("Non-retryable HTTP error on %s: %s", endpoint, exc)
                raise

        raise RuntimeError(f"All {self._RETRY_ATTEMPTS} attempts failed for {endpoint}")

    def _check_success(self, body: dict) -> Optional[str]:
        """Returns error string if response is not SUCCESS, else None."""
        meta = body.get("metadata", {})
        if meta.get("FMTY") != "SUCCESS":
            return meta.get("FMTE", "Unknown API error")
        return None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def search_page(
        self,
        mevzuat_tur: str,
        page: int = 1,
        page_size: int = 20,
        mevzuat_no: Optional[str] = None,
    ) -> SearchPage:
        """
        Fetch one page of documents for a given legislation type.
        Pass mevzuat_no to target a specific law by its official number.
        """
        payload: dict = {
            "pageSize": page_size,
            "pageNumber": page,
            "mevzuatTurList": [mevzuat_tur],
            "sortFields": ["RESMI_GAZETE_TARIHI"],
            "sortDirection": "asc",
        }
        if mevzuat_no is not None:
            payload["mevzuatNo"] = mevzuat_no
        body = _wrap_paging(payload)

        try:
            resp = await self._post("/searchDocuments", body)
        except Exception as exc:
            return SearchPage(hits=[], total=0, start=0, error=str(exc))

        if err := self._check_success(resp):
            return SearchPage(hits=[], total=0, start=0, error=err)

        data = resp.get("data") or {}
        hits = []
        for item in data.get("mevzuatList", []):
            # mevzuatTur can be dict or string depending on API version
            tur = item.get("mevzuatTur")
            if isinstance(tur, dict):
                tur = tur.get("name") or tur.get("id")

            hits.append(SearchHit(
                mevzuat_id=str(item.get("mevzuatId", "")),
                mevzuat_no=str(item.get("mevzuatNo", "")),
                mevzuat_adi=item.get("mevzuatAdi", ""),
                mevzuat_tur=tur,
                mevzuat_tertip=str(item.get("mevzuatTertip", "")) or None,
                gerekce_id=item.get("gerekceId"),
                resmi_gazete_tarihi=item.get("resmiGazeteTarihi"),
                resmi_gazete_sayisi=item.get("resmiGazeteSayisi"),
            ))

        return SearchPage(
            hits=hits,
            total=data.get("total", 0),
            start=data.get("start", 0),
        )

    async def iter_all(
        self,
        mevzuat_tur: str,
        page_size: int = 20,
        mevzuat_no: Optional[str] = None,
    ) -> AsyncIterator[SearchHit]:
        """
        Async generator that walks ALL pages for a given type.
        Pass mevzuat_no to restrict iteration to a single specific law.
        """
        page = 1
        seen = 0

        while True:
            result = await self.search_page(
                mevzuat_tur, page=page, page_size=page_size, mevzuat_no=mevzuat_no
            )

            if result.error:
                logger.error("Search error on page %d for %s: %s", page, mevzuat_tur, result.error)
                break

            if not result.hits:
                break

            for hit in result.hits:
                yield hit
                seen += 1

            logger.info(
                "[%s] page %d — fetched %d, total %d",
                mevzuat_tur, page, seen, result.total,
            )

            if seen >= result.total:
                break

            page += 1

    async def get_madde_content(self, madde_id: str) -> DocumentContent:
        """Fetch HTML content for a single article by its madde_id."""
        body = _wrap({"documentType": "MADDE", "id": madde_id})

        try:
            resp = await self._post("/getDocumentContent", body)
        except Exception as exc:
            return DocumentContent(html="", mime_type="", error=str(exc))

        if err := self._check_success(resp):
            return DocumentContent(html="", mime_type="", error=err)

        data = resp.get("data") or {}
        raw = data.get("content", "")
        html = _decode_b64(raw) if raw else ""
        mime = data.get("mimeType", "text/html")
        return DocumentContent(html=html, mime_type=mime)

    async def get_document_content(self, mevzuat_id: str) -> DocumentContent:
        """Fetch and decode full document HTML."""
        body = _wrap({"documentType": "MEVZUAT", "id": mevzuat_id})

        try:
            resp = await self._post("/getDocumentContent", body)
        except Exception as exc:
            return DocumentContent(html="", mime_type="", error=str(exc))

        if err := self._check_success(resp):
            return DocumentContent(html="", mime_type="", error=err)

        data = resp.get("data") or {}
        raw = data.get("content", "")
        html = _decode_b64(raw) if raw else ""
        mime = data.get("mimeType", "text/html")

        return DocumentContent(html=html, mime_type=mime)

    async def get_article_tree(self, mevzuat_id: str) -> tuple[list[MaddeTreeNode], Optional[str]]:
        """Fetch the article tree (table of contents) for a document."""
        body = _wrap({"mevzuatId": mevzuat_id})

        try:
            resp = await self._post("/mevzuatMaddeTree", body)
        except Exception as exc:
            return [], str(exc)

        if err := self._check_success(resp):
            return [], err

        data = resp.get("data") or {}
        children = data.get("children", []) if isinstance(data, dict) else []

        return [self._parse_node(n) for n in children], None

    def _parse_node(self, raw: dict) -> MaddeTreeNode:
        children = [self._parse_node(c) for c in raw.get("children", [])]
        return MaddeTreeNode(
            madde_id=str(raw["maddeId"]) if raw.get("maddeId") is not None else None,
            madde_no=str(raw["maddeNo"]) if raw.get("maddeNo") is not None else None,
            madde_baslik=raw.get("maddeBaslik") or raw.get("title"),
            gerekce_id=str(raw["gerekceId"]) if raw.get("gerekceId") is not None else None,
            children=children,
        )

    async def get_mevzuat_types(self) -> list[dict]:
        """Returns all available legislation types with document counts."""
        body = _wrap({})
        try:
            resp = await self._post("/mevzuatTypes", body)
        except Exception as exc:
            logger.error("Failed to fetch mevzuat types: %s", exc)
            return []

        if self._check_success(resp):
            return []

        return resp.get("data") or []
