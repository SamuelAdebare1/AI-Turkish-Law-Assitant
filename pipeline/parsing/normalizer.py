"""
Turkish text normalization.

Handles encoding artifacts common in government websites:
- Windows-1252 / ISO-8859-9 mojibake
- Non-breaking and exotic Unicode whitespace
- PDF extraction hyphenation artifacts
- NFC normalization
"""

from __future__ import annotations

import re
import unicodedata

# Common mojibake mappings found in mevzuat HTML content (single-char keys only)
_MOJIBAKE = str.maketrans({
    "\u00fd": "ı",
    "\u00fe": "ş",
    "\u00f0": "ğ",
})

# Unicode whitespace variants to collapse to a single space
_EXOTIC_WHITESPACE = re.compile(
    r"[\u00a0\u1680\u2000-\u200b\u202f\u205f\u3000\ufeff]+"
)

# Multiple spaces/blank lines
_MULTI_SPACE = re.compile(r" {2,}")
_MULTI_NEWLINE = re.compile(r"\n{3,}")

# PDF hyphenation: word-\nnextword → wordnextword
_SOFT_HYPHEN = re.compile(r"(\w)-\n(\w)")


def normalize(text: str) -> str:
    """
    Full normalization pipeline. Safe to call multiple times (idempotent).
    """
    if not text:
        return ""

    # 1. Fix known mojibake
    text = text.translate(_MOJIBAKE)

    # 2. NFC canonical composition (required for Turkish dotted/dotless i)
    text = unicodedata.normalize("NFC", text)

    # 3. Collapse exotic whitespace
    text = _EXOTIC_WHITESPACE.sub(" ", text)

    # 4. Fix PDF hyphenation artifacts
    text = _SOFT_HYPHEN.sub(r"\1\2", text)

    # 5. Collapse multiple spaces (not newlines — preserve paragraph structure)
    text = _MULTI_SPACE.sub(" ", text)

    # 6. Collapse excessive blank lines
    text = _MULTI_NEWLINE.sub("\n\n", text)

    return text.strip()


def normalize_article_number(raw: str) -> str:
    """
    Normalize article number strings to a canonical form.
    'Madde 12' → '12', 'MADDE 12' → '12', 'Ek Madde 3' → 'Ek-3'
    """
    raw = raw.strip()

    ek_match = re.match(r"(?i)ek\s+madde\s+(\d+)", raw)
    if ek_match:
        return f"Ek-{ek_match.group(1)}"

    gecici_match = re.match(r"(?i)geçici\s+madde\s+(\d+)", raw)
    if gecici_match:
        return f"Geçici-{gecici_match.group(1)}"

    madde_match = re.match(r"(?i)(?:madde\s+)?(\d+)", raw)
    if madde_match:
        return madde_match.group(1)

    return raw
