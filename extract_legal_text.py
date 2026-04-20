#!/usr/bin/env python3
"""
Extract and process legal text from PDFs in the Legals folder.

Features:
- Extract raw text page by page using pdfplumber
- Strip table of contents and front matter using start-marker detection
- Split text by ARTICLE regex pattern into article-level chunks
- Filter out chunks shorter than 100 characters (TOC artifacts)
"""

import os
import re
import json
from pathlib import Path
import pdfplumber


def extract_text_from_pdf(pdf_path):
    """Extract raw text from PDF page by page."""
    pages_text = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if text:
                    pages_text.append({
                        "page": page_num,
                        "text": text
                    })
        return pages_text
    except Exception as e:
        print(f"Error extracting text from {pdf_path}: {e}")
        return []


def combine_pages(pages_text):
    """Combine page texts into a single document."""
    return "\n\n".join([p["text"] for p in pages_text])


def strip_front_matter(text):
    """Strip table of contents and front matter using start-marker detection."""
    # Common markers for the start of actual content
    markers = [
        r"^ARTICLE\s+1",
        r"^CHAPTER\s+1",
        r"^SECTION\s+1",
        r"^\d{1,3}\.\s+",  # Numbered sections
    ]
    
    for marker in markers:
        match = re.search(marker, text, re.MULTILINE | re.IGNORECASE)
        if match:
            return text[match.start():]
    
    # If no marker found, return original (might be front matter only)
    return text


def split_by_articles(text):
    """Split text by ARTICLE regex pattern into article-level chunks."""
    # Match ARTICLE patterns like "ARTICLE 1", "ARTICLE I", "ARTICLE 1.", etc.
    article_pattern = r"(?=^ARTICLE\s+[\dIVXiv]+\.?\s*$)"
    
    chunks = re.split(article_pattern, text, flags=re.MULTILINE | re.IGNORECASE)
    
    # Filter empty chunks and strip whitespace
    chunks = [chunk.strip() for chunk in chunks if chunk.strip()]
    
    return chunks


def filter_short_chunks(chunks, min_length=100):
    """Filter out chunks shorter than min_length characters (TOC artifacts)."""
    return [chunk for chunk in chunks if len(chunk) >= min_length]


def process_pdf_file(pdf_path):
    """Process a single PDF file through the entire pipeline."""
    filename = Path(pdf_path).stem
    print(f"\n{'='*60}")
    print(f"Processing: {filename}")
    print(f"{'='*60}")
    
    # Step 1: Extract text page by page
    print(f"[1/4] Extracting text ({pdf_path})...")
    pages_text = extract_text_from_pdf(pdf_path)
    print(f"      Extracted {len(pages_text)} pages")
    
    # Combine pages
    full_text = combine_pages(pages_text)
    print(f"      Total characters: {len(full_text)}")
    
    # Step 2: Strip front matter
    print("[2/4] Stripping front matter and table of contents...")
    cleaned_text = strip_front_matter(full_text)
    print(f"      Characters after stripping: {len(cleaned_text)}")
    print(f"      Removed {len(full_text) - len(cleaned_text)} characters")
    
    # Step 3: Split by ARTICLE pattern
    print("[3/4] Splitting by ARTICLE pattern...")
    chunks = split_by_articles(cleaned_text)
    print(f"      Found {len(chunks)} article chunks")
    
    # Step 4: Filter short chunks
    print("[4/4] Filtering out short chunks (<100 chars)...")
    filtered_chunks = filter_short_chunks(chunks, min_length=100)
    print(f"      Kept {len(filtered_chunks)} chunks after filtering")
    print(f"      Removed {len(chunks) - len(filtered_chunks)} short chunks")
    
    return {
        "filename": filename,
        "pdf_path": str(pdf_path),
        "pages_extracted": len(pages_text),
        "total_characters": len(full_text),
        "characters_after_stripping": len(cleaned_text),
        "articles_found": len(chunks),
        "articles_after_filter": len(filtered_chunks),
        "chunks": filtered_chunks
    }


def main():
    """Main function to process all PDFs in the Legals folder."""
    legals_dir = Path("Legals")
    
    if not legals_dir.exists():
        print(f"Error: {legals_dir} directory not found")
        return
    
    # Find all PDF files
    pdf_files = list(legals_dir.glob("*.pdf"))
    
    if not pdf_files:
        print(f"No PDF files found in {legals_dir}")
        return
    
    print(f"Found {len(pdf_files)} PDF file(s) to process")
    
    results = []
    for pdf_path in sorted(pdf_files):
        result = process_pdf_file(pdf_path)
        results.append(result)
    
    # Save results to JSON
    output_file = "extracted_legal_articles.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    for result in results:
        print(f"\n{result['filename']}:")
        print(f"  Pages extracted: {result['pages_extracted']}")
        print(f"  Articles found: {result['articles_found']}")
        print(f"  Articles after filtering: {result['articles_after_filter']}")
    
    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    main()
