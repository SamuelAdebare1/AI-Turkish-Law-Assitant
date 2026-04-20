"""
Legal-aware chunker.

Chunking rules (from architecture design):
- PRIMARY UNIT: article-level. One article = one chunk.
- If article > MAX_TOKENS: split at paragraph boundaries with overlap.
- MINIMUM SIZE: articles < MIN_TOKENS merged into previous chunk.
- BREADCRUMB PREFIX: every chunk prefixed with law name + article number
  so retrieval works even without metadata filters.
- OVERLAP: 150 tokens of trailing context carried into next fragment.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Iterator

from pipeline.models.document import Chunk, ChunkType, ParsedDocument

logger = logging.getLogger(__name__)

MAX_TOKENS = 1200       # hard split threshold (article-level)
MIN_TOKENS = 50         # below this, merge into preceding chunk
OVERLAP_TOKENS = 150    # tokens of context carried into next fragment


def _approx_tokens(text: str) -> int:
    """
    Approximation: 1 token ≈ 4 characters for Turkish.
    Replace with a real tokenizer (tiktoken, transformers) if precision matters.
    """
    return max(1, len(text) // 4)


def _split_paragraphs(text: str) -> list[str]:
    """Split on double newlines, preserving non-empty paragraphs."""
    return [p.strip() for p in text.split("\n\n") if p.strip()]


class LegalChunker:
    """
    Stateless chunker. Produces Chunk objects ready for embedding.
    """

    def chunk(self, doc: ParsedDocument) -> list[Chunk]:
        chunks: list[Chunk] = []
        now = datetime.now(timezone.utc)
        idx = 0

        # Preamble chunk (if present and long enough)
        if doc.preamble and _approx_tokens(doc.preamble) >= MIN_TOKENS:
            text = self._breadcrumb(doc, None, None) + "\n" + doc.preamble
            chunks.append(self._make_chunk(doc, text, ChunkType.PREAMBLE, idx, None, None, None, now))
            idx += 1

        # Article chunks
        pending_merge: list[str] = []
        pending_article_num: str | None = None

        for article in doc.articles:
            prefix = self._breadcrumb(doc, article.article_number, article.article_title)
            article_text = prefix + "\n" + article.article_text
            token_count = _approx_tokens(article_text)

            if token_count < MIN_TOKENS:
                # Too short — queue for merge with next article
                pending_merge.append(article_text)
                if pending_article_num is None:
                    pending_article_num = article.article_number
                continue

            # Flush any pending merge into this article
            if pending_merge:
                article_text = "\n\n".join(pending_merge) + "\n\n" + article_text
                pending_merge = []
                pending_article_num = None

            if token_count <= MAX_TOKENS:
                chunks.append(self._make_chunk(
                    doc, article_text, ChunkType.ARTICLE, idx,
                    article.article_number, article.article_title, article.madde_id, now,
                ))
                idx += 1
            else:
                # Article exceeds limit — split at paragraph boundaries
                for fragment in self._split_article(doc, article_text, article, now):
                    fragment = fragment._replace(chunk_index=idx) if hasattr(fragment, '_replace') else fragment
                    # Rebuild with correct index
                    chunks.append(Chunk(
                        chunk_id=Chunk.make_id(doc.canonical_id, idx),
                        document_canonical_id=fragment.document_canonical_id,
                        mevzuat_id=fragment.mevzuat_id,
                        mevzuat_no=fragment.mevzuat_no,
                        mevzuat_adi=fragment.mevzuat_adi,
                        document_type=fragment.document_type,
                        mevzuat_tur=fragment.mevzuat_tur,
                        chunk_type=fragment.chunk_type,
                        chunk_index=idx,
                        article_number=fragment.article_number,
                        article_title=fragment.article_title,
                        madde_id=fragment.madde_id,
                        chunk_text=fragment.chunk_text,
                        token_count=fragment.token_count,
                        content_hash=fragment.content_hash,
                        resmi_gazete_tarihi=fragment.resmi_gazete_tarihi,
                        resmi_gazete_sayisi=fragment.resmi_gazete_sayisi,
                        is_current=fragment.is_current,
                        chunked_at=fragment.chunked_at,
                    ))
                    idx += 1

        # Flush any leftover merge queue
        if pending_merge:
            text = "\n\n".join(pending_merge)
            chunks.append(self._make_chunk(
                doc, text, ChunkType.ARTICLE, idx,
                pending_article_num, None, None, now,
            ))

        logger.debug(
            "[%s] %s → %d chunks from %d articles",
            doc.mevzuat_no, doc.mevzuat_adi[:40], len(chunks), len(doc.articles),
        )
        return chunks

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _breadcrumb(
        self,
        doc: ParsedDocument,
        article_num: str | None,
        article_title: str | None,
    ) -> str:
        """
        Builds the context prefix embedded in every chunk text.
        Example: "Kişisel Verilerin Korunması Kanunu (KANUN No. 6698) — Madde 12: Veri güvenliğine ilişkin yükümlülükler"
        """
        base = f"{doc.mevzuat_adi} ({doc.mevzuat_tur.value} No. {doc.mevzuat_no})"
        if article_num:
            base += f" — Madde {article_num}"
        if article_title:
            base += f": {article_title}"
        return base

    def _make_chunk(
        self,
        doc: ParsedDocument,
        text: str,
        chunk_type: ChunkType,
        idx: int,
        article_number: str | None,
        article_title: str | None,
        madde_id: str | None,
        now: datetime,
    ) -> Chunk:
        import hashlib
        return Chunk(
            chunk_id=Chunk.make_id(doc.canonical_id, idx),
            document_canonical_id=doc.canonical_id,
            mevzuat_id=doc.mevzuat_id,
            mevzuat_no=doc.mevzuat_no,
            mevzuat_adi=doc.mevzuat_adi,
            document_type=doc.document_type,
            mevzuat_tur=doc.mevzuat_tur,
            chunk_type=chunk_type,
            chunk_index=idx,
            article_number=article_number,
            article_title=article_title,
            madde_id=madde_id,
            chunk_text=text,
            token_count=_approx_tokens(text),
            content_hash=hashlib.sha256(text.encode()).hexdigest(),
            resmi_gazete_tarihi=doc.resmi_gazete_tarihi,
            resmi_gazete_sayisi=doc.resmi_gazete_sayisi,
            is_current=True,
            chunked_at=now,
        )

    def _split_article(
        self,
        doc: ParsedDocument,
        article_text: str,
        article,
        now: datetime,
    ) -> list[Chunk]:
        """Split a long article into overlapping paragraph-boundary fragments."""
        paragraphs = _split_paragraphs(article_text)
        fragments: list[Chunk] = []
        current: list[str] = []
        current_tokens = 0
        overlap_buffer: list[str] = []

        def flush(frag_idx: int) -> Chunk:
            text = "\n\n".join(current)
            return self._make_chunk(
                doc, text, ChunkType.ARTICLE_FRAGMENT, frag_idx,
                article.article_number, article.article_title, article.madde_id, now,
            )

        for para in paragraphs:
            para_tokens = _approx_tokens(para)

            if current_tokens + para_tokens > MAX_TOKENS and current:
                fragments.append(flush(len(fragments)))
                # Carry overlap into the next fragment
                overlap = []
                overlap_t = 0
                for p in reversed(current):
                    if overlap_t + _approx_tokens(p) > OVERLAP_TOKENS:
                        break
                    overlap.insert(0, p)
                    overlap_t += _approx_tokens(p)
                current = overlap
                current_tokens = overlap_t

            current.append(para)
            current_tokens += para_tokens

        if current:
            fragments.append(flush(len(fragments)))

        return fragments
