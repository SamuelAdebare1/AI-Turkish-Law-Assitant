"""
HTML → ParsedDocument converter.

The bedesten API returns base64-encoded HTML. This module:
1. Parses the HTML with BeautifulSoup
2. Extracts article structure (with or without a madde tree)
3. Normalizes Turkish text
4. Produces a ParsedDocument with confidence score

Confidence scoring:
- 1.0  : article tree used, all articles matched
- 0.8  : article tree used, some articles unmatched
- 0.6  : heuristic extraction (no tree available)
- < 0.5: flagged with warnings for manual review
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Optional

from bs4 import BeautifulSoup, NavigableString, Tag

from pipeline.ingestion.bedesten_client import MaddeTreeNode
from pipeline.models.document import (
    MevzuatTur,
    ParsedArticle,
    ParsedDocument,
    RawDocument,
)
from pipeline.parsing.normalizer import normalize, normalize_article_number

logger = logging.getLogger(__name__)

# Heuristic patterns to identify article headings in HTML
_ARTICLE_HEADING_RE = re.compile(
    r"^(?:MADDE|Madde)\s+(\d+)\s*[–\-—]?\s*(.*)?$",
    re.MULTILINE,
)

PARSER_VERSION = "1.0.0"


class HtmlParser:
    """
    Stateless parser. One instance can be reused across many documents.
    """

    def parse(
        self,
        raw: RawDocument,
        object_key: str,
        tree: Optional[list[MaddeTreeNode]] = None,
    ) -> ParsedDocument:
        """
        Convert a RawDocument into a ParsedDocument.

        Args:
            raw:        The raw document (contains decoded HTML).
            object_key: The raw store key, stored for lineage.
            tree:       Optional article tree from /mevzuatMaddeTree.
                        Enables structure-aware parsing with higher confidence.
        """
        html = raw.raw_html
        soup = BeautifulSoup(html, "lxml")
        self._strip_boilerplate(soup)

        warnings: list[str] = []
        articles: list[ParsedArticle] = []
        preamble: Optional[str] = None
        confidence: float = 1.0

        if tree:
            articles, preamble, conf_penalty, tree_warnings = self._parse_with_tree(soup, tree)
            confidence -= conf_penalty
            warnings.extend(tree_warnings)
        else:
            articles, preamble, heuristic_warnings = self._parse_heuristic(soup)
            confidence = 0.6
            warnings.extend(heuristic_warnings)

        if not articles:
            warnings.append("No articles extracted — document may be non-standard")
            confidence = min(confidence, 0.3)

        return ParsedDocument(
            canonical_id=raw.canonical_id,
            mevzuat_id=raw.mevzuat_id,
            mevzuat_no=raw.mevzuat_no,
            mevzuat_adi=raw.mevzuat_adi,
            document_type=raw.document_type,
            mevzuat_tur=raw.mevzuat_tur,
            resmi_gazete_tarihi=raw.resmi_gazete_tarihi,
            resmi_gazete_sayisi=raw.resmi_gazete_sayisi,
            preamble=normalize(preamble) if preamble else None,
            articles=articles,
            raw_object_key=object_key,
            content_hash=raw.content_hash,
            parsed_at=datetime.now(timezone.utc),
            parser_version=PARSER_VERSION,
            parse_confidence=round(max(0.0, min(1.0, confidence)), 3),
            parse_warnings=warnings,
        )

    # ------------------------------------------------------------------
    # Tree-guided parsing (preferred — higher confidence)
    # ------------------------------------------------------------------

    def _parse_with_tree(
        self,
        soup: BeautifulSoup,
        tree: list[MaddeTreeNode],
    ) -> tuple[list[ParsedArticle], Optional[str], float, list[str]]:
        """
        Use the madde tree to identify article boundaries.
        Returns (articles, preamble, confidence_penalty, warnings).
        """
        flat_nodes = self._flatten_tree(tree)
        full_text = self._soup_to_text(soup)

        articles: list[ParsedArticle] = []
        warnings: list[str] = []
        unmatched = 0

        for node in flat_nodes:
            if not node.madde_no:
                continue

            article_num = normalize_article_number(node.madde_no)
            text = self._extract_article_text(full_text, article_num)

            if not text:
                warnings.append(f"Article {article_num} not found in HTML content")
                unmatched += 1
                continue

            articles.append(ParsedArticle(
                article_number=article_num,
                article_title=normalize(node.madde_baslik) if node.madde_baslik else None,
                article_text=normalize(text),
                madde_id=node.madde_id,
                text_hash=ParsedArticle.compute_hash(text),
            ))

        preamble = self._extract_preamble(full_text)
        penalty = (unmatched / max(len(flat_nodes), 1)) * 0.4

        return articles, preamble, penalty, warnings

    def _flatten_tree(self, nodes: list[MaddeTreeNode]) -> list[MaddeTreeNode]:
        """Depth-first flatten of the madde tree to get leaf article nodes."""
        result = []
        for node in nodes:
            if node.madde_no and not node.children:
                result.append(node)
            elif node.children:
                result.extend(self._flatten_tree(node.children))
            else:
                result.append(node)
        return result

    # ------------------------------------------------------------------
    # Heuristic parsing (fallback — no tree available)
    # ------------------------------------------------------------------

    def _parse_heuristic(
        self,
        soup: BeautifulSoup,
    ) -> tuple[list[ParsedArticle], Optional[str], list[str]]:
        """
        Extract articles by scanning for 'MADDE N' patterns in the text.
        Less reliable than tree-guided parsing.
        """
        full_text = self._soup_to_text(soup)
        articles: list[ParsedArticle] = []
        warnings: list[str] = ["Using heuristic extraction (no article tree available)"]

        segments = _ARTICLE_HEADING_RE.split(full_text)
        # split produces: [pre_text, num1, title1, body1, num2, title2, body2, ...]
        preamble = segments[0].strip() if segments else None

        i = 1
        while i + 2 < len(segments):
            raw_num = segments[i].strip()
            raw_title = segments[i + 1].strip() if segments[i + 1] else None
            raw_body = segments[i + 2].strip()

            article_num = normalize_article_number(raw_num)
            text = f"Madde {article_num}"
            if raw_title:
                text += f" — {normalize(raw_title)}"
            text += f"\n{normalize(raw_body)}"

            articles.append(ParsedArticle(
                article_number=article_num,
                article_title=normalize(raw_title) if raw_title else None,
                article_text=normalize(text),
                madde_id=None,
                text_hash=ParsedArticle.compute_hash(text),
            ))
            i += 3

        return articles, preamble, warnings

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _strip_boilerplate(self, soup: BeautifulSoup) -> None:
        for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
            tag.decompose()

    def _soup_to_text(self, soup: BeautifulSoup) -> str:
        body = soup.find("body") or soup
        lines = []
        for elem in body.descendants:
            if isinstance(elem, NavigableString):
                text = str(elem).strip()
                if text:
                    lines.append(text)
            elif isinstance(elem, Tag) and elem.name in ("p", "br", "div", "tr"):
                lines.append("\n")
        return normalize("\n".join(lines))

    def _extract_article_text(self, full_text: str, article_num: str) -> Optional[str]:
        """
        Extract the text block for a specific article number from the full text.
        Searches for 'MADDE {num}' and captures until the next 'MADDE' heading.
        """
        pattern = re.compile(
            rf"(?:MADDE|Madde)\s+{re.escape(article_num)}\b(.*?)(?=(?:MADDE|Madde)\s+\d|$)",
            re.DOTALL,
        )
        match = pattern.search(full_text)
        if not match:
            return None
        return f"Madde {article_num}{match.group(1)}".strip()

    def _extract_preamble(self, full_text: str) -> Optional[str]:
        """Text before the first MADDE heading."""
        first_madde = _ARTICLE_HEADING_RE.search(full_text)
        if not first_madde or first_madde.start() == 0:
            return None
        preamble = full_text[: first_madde.start()].strip()
        return preamble if len(preamble) > 50 else None
