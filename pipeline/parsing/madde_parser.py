"""
Parser for individual madde (article) HTML fragments from the Bedesten per-article endpoint.

Each page is a bare HTML fragment (no <html>/<head>/<body> wrapper) with:
  - <p class="MsoNormal">   primary article text
  - <p class="MsoTitle">    additional paragraph content
  - <h2>, <h3>              sub-section headings embedded between paragraphs
  - <b>MADDE N-</b>         article number marker in the leading paragraph
  - <span style="...">      inline styled runs

This is intentionally separate from HtmlParser because:
  - No article boundary detection is needed — each page is exactly one article.
  - The HTML uses Word export classes (MsoNormal, MsoTitle), not semantic tags.
  - Sub-section headings (<h2>) appear as siblings of <p>, not wrappers around it.
  - Fragments occasionally open with a bare section-title paragraph before
    the "MADDE N-" marker (e.g. article 649 of Borçlar Kanunu).
"""

from __future__ import annotations

import re
from typing import Optional

from bs4 import BeautifulSoup, NavigableString, Tag

from pipeline.parsing.normalizer import normalize

_BLOCK_TAGS = frozenset({"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "dt", "dd", "blockquote"})

# Matches "MADDE 1-", "MADDE 49 -", "Madde 100—", etc.
_MADDE_MARKER_RE = re.compile(r"(?:MADDE|Madde)\s+[\dA-Za-z]+\s*[-–—]")


class MaddePageParser:
    """
    Stateless parser for a single madde HTML fragment.
    One instance can be reused across many articles.
    """

    def parse(self, html: str, expected_madde_no: str) -> Optional[str]:
        """
        Extract clean text from a single madde HTML page.

        Args:
            html:              Raw HTML fragment from the Bedesten per-article endpoint.
            expected_madde_no: Article number from the tree — used only for a
                               consistency warning, not for extraction.

        Returns:
            Normalized article text, or None if nothing could be extracted.
        """
        if not html or not html.strip():
            return None

        soup = BeautifulSoup(html, "html.parser")
        paragraphs = self._extract_paragraphs(soup)

        if not paragraphs:
            # Last-resort fallback: dump all text.
            raw = soup.get_text(" ", strip=True)
            return normalize(raw) if raw else None

        return normalize("\n\n".join(paragraphs))

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _extract_paragraphs(self, soup: BeautifulSoup) -> list[str]:
        """
        Walk the top-level block elements in document order and collect their text.

        'Top-level' means the element's parent is the root document node, so
        we don't double-count headings that are nested inside a paragraph.
        """
        paragraphs: list[str] = []

        for elem in soup.children:
            if not isinstance(elem, Tag):
                continue

            if elem.name in _BLOCK_TAGS:
                text = self._elem_text(elem)
                if text:
                    paragraphs.append(text)

            elif elem.name in ("div", "section", "article", "table"):
                # Wrapper element — descend one level and collect blocks inside.
                for child in elem.children:
                    if isinstance(child, Tag) and child.name in _BLOCK_TAGS:
                        text = self._elem_text(child)
                        if text:
                            paragraphs.append(text)

        return paragraphs

    def _elem_text(self, elem: Tag) -> str:
        """
        Reconstruct readable text from a block element.

        Strategy: walk descendants; emit text runs as-is, inserting a single
        space between adjacent inline runs so words don't merge. Block children
        (rare but possible) are separated by newlines.
        """
        parts: list[str] = []
        for child in elem.children:
            if isinstance(child, NavigableString):
                t = str(child)
                if t.strip():
                    parts.append(t.strip())
            elif isinstance(child, Tag):
                if child.name in _BLOCK_TAGS:
                    # Nested block — treat as a sub-paragraph.
                    inner = child.get_text(" ", strip=True)
                    if inner:
                        parts.append("\n" + inner)
                else:
                    # Inline element (<b>, <span>, <i>, <a>, …)
                    inner = child.get_text(" ", strip=True)
                    if inner:
                        parts.append(inner)

        return " ".join(parts).replace(" \n", "\n").replace("\n ", "\n").strip()
