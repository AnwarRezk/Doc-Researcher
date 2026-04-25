#!/usr/bin/env python3
"""
Fetch a URL and extract clean article text for doc-researcher.
"""

from __future__ import annotations

import re
import sys
from urllib.parse import urlparse

import requests
from readability import Document

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

REQUEST_TIMEOUT = 12
MAX_CHARS = 4000

BLOCKED_DOMAINS = {
    "twitter.com",
    "x.com",
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "reddit.com",
    "medium.com",
    "wsj.com",
    "ft.com",
    "bloomberg.com",
    "youtube.com",
    "youtu.be",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def domain_for(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def is_blocked(url: str) -> bool:
    domain = domain_for(url)
    return any(domain == blocked or domain.endswith(f".{blocked}") for blocked in BLOCKED_DOMAINS)


def clean_text(raw: str) -> str:
    """Strip residual markup and collapse whitespace."""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = re.sub(r"&(?:[a-zA-Z]+|#[0-9]+|#x[0-9a-fA-F]+);", " ", text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def fetch(url: str) -> dict:
    result = {"url": url, "title": "", "text": "", "error": None}

    if is_blocked(url):
        result["error"] = f"Skipped blocked domain: {domain_for(url)}"
        return result

    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT, headers=HEADERS)
        response.raise_for_status()
    except requests.exceptions.Timeout:
        result["error"] = f"Timeout fetching {url}"
        return result
    except requests.exceptions.RequestException as exc:
        result["error"] = f"Request failed: {exc}"
        return result

    content_type = response.headers.get("content-type", "").lower()
    if "text/html" not in content_type and "application/xhtml" not in content_type:
        result["error"] = f"Non-HTML content type: {content_type or 'unknown'}"
        return result

    try:
        doc = Document(response.text)
        result["title"] = clean_text(doc.title())
        body = clean_text(doc.summary())
    except Exception as exc:  # readability can fail on malformed pages
        result["error"] = f"Readability failed ({exc}); used raw text fallback"
        body = clean_text(response.text)

    result["text"] = body[:MAX_CHARS]
    if len(body) > MAX_CHARS:
        result["text"] += "\n[truncated]"

    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: fetch_extract.py <url>", file=sys.stderr)
        sys.exit(1)

    fetched = fetch(sys.argv[1])
    print(f"Title: {fetched['title']}")
    print(f"Error: {fetched['error']}")
    print(f"Text ({len(fetched['text'])} chars):")
    print(fetched["text"][:500])
