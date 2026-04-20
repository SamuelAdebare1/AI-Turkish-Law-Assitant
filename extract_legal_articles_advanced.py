#!/usr/bin/env python3
"""
Advanced legal document extraction for English and Turkish constitutions.

English (en.pdf):
- Extract all 73 pages
- Drop pages 1-3 (cover+TOC) and 69-73 (index)
- Strip headers and annotation tags
- Extract Preamble as article #0
- Split main and provisional articles
- Expect ~177 main + ~21 provisional

Turkish (tr.pdf):
- Extract all 74 pages, keep 1-70 only
- Strip everything before BAŞLANGIÇ
- Strip footnotes and inline markers
- Extract Preamble as article #0
- Split main and provisional articles
- Expect ~177 main + ~21 provisional
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Tuple
import pdfplumber


# ============================================================================
# ENGLISH CONSTANTS & PATTERNS
# ============================================================================

# Pattern list for right-margin annotation tags to strip
EN_ANNOTATION_PATTERNS = [
    r"^[A-Z][a-z\s]+$",  # Single keyword tags like "Duty to work"
    r"^[A-Za-z\s/\-]+$",  # Tags with spaces, slashes, hyphens
]

EN_PAGE_HEADER = r"constituteproject\.org PDF generated:.*"
EN_PREAMBLE_START = r"^PREAMBLE"
EN_PREAMBLE_END = r"^PART"
EN_ARTICLE_MAIN = r"^ARTICLE\s+([\d\w]+)\s*$"
EN_ARTICLE_PROVISIONAL = r"^PROVISIONAL\s+ARTICLE\s+([\d\w]+)\s*$"

# ============================================================================
# TURKISH CONSTANTS & PATTERNS
# ============================================================================

TR_PREAMBLE_START = r"^BAŞLANGIÇ"
TR_PREAMBLE_END = r"^BİRİNCİ\s+KISIM"
TR_ARTICLE_MAIN = r"^Madde\s+(\d+)\s*[-–—]\s*"
TR_ARTICLE_PROVISIONAL = r"^Geçici\s+Madde\s+(\d+)\s*[-–—]\s*"
TR_FOOTNOTE_LINE = r"^\d+\s+\d+/\d+/\d+\s+.*"  # Lines like "6 3/10/2001 tarihli..."
TR_FOOTNOTE_MARKER = r"\(…\)\d+"  # Inline markers like "(…)7"


# ============================================================================
# ENGLISH EXTRACTION
# ============================================================================

def extract_en_pages(pdf_path: str) -> List[str]:
    """Extract pages 4-68 from English PDF (dropping 1-3 and 69-73)."""
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        # Pages are 0-indexed, so pages 4-68 are indices 3-67
        for page_num in range(3, 68):  # Inclusive range for pages 4-68
            page = pdf.pages[page_num]
            text = page.extract_text()
            if text:
                pages.append(text)
    return pages


def strip_en_headers_and_annotations(text: str) -> str:
    """Strip running headers and right-margin annotation tags from English text."""
    # Remove page headers
    lines = text.split("\n")
    cleaned_lines = []
    
    for line in lines:
        # Skip page header lines
        if re.search(EN_PAGE_HEADER, line):
            continue
        
        # Skip very short annotation-like tags ONLY if they're single words and NOT key document markers
        stripped = line.strip()
        key_markers = {"Preamble", "PART", "ARTICLE", "CHAPTER", "PROVISIONAL"}
        
        # Only strip if it's a short line AND doesn't contain key markers
        if len(stripped) < 50 and \
           re.match(r"^[A-Za-z\s\-/]+$", stripped) and \
           not any(marker in stripped for marker in key_markers) and \
           stripped and len(stripped.split()) <= 3:
            continue
        
        cleaned_lines.append(line)
    
    return "\n".join(cleaned_lines)


def extract_en_preamble(text: str) -> Tuple[str, str]:
    """Extract preamble from beginning to first PART/ARTICLE."""
    # Look for "Preamble" keyword (case-insensitive)
    preamble_match = re.search(r"^Preamble\s*$", text, re.MULTILINE | re.IGNORECASE)
    if not preamble_match:
        # Try alternative: content starting before first ARTICLE/PART
        preamble_match = re.search(r"^(Affirming|Determining|Recognizing)", text, re.MULTILINE)
        if not preamble_match:
            return "", text
        preamble_start = 0
    else:
        preamble_start = preamble_match.start()
    
    # Find first PART or ARTICLE that marks end of preamble
    end_match = re.search(r"^(PART|CHAPTER)\s+", text[preamble_start:], re.MULTILINE)
    if not end_match:
        return text[preamble_start:], ""
    
    preamble_end = preamble_start + end_match.start()
    preamble = text[preamble_start:preamble_end].strip()
    remaining = text[preamble_end:].strip()
    
    # Clean up preamble label if present
    preamble = re.sub(r"^Preamble\s+", "", preamble, flags=re.IGNORECASE).strip()
    
    return preamble, remaining


def normalize_en_article_headings(text: str) -> str:
    """Ensure ARTICLE headings are at line starts for robust splitting."""
    # Move inline uppercase ARTICLE headings onto their own line.
    text = re.sub(r"(?<=[^\n])\b(PROVISIONAL\s+ARTICLE\s+[\d\w]+)\b", r"\n\1", text)
    text = re.sub(r"(?<=[^\n])\b(ARTICLE\s+[\d\w]+)\b", r"\n\1", text)
    return text


def split_en_articles(text: str) -> Tuple[List[Dict], List[Dict]]:
    """Split main and provisional articles."""
    text = normalize_en_article_headings(text)
    main_articles = []
    provisional_articles = []
    
    # Split by PROVISIONAL ARTICLE first to separate them
    prov_pattern = r"(?=^PROVISIONAL\s+ARTICLE\s+[\d\w]+)"
    provisional_chunks = re.split(prov_pattern, text, flags=re.MULTILINE)
    remaining_text = provisional_chunks[0]
    
    if len(provisional_chunks) > 1:
        for chunk in provisional_chunks[1:]:
            match = re.match(EN_ARTICLE_PROVISIONAL, chunk, re.MULTILINE)
            if match:
                article_num = match.group(1)
                content = chunk.strip()
                provisional_articles.append({
                    "number": article_num,
                    "type": "provisional",
                    "content": content
                })
    
    # Split remaining by main ARTICLE pattern
    main_pattern = r"(?=^ARTICLE\s+[\d\w]+)"
    main_chunks = re.split(main_pattern, remaining_text, flags=re.MULTILINE)
    
    for chunk in main_chunks:
        if not chunk.strip():
            continue
        match = re.match(EN_ARTICLE_MAIN, chunk, re.MULTILINE)
        if match:
            article_num = match.group(1)
            content = chunk.strip()
            main_articles.append({
                "number": article_num,
                "type": "main",
                "content": content
            })
    
    return main_articles, provisional_articles


# ============================================================================
# TURKISH EXTRACTION
# ============================================================================

def extract_tr_pages(pdf_path: str) -> List[str]:
    """Extract pages 1-70 from Turkish PDF (indices 0-69)."""
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_num in range(0, min(70, len(pdf.pages))):
            page = pdf.pages[page_num]
            text = page.extract_text()
            if text:
                pages.append(text)
    return pages


def strip_tr_cover_block(text: str) -> str:
    """Remove everything before BAŞLANGIÇ."""
    match = re.search(TR_PREAMBLE_START, text, re.MULTILINE)
    if match:
        return text[match.start():]
    return text


def strip_tr_footnotes(text: str) -> str:
    """Strip footnote lines and inline markers."""
    lines = text.split("\n")
    cleaned_lines = []
    
    for line in lines:
        # Skip footnote lines (e.g., "6 3/10/2001 tarihli...")
        if re.match(TR_FOOTNOTE_LINE, line.strip()):
            continue
        
        # Remove inline footnote markers
        cleaned_line = re.sub(TR_FOOTNOTE_MARKER, "", line)
        cleaned_lines.append(cleaned_line)
    
    return "\n".join(cleaned_lines)


def extract_tr_preamble(text: str) -> Tuple[str, str]:
    """Extract preamble from BAŞLANGIÇ to BİRİNCİ KISIM."""
    preamble_match = re.search(TR_PREAMBLE_START, text, re.MULTILINE)
    if not preamble_match:
        return "", text
    
    preamble_start = preamble_match.start()
    
    # Find BİRİNCİ KISIM
    end_match = re.search(r"^BİRİNCİ\s+KISIM", text[preamble_start:], re.MULTILINE)
    if not end_match:
        return text[preamble_start:], ""
    
    preamble_end = preamble_start + end_match.start()
    preamble = text[preamble_start:preamble_end].strip()
    remaining = text[preamble_end:].strip()
    
    return preamble, remaining


def split_tr_articles(text: str) -> Tuple[List[Dict], List[Dict]]:
    """Split main and provisional articles."""
    main_articles = []
    provisional_articles = []
    
    # Split by Geçici Madde first, allowing different dash characters
    prov_pattern = r"(?=^Geçici\s+Madde\s+\d+\s*[-–—])"
    provisional_chunks = re.split(prov_pattern, text, flags=re.MULTILINE)
    remaining_text = provisional_chunks[0]
    
    if len(provisional_chunks) > 1:
        for chunk in provisional_chunks[1:]:
            match = re.match(TR_ARTICLE_PROVISIONAL, chunk, re.MULTILINE)
            if match:
                article_num = match.group(1)
                content = chunk.strip()
                provisional_articles.append({
                    "number": article_num,
                    "type": "provisional",
                    "content": content
                })
    
    # Split remaining by main Madde pattern, allowing different dash characters
    main_pattern = r"(?=^Madde\s+\d+\s*[-–—])"
    main_chunks = re.split(main_pattern, remaining_text, flags=re.MULTILINE)
    
    for chunk in main_chunks:
        if not chunk.strip():
            continue
        match = re.match(TR_ARTICLE_MAIN, chunk, re.MULTILINE)
        if match:
            article_num = match.group(1)
            content = chunk.strip()
            main_articles.append({
                "number": article_num,
                "type": "main",
                "content": content
            })
    
    return main_articles, provisional_articles


# ============================================================================
# DEDUPLICATION & VALIDATION
# ============================================================================

def deduplicate_articles(articles: List[Dict]) -> List[Dict]:
    """Remove duplicate articles, keeping the longest version."""
    seen = {}
    for article in articles:
        key = (article["type"], article["number"])
        if key not in seen or len(article["content"]) > len(seen[key]["content"]):
            seen[key] = article
    return list(seen.values())


def assert_article_sequence(articles: List[Dict]) -> None:
    """Assert no gap in main article numbering (1..max)."""
    numbers = sorted({int(a['number']) for a in articles if a['number'].isdigit()})
    if not numbers:
        return
    max_num = numbers[-1]
    missing = [n for n in range(1, max_num + 1) if n not in numbers]
    if missing:
        raise ValueError(f"Missing main article numbers in sequence: {missing}")


def validate_articles(main: List[Dict], provisional: List[Dict]) -> Dict:
    """Validate article counts and return statistics."""
    main_dedup = deduplicate_articles(main)
    prov_dedup = deduplicate_articles(provisional)

    assert_article_sequence(main_dedup)
    
    return {
        "main_count": len(main_dedup),
        "provisional_count": len(prov_dedup),
        "total_count": len(main_dedup) + len(prov_dedup),
        "main_articles": main_dedup,
        "provisional_articles": prov_dedup
    }


# ============================================================================
# MAIN PROCESSING
# ============================================================================

def process_english(pdf_path: str) -> Dict:
    """Process English constitution."""
    print("\n" + "="*70)
    print("PROCESSING ENGLISH CONSTITUTION")
    print("="*70)
    
    # Step 1: Extract pages 4-68
    print("[1/6] Extracting pages 4-68 (73 total, dropping 1-3, 69-73)...")
    pages = extract_en_pages(pdf_path)
    print(f"      Extracted {len(pages)} pages")
    full_text = "\n\n".join(pages)
    print(f"      Total characters: {len(full_text)}")
    
    # Step 2: Strip headers and annotations
    print("[2/6] Stripping headers and annotation tags...")
    cleaned = strip_en_headers_and_annotations(full_text)
    chars_removed = len(full_text) - len(cleaned)
    print(f"      Removed {chars_removed} characters")
    
    # Step 3: Extract preamble
    print("[3/6] Extracting preamble as article #0...")
    preamble, remaining = extract_en_preamble(cleaned)
    print(f"      Preamble: {len(preamble)} characters")
    print(f"      Remaining: {len(remaining)} characters")
    
    # Step 4: Split articles
    print("[4/6] Splitting main and provisional articles...")
    main_articles, provisional_articles = split_en_articles(remaining)
    print(f"      Found {len(main_articles)} main articles (before dedup)")
    print(f"      Found {len(provisional_articles)} provisional articles (before dedup)")
    
    # Step 5: Deduplicate and validate
    print("[5/6] Deduplicating and validating...")
    result = validate_articles(main_articles, provisional_articles)
    print(f"      Main articles (after dedup): {result['main_count']}")
    print(f"      Provisional articles (after dedup): {result['provisional_count']}")
    print(f"      Total articles: {result['total_count']}")
    
    # Store preamble as article 0
    all_articles = [{"number": "0", "type": "preamble", "content": preamble}]
    all_articles.extend(result["main_articles"])
    all_articles.extend(result["provisional_articles"])
    
    print("[6/6] Processing complete!")
    
    return {
        "language": "English",
        "source": "en.pdf",
        "pages_extracted": len(pages),
        "preamble_chars": len(preamble),
        "main_article_count": result["main_count"],
        "provisional_article_count": result["provisional_count"],
        "total_article_count": result["total_count"],
        "articles": all_articles
    }


def process_turkish(pdf_path: str) -> Dict:
    """Process Turkish constitution."""
    print("\n" + "="*70)
    print("PROCESSING TURKISH CONSTITUTION")
    print("="*70)
    
    # Step 1: Extract pages 1-70
    print("[1/6] Extracting pages 1-70 (74 total, discard 71-74)...")
    pages = extract_tr_pages(pdf_path)
    print(f"      Extracted {len(pages)} pages")
    full_text = "\n\n".join(pages)
    print(f"      Total characters: {len(full_text)}")
    
    # Step 2: Strip cover block (before BAŞLANGIÇ)
    print("[2/6] Removing cover block (before BAŞLANGIÇ)...")
    cleaned = strip_tr_cover_block(full_text)
    chars_removed = len(full_text) - len(cleaned)
    print(f"      Removed {chars_removed} characters")
    
    # Step 3: Strip footnotes
    print("[3/6] Stripping footnotes and inline markers...")
    cleaned = strip_tr_footnotes(cleaned)
    
    # Step 4: Extract preamble
    print("[4/6] Extracting preamble as article #0...")
    preamble, remaining = extract_tr_preamble(cleaned)
    print(f"      Preamble: {len(preamble)} characters")
    print(f"      Remaining: {len(remaining)} characters")
    
    # Step 5: Split articles
    print("[5/6] Splitting main and provisional articles...")
    main_articles, provisional_articles = split_tr_articles(remaining)
    print(f"      Found {len(main_articles)} main articles (before dedup)")
    print(f"      Found {len(provisional_articles)} provisional articles (before dedup)")
    
    # Step 6: Deduplicate and validate
    print("[6/6] Deduplicating and validating...")
    result = validate_articles(main_articles, provisional_articles)
    print(f"      Main articles (after dedup): {result['main_count']}")
    print(f"      Provisional articles (after dedup): {result['provisional_count']}")
    print(f"      Total articles: {result['total_count']}")
    
    # Store preamble as article 0
    all_articles = [{"number": "0", "type": "preamble", "content": preamble}]
    all_articles.extend(result["main_articles"])
    all_articles.extend(result["provisional_articles"])
    
    return {
        "language": "Turkish",
        "source": "tr.pdf",
        "pages_extracted": len(pages),
        "preamble_chars": len(preamble),
        "main_article_count": result["main_count"],
        "provisional_article_count": result["provisional_count"],
        "total_article_count": result["total_count"],
        "articles": all_articles
    }


def main():
    """Main function to process both constitutions."""
    legals_dir = Path("Legals")
    
    if not legals_dir.exists():
        print(f"Error: {legals_dir} directory not found")
        return
    
    en_pdf = legals_dir / "en.pdf"
    tr_pdf = legals_dir / "tr.pdf"
    
    results = []
    
    if en_pdf.exists():
        results.append(process_english(str(en_pdf)))
    else:
        print(f"Warning: {en_pdf} not found")
    
    if tr_pdf.exists():
        results.append(process_turkish(str(tr_pdf)))
    else:
        print(f"Warning: {tr_pdf} not found")
    
    # Save results
    output_file = "extracted_legal_articles_final.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    # Print summary
    print("\n" + "="*70)
    print("FINAL SUMMARY")
    print("="*70)
    for result in results:
        print(f"\n{result['language']} ({result['source']}):")
        print(f"  Pages extracted: {result['pages_extracted']}")
        print(f"  Preamble: {result['preamble_chars']} chars")
        print(f"  Main articles: {result['main_article_count']}")
        print(f"  Provisional articles: {result['provisional_article_count']}")
        print(f"  Total articles (incl. preamble): {result['total_article_count']}")
    
    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    main()
