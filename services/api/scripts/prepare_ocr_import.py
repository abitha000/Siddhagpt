#!/usr/bin/env python3
"""Convert page_NNN.txt OCR output into the importer's JSON input.

This tool preserves raw OCR verbatim. It does not proofread or mark pages verified.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PAGE_PATTERN = re.compile(r"^page_(\d+)\.txt$", re.IGNORECASE)


def collect_pages(folder: Path, expected_pages: int | None = None) -> list[dict]:
    if not folder.is_dir():
        raise FileNotFoundError(f"OCR folder does not exist: {folder}")
    found: dict[int, Path] = {}
    for path in folder.iterdir():
        match = PAGE_PATTERN.match(path.name)
        if match:
            number = int(match.group(1))
            if number in found:
                raise ValueError(f"Duplicate OCR file for page {number}.")
            found[number] = path
    if not found:
        raise ValueError("No page_NNN.txt OCR files found.")
    if expected_pages is not None:
        missing = sorted(set(range(1, expected_pages + 1)) - set(found))
        if missing:
            preview = ", ".join(map(str, missing[:20]))
            raise ValueError(f"Missing {len(missing)} expected OCR pages: {preview}")
    pages = []
    for number, path in sorted(found.items()):
        text = path.read_text(encoding="utf-8-sig")
        if not text.strip():
            raise ValueError(f"Page {number} has empty OCR text; refusing incomplete import.")
        pages.append({
            "page_number": number,
            "ocr_text": text,
            "extraction_method": "tesseract-tam-eng",
        })
    return pages


def convert(
    folder: Path,
    output: Path,
    title: str,
    rights_status: str,
    expected_pages: int | None,
    author: str | None = None,
    publisher: str | None = None,
    edition: str | None = None,
) -> int:
    pages = collect_pages(folder, expected_pages)
    source = {
        "title": title,
        "source_type": "textbook",
        "language_code": "ta",
        "rights_status": rights_status,
        "rights_notes": "User-confirmed permission to digitise and use this source in SiddhaGPT.",
    }
    if author:
        source["author"] = author
    if publisher:
        source["publisher"] = publisher
    if edition:
        source["edition"] = edition
    payload = {"source": source, "version_label": "original", "pages": pages}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(pages)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ocr-dir", required=True, type=Path, help="Folder containing page_NNN.txt files.")
    parser.add_argument("--output", required=True, type=Path, help="Output JSON file for import_ocr_pages.py.")
    parser.add_argument("--title", required=True, help="Exact source title as printed on the book.")
    parser.add_argument("--rights-status", choices=("permission_granted", "licensed", "public_domain"), default="permission_granted")
    parser.add_argument("--expected-pages", type=int, default=222)
    parser.add_argument("--author")
    parser.add_argument("--publisher")
    parser.add_argument("--edition")
    args = parser.parse_args()
    try:
        count = convert(
            args.ocr_dir, args.output, args.title, args.rights_status,
            args.expected_pages, args.author, args.publisher, args.edition,
        )
    except (OSError, ValueError) as exc:
        print(f"Conversion stopped safely: {exc}", file=sys.stderr)
        return 1
    print(f"Prepared {count} page records: {args.output}")
    print("Raw OCR preserved. Every page remains pending human review after import.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
