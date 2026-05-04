"""
Async HTTP client for Anayasa Mahkemesi (Constitutional Court) norm-review decisions.
Search endpoint: GET  https://normkararlarbilgibankasi.anayasa.gov.tr/Ara
Document endpoint: GET the URL extracted from each search result card.
Decision text lives in: div#Karar.KararMetni
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass
from typing import AsyncIterator, Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BASE_URL = "https://normkararlarbilgibankasi.anayasa.gov.tr"
HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}

_RESULTS_PER_PAGE = 10


@dataclass
class AnayasaHit:
    url: str           # absolute URL to the full decision page
    reference: str     # e.g. "E.2023/1, K.2023/100"
    karar_tarihi: str  # decision date, extracted from card text


@dataclass
class AnayasaPage:
    hits: list[AnayasaHit]
    total: int
    error: Optional[str] = None


@dataclass
class AnayasaDocument:
    url: str
    reference: str
    text: str
    error: Optional[str] = None


class AnayasaClient:
    _RETRY_ATTEMPTS = 3
    _RETRY_BASE_DELAY = 2.0
    _RETRY_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self, requests_per_second: float = 0.5):
        self._rps = requests_per_second
        self._min_interval = 1.0 / requests_per_second
        self._last_request_time = 0.0
        self._lock = asyncio.Lock()
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self) -> AnayasaClient:
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers=HEADERS,
            timeout=60.0,
            verify=True,
            follow_redirects=True,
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

    async def _get(self, path: str, params: dict | None = None) -> httpx.Response:
        assert self._client, "Use AnayasaClient as async context manager"
        await self._throttle()

        for attempt in range(1, self._RETRY_ATTEMPTS + 1):
            try:
                resp = await self._client.get(path, params=params)
                if resp.status_code in self._RETRY_STATUS_CODES:
                    delay = self._RETRY_BASE_DELAY * (2 ** (attempt - 1))
                    logger.warning("HTTP %s, retry %d in %.1fs", resp.status_code, attempt, delay)
                    await asyncio.sleep(delay)
                    continue
                resp.raise_for_status()
                return resp
            except httpx.TimeoutException:
                delay = self._RETRY_BASE_DELAY * (2 ** (attempt - 1))
                logger.warning("Timeout, retry %d in %.1fs", attempt, delay)
                await asyncio.sleep(delay)
            except httpx.HTTPStatusError as exc:
                logger.error("HTTP error: %s", exc)
                raise

        raise RuntimeError(f"All {self._RETRY_ATTEMPTS} attempts failed for {path}")

    async def search_page(
        self,
        page: int = 1,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> AnayasaPage:
        """Fetch one page of norm-review decisions. Dates in DD.MM.YYYY format."""
        params: dict = {
            "SatirSayisi": str(_RESULTS_PER_PAGE),
            "page": str(page),
        }
        if start_date:
            params["IlkIncelemeTarihiIlk"] = start_date
        if end_date:
            params["IlkIncelemeTarihiSon"] = end_date

        try:
            resp = await self._get("/Ara", params=params)
        except Exception as exc:
            return AnayasaPage(hits=[], total=0, error=str(exc))

        soup = BeautifulSoup(resp.text, "lxml")

        # Total count — "X KARAR BULUNDU" or similar
        total = 0
        count_div = soup.find("div", class_="bulunankararsayisi") or \
                    soup.find("div", class_="bulunankararsayisiMobil")
        if count_div:
            m = re.search(r"(\d[\d.,]*)", count_div.get_text())
            if m:
                total = int(m.group(1).replace(".", "").replace(",", ""))

        hits: list[AnayasaHit] = []
        for card in soup.find_all("div", class_="birkarar"):
            link = card.find("a", href=True)
            if not link:
                continue
            href = link["href"]
            url = href if href.startswith("http") else urljoin(BASE_URL, href)
            reference = link.get_text(strip=True)

            # Try to extract date from card text
            card_text = card.get_text(" ", strip=True)
            date_match = re.search(r"\d{2}\.\d{2}\.\d{4}", card_text)
            karar_tarihi = date_match.group(0) if date_match else ""

            hits.append(AnayasaHit(url=url, reference=reference, karar_tarihi=karar_tarihi))

        return AnayasaPage(hits=hits, total=total)

    async def iter_all(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> AsyncIterator[AnayasaHit]:
        """Async generator over all decisions in the given date window."""
        page = 1
        seen = 0

        while True:
            result = await self.search_page(
                page=page, start_date=start_date, end_date=end_date,
            )

            if result.error:
                logger.error("Anayasa search error on page %d: %s", page, result.error)
                break

            if not result.hits:
                break

            for hit in result.hits:
                yield hit
                seen += 1

            total = result.total or seen
            logger.info("[Anayasa] page %d — fetched %d / %d", page, seen, total)

            if seen >= total:
                break

            page += 1

    async def get_document(self, hit: AnayasaHit) -> AnayasaDocument:
        """Fetch full decision text from the decision page URL."""
        try:
            resp = await self._get(hit.url)
        except Exception as exc:
            return AnayasaDocument(url=hit.url, reference=hit.reference, text="", error=str(exc))

        soup = BeautifulSoup(resp.text, "lxml")

        # Decision text is in div#Karar.KararMetni
        karar_div = soup.find("div", id="Karar") or soup.find("div", class_="KararMetni")
        if karar_div:
            for tag in karar_div(["script", "style"]):
                tag.decompose()
            text = karar_div.get_text(separator="\n", strip=True)
        else:
            # Fallback: extract all body text
            for tag in soup(["script", "style", "nav", "header", "footer"]):
                tag.decompose()
            text = soup.get_text(separator="\n", strip=True)

        if not text:
            return AnayasaDocument(url=hit.url, reference=hit.reference, text="", error="Empty document")

        return AnayasaDocument(url=hit.url, reference=hit.reference, text=text)
