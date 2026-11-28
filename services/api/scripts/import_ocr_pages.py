#!/usr/bin/env python3
"""Resumable uploader for page-wise OCR JSON into an owner-operated SiddhaGPT API.

Input JSON shape:
{
  "source": {"title": "...", "source_type": "textbook", "rights_status": "permission_granted"},
  "version_label": "original",
  "pages": [{"page_number": 1, "ocr_text": "...", "extraction_method": "tesseract-tam-eng"}]
}
The original PDF is hashed locally; it is never uploaded by this script.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx

BATCH_SIZE = 20


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def request_json(client: httpx.Client, method: str, url: str, **kwargs: Any) -> dict:
    response = client.request(method, url, **kwargs)
    response.raise_for_status()
    return response.json()


def upload(pdf_path: Path, pages_path: Path, api_url: str, checkpoint_path: Path, admin_api_key: str) -> int:
    if not pdf_path.is_file() or not pages_path.is_file():
        raise FileNotFoundError("Both the original PDF and OCR JSON file must exist.")
    payload = json.loads(pages_path.read_text(encoding="utf-8"))
    source = payload["source"]
    pages = sorted(payload["pages"], key=lambda item: item["page_number"])
    if not pages:
        raise ValueError("The OCR JSON contains no pages.")
    numbers = [page["page_number"] for page in pages]
    if len(numbers) != len(set(numbers)) or numbers[0] < 1:
        raise ValueError("Page numbers must be unique positive integers.")
    if any(not page.get("ocr_text", "").strip() for page in pages):
        raise ValueError("Every page must contain non-empty OCR text.")
    if source.get("rights_status", "unknown") not in {
        "public_domain", "licensed", "permission_granted", "restricted", "unknown"
    }:
        raise ValueError("Invalid rights_status.")
    base = api_url.rstrip("/")
    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8")) if checkpoint_path.exists() else {}
    file_hash = sha256_file(pdf_path)

    with httpx.Client(timeout=60.0, headers={"x-admin-api-key": admin_api_key}) as client:
        if checkpoint.get("file_sha256") != file_hash:
            checkpoint = {"file_sha256": file_hash, "last_page_number": 0}
        if not checkpoint.get("source_id"):
            registered = request_json(client, "POST", f"{base}/v1/knowledge/sources", json=source)
            checkpoint["source_id"] = registered["source_id"]
            checkpoint_path.write_text(json.dumps(checkpoint, indent=2), encoding="utf-8")
        if not checkpoint.get("source_version_id"):
            version = request_json(
                client, "POST",
                f"{base}/v1/knowledge/sources/{checkpoint['source_id']}/versions",
                json={
                    "version_label": payload.get("version_label", "original"),
                    "file_sha256": file_hash,
                    "page_count": len(pages),
                },
            )
            checkpoint["source_version_id"] = version["source_version_id"]
            checkpoint_path.write_text(json.dumps(checkpoint, indent=2), encoding="utf-8")

        remaining = [page for page in pages if page["page_number"] > checkpoint.get("last_page_number", 0)]
        for offset in range(0, len(remaining), BATCH_SIZE):
            batch = remaining[offset : offset + BATCH_SIZE]
            result = request_json(
                client, "POST",
                f"{base}/v1/knowledge/versions/{checkpoint['source_version_id']}/pages/ocr",
                json={"pages": batch},
            )
            if result.get("saved") != len(batch):
                raise RuntimeError("API did not confirm every page in the batch.")
            checkpoint["last_page_number"] = batch[-1]["page_number"]
            checkpoint_path.write_text(json.dumps(checkpoint, indent=2), encoding="utf-8")
            print(f"Saved pages through {checkpoint['last_page_number']} / {len(pages)}")
    return len(pages)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path, help="Original PDF; used only to calculate SHA-256.")
    parser.add_argument("--pages-json", required=True, type=Path, help="UTF-8 JSON containing page OCR text.")
    parser.add_argument("--api-url", required=True, help="Your deployed API base URL.")
    parser.add_argument("--admin-key-env", default="ADMIN_API_KEY", help="Environment variable holding the corpus admin key; never pass the key as a CLI argument.")
    parser.add_argument("--checkpoint", type=Path, help="Checkpoint file; defaults beside the pages JSON.")
    args = parser.parse_args()
    checkpoint = args.checkpoint or args.pages_json.with_suffix(".checkpoint.json")
    try:
        admin_key = os.environ.get(args.admin_key_env, "")
        if not admin_key:
            raise ValueError(f"Set {args.admin_key_env} in the environment; the admin key is never read from a command-line argument.")
        total = upload(args.pdf, args.pages_json, args.api_url, checkpoint, admin_key)
    except (OSError, KeyError, ValueError, httpx.HTTPError, RuntimeError) as exc:
        print(f"Import stopped safely: {exc}", file=sys.stderr)
        return 1
    print(f"Import complete: {total} OCR pages registered for human review.")
    print(f"Checkpoint: {checkpoint}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
