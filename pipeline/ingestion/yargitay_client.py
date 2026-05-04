"""
Async HTTP client for Yargıtay (Court of Cassation) decision database.
Search endpoint: POST https://karararama.yargitay.gov.tr/aramadetaylist
Document endpoint: GET  https://karararama.yargitay.gov.tr/getDokuman?id={id}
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

BASE_URL = "https://karararama.yargitay.gov.tr"
HEADERS = {
    "Content-Type": "application/json; charset=UTF-8",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
    "X-KL-KIS-Ajax-Request": "Ajax_Request",
    "Referer": "https://karararama.yargitay.gov.tr/",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}


@dataclass
class YargitayHit:
    id: str
    birim: str
    esas_yili: str
    esas_sira_no: str
    karar_yili: str
    karar_sira_no: str
    karar_tarihi: str

    @property
    def esas_no(self) -> str:
        return f"{self.esas_yili}/{self.esas_sira_no}"

    @property
    def karar_no(self) -> str:
        return f"{self.karar_yili}/{self.karar_sira_no}"

    @property
    def label(self) -> str:
        return f"Yargıtay {self.birim} E.{self.esas_no} K.{self.karar_no}"


@dataclass
class YargitayPage:
    hits: list[YargitayHit]
    total: int
    error: Optional[str] = None


@dataclass
class YargitayDocument:
    id: str
    text: str
    error: Optional[str] = None


class YargitayClient:
    _RETRY_ATTEMPTS = 3
    _RETRY_BASE_DELAY = 2.0
    _RETRY_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self, requests_per_second: float = 0.5):
        self._rps = requests_per_second
        self._min_interval = 1.0 / requests_per_second
        self._last_request_time = 0.0
        self._lock = asyncio.Lock()
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self) -> YargitayClient:
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers=HEADERS,
            timeout=60.0,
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
        assert self._client, "Use YargitayClient as async context manager"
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
        assert self._client, "Use YargitayClient as async context manager"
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
    ) -> YargitayPage:
        """Fetch one page of decisions. Dates in DD.MM.YYYY format."""
        data: dict = {
            "arananKelime": "",
            "pageSize": page_size,
            "pageNumber": page,
        }
        if start_date:
            data["baslangicTarihi"] = start_date
        if end_date:
            data["bitisTarihi"] = end_date
        if chamber:
            data["birimYrgKurulDaire"] = chamber

        try:
            resp = await self._post("/aramadetaylist", {"data": data})
        except Exception as exc:
            return YargitayPage(hits=[], total=0, error=str(exc))

        body = resp.get("data", {}) or {}
        records = body.get("data", []) or []
        total = body.get("recordsTotal", 0)

        hits = [
            YargitayHit(
                id=str(r.get("id", "")),
                birim=str(r.get("birim", "")),
                esas_yili=str(r.get("esasYili", "")),
                esas_sira_no=str(r.get("esasSiraNo", "")),
                karar_yili=str(r.get("kararYili", "")),
                karar_sira_no=str(r.get("kararSiraNo", "")),
                karar_tarihi=str(r.get("kararTarihi", "")),
            )
            for r in records
            if r.get("id")
        ]

        return YargitayPage(hits=hits, total=total)

    async def iter_all(
        self,
        page_size: int = 10,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> AsyncIterator[YargitayHit]:
        """Async generator over all decisions in the given date window."""
        page = 1
        seen = 0

        while True:
            result = await self.search_page(
                page=page, page_size=page_size,
                start_date=start_date, end_date=end_date,
            )

            if result.error:
                logger.error("Yargıtay search error on page %d: %s", page, result.error)
                break

            if not result.hits:
                break

            for hit in result.hits:
                yield hit
                seen += 1

            logger.info("[Yargıtay] page %d — fetched %d / %d", page, seen, result.total)

            if seen >= result.total:
                break

            page += 1

    async def get_document(self, decision_id: str) -> YargitayDocument:
        """Fetch full decision text for a given ID."""
        try:
            resp = await self._get("/getDokuman", params={"id": decision_id})
        except Exception as exc:
            return YargitayDocument(id=decision_id, text="", error=str(exc))

        try:
            html = resp.json().get("data", "") or ""
        except Exception:
            html = resp.text

        if not html:
            return YargitayDocument(id=decision_id, text="", error="Empty document")

        return YargitayDocument(id=decision_id, text=_html_to_text(html))


def _html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)
