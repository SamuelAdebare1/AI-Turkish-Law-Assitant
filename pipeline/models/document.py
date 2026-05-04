"""
Canonical Pydantic models for all legal documents in the pipeline.
These are the schemas every downstream component (parser, chunker, embedder) works with.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid5, NAMESPACE_URL

from pydantic import BaseModel, Field, computed_field


class DocumentType(str, Enum):
    LAW = "LAW"
    PRESIDENTIAL_DECREE = "PRESIDENTIAL_DECREE"
    REGULATION = "REGULATION"
    CONSTITUTION = "CONSTITUTION"
    ANAYASA_MAHKEMESI = "ANAYASA_MAHKEMESI"
    YARGITAY = "YARGITAY"
    DANISTAY = "DANISTAY"


class MevzuatTur(str, Enum):
    # Bedesten API legislation types
    KANUN = "KANUN"
    CB_KARARNAME = "CB_KARARNAME"
    YONETMELIK = "YONETMELIK"
    CB_YONETMELIK = "CB_YONETMELIK"
    KKY = "KKY"
    UY = "UY"
    # Court decision types — fetched from court portals, not Bedesten
    ANAYASA_MAHKEMESI = "ANAYASA_MAHKEMESI"
    YARGITAY = "YARGITAY"
    DANISTAY = "DANISTAY"


MEVZUAT_TUR_TO_DOC_TYPE: dict[MevzuatTur, DocumentType] = {
    MevzuatTur.KANUN: DocumentType.LAW,
    MevzuatTur.CB_KARARNAME: DocumentType.PRESIDENTIAL_DECREE,
    MevzuatTur.YONETMELIK: DocumentType.REGULATION,
    MevzuatTur.CB_YONETMELIK: DocumentType.REGULATION,
    MevzuatTur.KKY: DocumentType.REGULATION,
    MevzuatTur.UY: DocumentType.REGULATION,
    MevzuatTur.ANAYASA_MAHKEMESI: DocumentType.ANAYASA_MAHKEMESI,
    MevzuatTur.YARGITAY: DocumentType.YARGITAY,
    MevzuatTur.DANISTAY: DocumentType.DANISTAY,
}

CONSTITUTION_MEVZUAT_NO = "2709"


# ---------------------------------------------------------------------------
# Raw ingestion record (what the crawler emits before parsing)
# ---------------------------------------------------------------------------

class RawDocument(BaseModel):
    """Immutable record written to raw storage. Never modified after creation."""

    mevzuat_id: str
    mevzuat_no: str
    mevzuat_adi: str
    mevzuat_tur: MevzuatTur
    mevzuat_tertip: Optional[str] = None
    gerekce_id: Optional[str] = None
    resmi_gazete_tarihi: Optional[str] = None
    resmi_gazete_sayisi: Optional[str] = None

    # The raw base64-decoded HTML from bedesten
    raw_html: str
    content_hash: str  # sha256(raw_html.encode())

    scraped_at: datetime
    source: str = "bedesten.adalet.gov.tr"

    @computed_field
    @property
    def document_type(self) -> DocumentType:
        if self.mevzuat_no == CONSTITUTION_MEVZUAT_NO:
            return DocumentType.CONSTITUTION
        return MEVZUAT_TUR_TO_DOC_TYPE.get(self.mevzuat_tur, DocumentType.LAW)

    @computed_field
    @property
    def canonical_id(self) -> str:
        """Stable UUID derived from source + mevzuat_id. Survives re-ingestion."""
        return str(uuid5(NAMESPACE_URL, f"bedesten:{self.mevzuat_id}"))

    @staticmethod
    def compute_hash(html: str) -> str:
        return hashlib.sha256(html.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Article tree node (from /mevzuatMaddeTree)
# ---------------------------------------------------------------------------

class MaddeNode(BaseModel):
    madde_id: Optional[str] = None
    madde_no: Optional[str] = None
    madde_baslik: Optional[str] = None
    gerekce_id: Optional[str] = None
    children: list[MaddeNode] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Parsed canonical document
# ---------------------------------------------------------------------------

class ParsedArticle(BaseModel):
    article_number: str
    article_title: Optional[str] = None
    article_text: str
    madde_id: Optional[str] = None
    text_hash: str

    @staticmethod
    def compute_hash(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ParsedDocument(BaseModel):
    """Canonical representation after HTML parsing. Input to the chunker."""

    canonical_id: str
    mevzuat_id: str
    mevzuat_no: str
    mevzuat_adi: str
    document_type: DocumentType
    mevzuat_tur: MevzuatTur
    resmi_gazete_tarihi: Optional[str] = None
    resmi_gazete_sayisi: Optional[str] = None
    preamble: Optional[str] = None
    articles: list[ParsedArticle] = Field(default_factory=list)
    raw_object_key: str
    content_hash: str
    parsed_at: datetime
    parser_version: str = "1.0.0"
    parse_confidence: float = 1.0
    parse_warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Chunk (output of chunker, input to embedder)
# ---------------------------------------------------------------------------

class ChunkType(str, Enum):
    PREAMBLE = "PREAMBLE"
    ARTICLE = "ARTICLE"
    ARTICLE_FRAGMENT = "ARTICLE_FRAGMENT"


class Chunk(BaseModel):
    """
    A single retrievable unit. Embeds all metadata inline so the
    application runtime needs zero joins to serve a citation.
    """

    chunk_id: str
    document_canonical_id: str
    mevzuat_id: str
    mevzuat_no: str
    mevzuat_adi: str
    document_type: DocumentType
    mevzuat_tur: MevzuatTur

    chunk_type: ChunkType
    chunk_index: int
    article_number: Optional[str] = None
    article_title: Optional[str] = None
    madde_id: Optional[str] = None

    # Text with breadcrumb prefix for retrieval quality
    chunk_text: str
    token_count: int
    content_hash: str

    resmi_gazete_tarihi: Optional[str] = None
    resmi_gazete_sayisi: Optional[str] = None
    is_current: bool = True

    chunked_at: datetime

    @staticmethod
    def make_id(canonical_id: str, chunk_index: int) -> str:
        return str(uuid5(NAMESPACE_URL, f"{canonical_id}:chunk:{chunk_index}"))
