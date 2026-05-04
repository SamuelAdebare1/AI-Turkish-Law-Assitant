"""
Async HTTP client for Danıştay (Council of State) decision database.
Search endpoint: POST https://karararama.danistay.gov.tr/aramadetaylist
Document endpoint: GET  https://karararama.danistay.gov.tr/getDokuman?id={id}&arananKelime=
SSL verification is disabled — the site has a known certificate issue.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import AsyncIterator, Optional

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BASE_URL = "https://karararama.danistay.gov.tr"
HEADERS = {
    "Content-Type": "application/json; charset=UTF-8",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://karararama.danistay.gov.tr/",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}


@dataclass
class DanistayHit:
    id: str
    daire: str
    esas_yil: str
    esas_sira_no: str
    karar_yil: str
    karar_sira_no: str
    karar_tarihi: str

    @property
    def esas_no(self) -> str:
        return f"{self.esas_yil}/{self.esas_sira_no}"

    @property
    def karar_no(self) -> str:
        return f"{self.karar_yil}/{self.karar_sira_no}"

    @property
    def label(self) -> str:
        return f"Danıştay {self.daire} E.{self.esas_no} K.{self.karar_no}"


@dataclass
class DanistayPage:
    hits: list[DanistayHit]
    total: int
    error: Optional[str] = None


@dataclass
class DanistayDocument:
    id: str
    text: str
    error: Optional[str] = None


class DanistayClient:
    _RETRY_ATTEMPTS = 3
    _RETRY_BASE_DELAY = 2.0
    _RETRY_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self, requests_per_second: float = 0.5):
        self._rps = requests_per_second
        self._min_interval = 1.0 / requests_per_second
        self._last_request_time = 0.0
        self._lock = asyncio.Lock()
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self) -> DanistayClient:
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers=HEADERS,
            timeout=30.0,
            verify=False,
        )
        return self

    async def __aexit__(self, *_) -> None:
        if self._client:
            await self._client.aclose()

    async def _throttle(self) -> None:
        async with self._lock:
            now = asyncio.get_event_loop().time()
            wait = self._min_interval - (now - self._last_request_time)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request_time = asyncio.get_event_loop().time()

    async def _post(self, endpoint: str, body: dict) -> dict:
        assert self._client, "Use DanistayClient as async context manager"
        await self._throttle()

        for attempt in range(1, self._RETRY_ATTEMPTS + 1):
            try:
                resp = await self._client.post(endpoint, json=body)
                if resp.status_code in self._RETRY_STATUS_CODES:
                    delay = self._RETRY_BASE_DELAY * (2 ** (attempt - 1))
                    logger.warning("HTTP %s, retry %d in %.1fs", resp.status_code, attempt, delay)
                    await asyncio.sleep(delay)
                    continue
                resp.raise_for_status()
                return resp.json()
            except httpx.TimeoutException:
                delay = self._RETRY_BASE_DELAY * (2 ** (attempt - 1))
                logger.warning("Timeout, retry %d in %.1fs", attempt, delay)
                await asyncio.sleep(delay)
            except httpx.HTTPStatusError as exc:
                logger.error("HTTP error: %s", exc)
                raise

        raise RuntimeError(f"All {self._RETRY_ATTEMPTS} attempts failed for {endpoint}")

    async def _get(self, endpoint: str, params: dict | None = None) -> httpx.Response:
        assert self._client, "Use DanistayClient as async context manager"
        await self._throttle()

        for attempt in range(1, self._RETRY_ATTEMPTS + 1):
            try:
                resp = await self._client.get(endpoint, params=params)
                if resp.status_code in self._RETRY_STATUS_CODES:
                    delay = self._RETRY_BASE_DELAY * (2 ** (attempt - 1))
                    await asyncio.sleep(delay)
                    continue
                resp.raise_for_status()
                return resp
            except httpx.TimeoutException:
                delay = self._RETRY_BASE_DELAY * (2 ** (attempt - 1))
                await asyncio.sleep(delay)
            except httpx.HTTPStatusError as exc:
                logger.error("HTTP error: %s", exc)
                raise

        raise RuntimeError(f"All {self._RETRY_ATTEMPTS} attempts failed for {endpoint}")

    async def search_page(
        self,
        page: int = 1,
        page_size: int = 10,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        chamber: Optional[str] = None,
    ) -> DanistayPage:
        """Fetch one page of decisions. Dates in DD.MM.YYYY format."""
        data: dict = {
            "pageSize": page_size,
            "pageNumber": page,
            "siralama": "1",
            "siralamaDirection": "desc",
        }
        if start_date:
            data["baslangicTarihi"] = start_date
        if end_date:
            data["bitisTarihi"] = end_date
        if chamber:
            data["daire"] = chamber

        try:
            resp = await self._post("/aramadetaylist", {"data": data})
        except Exception as exc:
            return DanistayPage(hits=[], total=0, error=str(exc))

        body = resp.get("data", {}) or {}
        records = body.get("data", []) or []
        total = body.get("recordsTotal", 0)

        hits = [
            DanistayHit(
                id=str(r.get("id", "")),
                daire=str(r.get("daire", "")),
                esas_yil=str(r.get("esasYil", "")),
                esas_sira_no=str(r.get("esasSiraNo", "")),
                karar_yil=str(r.get("kararYil", "")),
                karar_sira_no=str(r.get("kararSiraNo", "")),
                karar_tarihi=str(r.get("kararTarihi", "")),
            )
            for r in records
            if r.get("id")
        ]

        return DanistayPage(hits=hits, total=total)

    async def iter_all(
        self,
        page_size: int = 10,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> AsyncIterator[DanistayHit]:
        """Async generator over all decisions in the given date window."""
        page = 1
        seen = 0

        while True:
            result = await self.search_page(
                page=page, page_size=page_size,
                start_date=start_date, end_date=end_date,
            )

            if result.error:
                logger.error("Danıştay search error on page %d: %s", page, result.error)
                break

            if not result.hits:
                break

            for hit in result.hits:
                yield hit
                seen += 1

            logger.info("[Danıştay] page %d — fetched %d / %d", page, seen, result.total)

            if seen >= result.total:
                break

            page += 1

    async def get_document(self, decision_id: str) -> DanistayDocument:
        """Fetch full decision text. Response is raw HTML (not JSON-wrapped)."""
        try:
            resp = await self._get(
                "/getDokuman",
                params={"id": decision_id, "arananKelime": ""},
            )
        except Exception as exc:
            return DanistayDocument(id=decision_id, text="", error=str(exc))

        html = resp.text
        if not html:
            return DanistayDocument(id=decision_id, text="", error="Empty document")

        return DanistayDocument(id=decision_id, text=_html_to_text(html))


def _html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)
