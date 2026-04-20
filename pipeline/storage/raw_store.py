"""
Raw document storage — immutable, content-addressed, append-only.

Writes to local filesystem with a structure that mirrors the S3/MinIO layout
from the architecture design. Swap _write_bytes/_read_bytes/_exists for boto3
calls to move to S3 with zero changes to callers.

Layout:
    {base_dir}/
    └── {mevzuat_tur}/
        └── {year}/
            └── {month}/
                ├── {content_hash}.html      ← raw decoded HTML
                └── {content_hash}.meta.json ← metadata sidecar
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from pipeline.models.document import RawDocument

logger = logging.getLogger(__name__)


class RawStore:
    """
    Write-once storage for raw documents.
    Every document is keyed by its content hash — identical content is stored once.
    """

    def __init__(self, base_dir: str = "./raw_store"):
        self._base = Path(base_dir)
        self._base.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Object key derivation
    # ------------------------------------------------------------------

    def object_key(self, doc: RawDocument) -> str:
        dt = doc.scraped_at
        return (
            f"{doc.mevzuat_tur.value}/"
            f"{dt.year}/{dt.month:02d}/"
            f"{doc.content_hash}"
        )

    def _html_path(self, key: str) -> Path:
        return self._base / f"{key}.html"

    def _meta_path(self, key: str) -> Path:
        return self._base / f"{key}.meta.json"

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def exists(self, content_hash: str, mevzuat_tur_value: str, scraped_at: datetime) -> bool:
        """Check existence by hash before downloading content. Fast dedup path."""
        dt = scraped_at
        key = f"{mevzuat_tur_value}/{dt.year}/{dt.month:02d}/{content_hash}"
        return self._html_path(key).exists()

    def save(self, doc: RawDocument) -> str:
        """
        Persist raw document. Returns the object key.
        Idempotent — safe to call multiple times with the same document.
        """
        key = self.object_key(doc)
        html_path = self._html_path(key)
        meta_path = self._meta_path(key)

        if html_path.exists():
            logger.debug("Already stored: %s", key)
            return key

        html_path.parent.mkdir(parents=True, exist_ok=True)

        html_path.write_text(doc.raw_html, encoding="utf-8")

        meta = {
            "canonical_id":        doc.canonical_id,
            "mevzuat_id":          doc.mevzuat_id,
            "mevzuat_no":          doc.mevzuat_no,
            "mevzuat_adi":         doc.mevzuat_adi,
            "mevzuat_tur":         doc.mevzuat_tur.value,
            "document_type":       doc.document_type.value,
            "resmi_gazete_tarihi": doc.resmi_gazete_tarihi,
            "resmi_gazete_sayisi": doc.resmi_gazete_sayisi,
            "content_hash":        doc.content_hash,
            "scraped_at":          doc.scraped_at.isoformat(),
            "source":              doc.source,
            "object_key":          key,
        }
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        logger.debug("Stored: %s (%d bytes)", key, len(doc.raw_html))
        return key

    def load_html(self, object_key: str) -> Optional[str]:
        path = self._html_path(object_key)
        if not path.exists():
            return None
        return path.read_text(encoding="utf-8")

    def load_meta(self, object_key: str) -> Optional[dict]:
        path = self._meta_path(object_key)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def iter_keys(self, mevzuat_tur_value: Optional[str] = None) -> list[str]:
        """List all stored object keys, optionally filtered by type."""
        root = self._base / mevzuat_tur_value if mevzuat_tur_value else self._base
        if not root.exists():
            return []

        keys = []
        for html_file in root.rglob("*.html"):
            rel = html_file.relative_to(self._base)
            key = str(rel).removesuffix(".html")
            keys.append(key)
        return keys
