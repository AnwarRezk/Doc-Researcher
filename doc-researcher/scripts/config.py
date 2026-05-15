#!/usr/bin/env python3
"""
Shared configuration and logging helpers for doc-researcher scripts.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
CACHE_PATH = Path.home() / ".doc-researcher-last.json"
RENDER_OUTPUT_PATH = Path.home() / "doc-researcher-report.html"

OFFICIAL_DOC_HINTS = (
    "docs.",
    "learn.",
    "developer.",
    "dev.",
    "reference.",
    "api.",
)

HIGH_SIGNAL_DOMAINS = {
    "github.com",
    "martinfowler.com",
    "learn.microsoft.com",
    "docs.microsoft.com",
    "developer.mozilla.org",
    "docs.python.org",
    "nodejs.org",
    "react.dev",
    "nextjs.org",
    "kubernetes.io",
    "docs.aws.amazon.com",
    "cloud.google.com",
}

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

FETCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

RESET = "\033[0m"
COLORS = {
    "info": "\033[36m",
    "success": "\033[32m",
    "warn": "\033[33m",
    "error": "\033[31m",
    "accent": "\033[35m",
    "dim": "\033[90m",
    "label": "\033[35m",
    "ok": "\033[32m",
}
_DOTENV_LOADED = False


@dataclass(frozen=True)
class RuntimeConfig:
    max_search_results: int
    max_sources: int
    max_per_domain: int
    min_result_score: int
    min_source_chars: int
    max_tokens_out: int
    request_timeout: int
    max_chars: int
    synthesis_provider: str
    openai_model: str
    ollama_model: str
    openai_base_url: str | None
    ollama_base_url: str
    color_enabled: bool


def configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def get_runtime_config() -> RuntimeConfig:
    default_openai = "gpt-5-mini"
    default_ollama = "llama3.1:8b"

    return RuntimeConfig(
        max_search_results=env_int("DOC_RESEARCHER_MAX_SEARCH_RESULTS", 8),
        max_sources=env_int("DOC_RESEARCHER_MAX_SOURCES", 6),
        max_per_domain=env_int("DOC_RESEARCHER_MAX_PER_DOMAIN", 2),
        min_result_score=env_int("DOC_RESEARCHER_MIN_RESULT_SCORE", 1),
        min_source_chars=env_int("DOC_RESEARCHER_MIN_SOURCE_CHARS", 200),
        max_tokens_out=env_int("DOC_RESEARCHER_MAX_TOKENS_OUT", 1500),
        request_timeout=env_int("DOC_RESEARCHER_TIMEOUT", 12),
        max_chars=env_int("DOC_RESEARCHER_MAX_CHARS_PER_SOURCE", 4000),
        synthesis_provider=os.environ.get("DOC_RESEARCHER_PROVIDER", "auto").strip().lower(),
        openai_model=os.environ.get(
            "DOC_RESEARCHER_OPENAI_MODEL",
            os.environ.get("DOC_RESEARCHER_MODEL", default_openai),
        ),
        ollama_model=os.environ.get(
            "DOC_RESEARCHER_OLLAMA_MODEL",
            os.environ.get("DOC_RESEARCHER_MODEL", default_ollama),
        ),
        openai_base_url=os.environ.get("OPENAI_BASE_URL"),
        ollama_base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        color_enabled=sys.stderr.isatty() and os.environ.get("NO_COLOR") is None,
    )


def colorize(text: str, tone: str, enabled: bool | None = None) -> str:
    use_color = get_runtime_config().color_enabled if enabled is None else enabled
    if not use_color:
        return text
    return f"{COLORS[tone]}{text}{RESET}"


def log(message: str, tone: str = "info") -> None:
    enabled = get_runtime_config().color_enabled
    prefix = colorize("[doc-researcher]", "accent", enabled)
    print(f"{prefix} {colorize(message, tone, enabled)}", file=sys.stderr)


def load_dotenv() -> None:
    global _DOTENV_LOADED
    if _DOTENV_LOADED:
        return

    candidates = [
        Path.cwd() / ".env",
        SKILL_DIR / ".env",
        SKILL_DIR.parent / ".env",
    ]
    for env_path in candidates:
        if not env_path.exists():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, value = line.split("=", 1)
                name = name.strip()
                if not name or name in os.environ:
                    continue
                value = value.strip().strip('"').strip("'")
                os.environ[name] = value
            log(f"Loaded environment from {env_path}", "success")
            _DOTENV_LOADED = True
            return
        except Exception as exc:
            log(f"Failed to load {env_path}: {exc}", "warn")
    _DOTENV_LOADED = True
