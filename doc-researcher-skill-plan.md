# Deep Doc Researcher — Claude Code Skill: Full Implementation Plan

**Status**: Agent-ready. Every section is complete and executable in order.

**Core idea**: This skill is a research sub-agent. When the main Claude Code agent
encounters a question that needs external knowledge — a methodology, a framework,
an unfamiliar library, an architectural pattern — it invokes this skill with a query
string. The skill searches the web, fetches and extracts clean text from the top
sources, synthesizes everything through a focused LLM call, and returns structured
markdown back to the main agent's context. The main agent then uses that synthesized
knowledge to answer, plan, or scaffold code.

The user never sees the raw pipeline. They ask a question; the main agent answers
it with richer, more current knowledge than it had before.

---

## 1. What Makes This Different

A standard web search returns a list of links. This skill returns synthesized
intelligence — a structured summary distilled from multiple sources, shaped around
the exact query, ready for the main agent to reason with.

| Standard flow         | This skill                              |
|-----------------------|-----------------------------------------|
| Agent googles query   | Skill fetches 6 sources in parallel     |
| Agent reads snippets  | Skill extracts full article text        |
| Agent guesses answer  | Skill synthesizes through LLM call      |
| Agent replies         | Main agent replies with grounded context |

Use cases (trigger examples):
- "How do I implement the BMAD method in my codebase?"
- "What is the recommended way to structure a Claude Code project?"
- "How does the strangler fig pattern work for .NET migrations?"
- "What are the best practices for EF Core performance in 2025?"
- "How does LangGraph differ from LangChain agents?"

---

## 2. Architecture and Data Flow

```
User query
    │
    ▼
Main Claude Code agent
    │  (skill triggers via description match)
    ▼
SKILL.md instructions
    │  runs: python3 research.py "<query>"
    ▼
research.py                           ← orchestrator
    │
    ├── search phase
    │     duckduckgo_search library
    │     returns top 6 URLs
    │     filters: removes paywalls, PDFs, social media
    │
    ├── fetch + extract phase  (sequential, fault-tolerant)
    │     for each URL:
    │       requests.get(url)
    │       readability.Document(html) → clean article text
    │       truncate to MAX_CHARS_PER_SOURCE (4000 chars)
    │
    ├── synthesis phase
    │     builds prompt:
    │       system: "You are a technical research synthesizer..."
    │       user:   "<query>\n\nSOURCE 1: ...\nSOURCE 2: ..."
    │     calls Anthropic API (claude-sonnet-4-20250514)
    │     max_tokens: 1500
    │
    └── stdout: structured markdown summary
            │
            ▼
        main agent reads it as context
            │
            ▼
        main agent answers / plans / scaffolds
```

**Why the output goes to stdout, not a file:**
The main agent reads subprocess stdout directly into its context window. No
intermediate files, no browser, no extra step. The summary becomes part of the
agent's working memory for that conversation turn.

---

## 3. Prerequisites

```bash
# Python 3.10+ required (for duckduckgo_search v8+)
python3 --version

# Install all dependencies
pip3 install \
  duckduckgo_search \
  requests \
  readability-lxml \
  anthropic \
  --break-system-packages

# Verify
python3 -c "
from duckduckgo_search import DDGS
from readability import Document
import anthropic
print('All dependencies OK')
"

# Ensure ANTHROPIC_API_KEY is set
# Claude Code already exports this — verify with:
echo $ANTHROPIC_API_KEY
```

---

## 4. Directory Structure

```
~/.claude/skills/
└── doc-researcher/
    ├── SKILL.md              ← entry point, YAML frontmatter + agent instructions
    ├── SYNTHESIS_PROMPT.md   ← the LLM synthesis prompt (loaded on demand)
    └── scripts/
        ├── research.py       ← orchestrator: search → fetch → synthesize → stdout
        └── fetch_extract.py  ← helper: URL → clean text using readability-lxml
```

Create directories:

```bash
mkdir -p ~/.claude/skills/doc-researcher/scripts
```

---

## 5. File: `SKILL.md`

**Path**: `~/.claude/skills/doc-researcher/SKILL.md`

```markdown
---
name: doc-researcher
description: >
  Research any technical topic by fetching, extracting, and synthesizing
  real documentation and articles from the web, then return a structured
  summary back to the agent as working context. Use this skill whenever
  the user asks HOW to implement a method, pattern, framework, or library
  that you are uncertain about or that may have updated since your training.
  Also trigger when the user mentions an unfamiliar acronym, tool, or
  technique, or when they ask "what is the best way to X", "how does Y
  work", or "what are the best practices for Z". This skill improves any
  answer that would benefit from current, sourced information rather than
  recalled training data alone.
allowed-tools: Bash(python3 *)
---

# Deep Doc Researcher

Research a technical query across multiple live sources and synthesize a
structured summary for use as agent context.

## When to invoke

Invoke this skill BEFORE answering when:
- The user asks about a named methodology, pattern, or framework you are
  not fully certain about (e.g. BMAD method, strangler fig, CQRS variants)
- The user asks for best practices on a technology that changes frequently
  (e.g. EF Core performance, Next.js 15 routing, Python async patterns)
- The user mentions a tool or library you don't have deep training data on
- Any question where "I'm not sure if this is current" applies

Do NOT invoke when:
- The question is about general concepts you know deeply (e.g. "what is a
  hash map", "explain async/await")
- The user is asking you to generate code from a clear spec — research
  first only if the spec mentions unfamiliar methods or libraries

## How to invoke

Run the research script with the user's query (or a sharpened version of it)
as the single argument. Wrap multi-word queries in quotes:

```bash
python3 ~/.claude/skills/doc-researcher/scripts/research.py "BMAD method implementation in monorepo codebase"
```

The script prints a structured markdown summary to stdout. Read it, then use
it as grounding context when formulating your answer.

## After reading the summary

1. Use the summary's "Key concepts", "Implementation steps", and
   "Code patterns" sections directly in your answer.
2. Cite sources at the bottom of your reply using the "Sources consulted"
   section from the summary.
3. Do not parrot the summary verbatim — synthesize it with your own
   knowledge to give a complete, coherent answer.
4. If the summary contains a "Gaps / not found" section, acknowledge the
   limitation to the user.

## Reading the synthesis prompt

For the exact system prompt used in the LLM synthesis call, see
SYNTHESIS_PROMPT.md in this skill's directory. Read it only if you need
to debug or modify the synthesis behaviour.
```

---

## 6. File: `SYNTHESIS_PROMPT.md`

**Path**: `~/.claude/skills/doc-researcher/SYNTHESIS_PROMPT.md`

This file contains the system prompt used in the Claude API synthesis call.
It is loaded on demand — the agent reads it only when debugging. The
research.py script reads it at runtime so you can edit the prompt without
touching Python code.

```markdown
# Synthesis system prompt

You are a technical research synthesizer. You receive a query and the
extracted text from multiple web sources. Your job is to produce a
structured, accurate, and actionable summary that a software engineer
or AI agent can immediately use.

## Output format

Always respond in this exact structure (markdown):

### Summary
2–3 sentence plain-language overview of what the query is about, based
only on the sources provided.

### Key concepts
Bullet list of the most important concepts, terms, or components.
One line each. No padding.

### Implementation steps
Numbered list. Concrete, ordered steps a developer would follow.
If steps vary by use case, break into sub-sections.

### Code patterns
Any code snippets, pseudo-code, or configuration examples found in
the sources. Preserve code exactly as found. If none exist, omit
this section entirely.

### Caveats and tradeoffs
Honest notes about when the approach does NOT apply, known pitfalls,
version-specific behaviour, or conflicting advice between sources.

### Gaps / not found
If the sources did not adequately cover the query, say so explicitly.
List what was missing. This prevents the agent from over-relying on
incomplete research.

### Sources consulted
Numbered list of source titles and URLs from the provided context.

## Rules

- Ground every claim in the provided source text. Do not add knowledge
  from your training that isn't supported by the sources.
- If two sources contradict each other, note both positions in
  "Caveats and tradeoffs" — do not silently pick one.
- Keep total length under 800 words. Concise beats comprehensive here.
- Use plain language. Avoid preamble. Start with "### Summary" immediately.
```

---

## 7. File: `scripts/fetch_extract.py`

**Path**: `~/.claude/skills/doc-researcher/scripts/fetch_extract.py`

Helper module imported by research.py. Fetches a URL and extracts clean
article text using readability-lxml (the same algorithm used by Firefox
Reader Mode and Safari Reader).

```python
#!/usr/bin/env python3
"""
fetch_extract.py — Deep Doc Researcher Skill
Fetches a URL and returns clean article text.
Imported as a module by research.py.
"""

import re
import sys
from urllib.parse import urlparse

import requests
from readability import Document

REQUEST_TIMEOUT = 12
MAX_CHARS = 4000

# Domains to skip — paywalls, login walls, noise
BLOCKED_DOMAINS = {
    "twitter.com", "x.com", "facebook.com", "instagram.com",
    "linkedin.com", "reddit.com",       # often requires login or JS
    "medium.com",                        # paywall after a few reads
    "wsj.com", "ft.com", "bloomberg.com",# hard paywalls
    "youtube.com", "youtu.be",           # video, no text
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def is_blocked(url: str) -> bool:
    domain = urlparse(url).netloc.lstrip("www.")
    return any(blocked in domain for blocked in BLOCKED_DOMAINS)


def clean_text(raw: str) -> str:
    """Strip residual HTML tags and collapse whitespace."""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = re.sub(r"&[a-zA-Z]+;", " ", text)   # HTML entities
    text = re.sub(r"\s{2,}", "\n", text)
    return text.strip()


def fetch(url: str) -> dict:
    """
    Fetch and extract clean text from a URL.

    Returns:
        {
            "url": str,
            "title": str,
            "text": str,       ← clean article text, max MAX_CHARS chars
            "error": str|None  ← None on success
        }
    """
    result = {"url": url, "title": "", "text": "", "error": None}

    if is_blocked(url):
        result["error"] = f"Skipped (blocked domain): {url}"
        return result

    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers=HEADERS)
        resp.raise_for_status()
    except requests.exceptions.Timeout:
        result["error"] = f"Timeout fetching {url}"
        return result
    except requests.exceptions.RequestException as e:
        result["error"] = f"Request failed: {e}"
        return result

    content_type = resp.headers.get("content-type", "")
    if "text/html" not in content_type and "application/xhtml" not in content_type:
        result["error"] = f"Non-HTML content type: {content_type}"
        return result

    try:
        doc = Document(resp.content)
        result["title"] = clean_text(doc.title())
        body = clean_text(doc.summary())
    except Exception as e:
        # Fallback: plain requests + basic strip if readability fails
        result["error"] = f"Readability failed ({e}), using raw text"
        body = clean_text(resp.text)

    # Trim to budget
    result["text"] = body[:MAX_CHARS]
    if len(body) > MAX_CHARS:
        result["text"] += "\n[truncated]"

    return result


if __name__ == "__main__":
    # Quick standalone test
    if len(sys.argv) < 2:
        print("Usage: fetch_extract.py <url>")
        sys.exit(1)
    r = fetch(sys.argv[1])
    print(f"Title: {r['title']}")
    print(f"Error: {r['error']}")
    print(f"Text ({len(r['text'])} chars):\n{r['text'][:500]}...")
```

---

## 8. File: `scripts/research.py`

**Path**: `~/.claude/skills/doc-researcher/scripts/research.py`

The orchestrator. Searches DDG, fetches sources, builds the synthesis prompt,
calls the Anthropic API, prints the structured markdown summary to stdout, and
writes a sidecar cache file for the optional visual renderer. All diagnostic
output goes to stderr. This is the complete final file — write it as-is.

```python
#!/usr/bin/env python3
"""
research.py — Deep Doc Researcher Skill
Orchestrates: search → fetch → synthesize → stdout + cache

Usage:
    python3 research.py "<query>"

Output:
    Structured markdown summary printed to stdout.
    Cache written to ~/.doc-researcher-last.json for optional visual render.
    Diagnostic messages printed to stderr.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

# ── dependency guard ────────────────────────────────────────────────────────
try:
    from duckduckgo_search import DDGS
    import anthropic
except ImportError as e:
    print(f"[doc-researcher] Missing dependency: {e}", file=sys.stderr)
    print(
        "[doc-researcher] Run: pip3 install duckduckgo_search anthropic "
        "readability-lxml requests --break-system-packages",
        file=sys.stderr,
    )
    sys.exit(1)

# fetch_extract.py lives next to this file
sys.path.insert(0, str(Path(__file__).parent))
from fetch_extract import fetch  # noqa: E402

# ── config ───────────────────────────────────────────────────────────────────
MAX_SEARCH_RESULTS = 8    # DDG results to retrieve
MAX_SOURCES        = 6    # sources to actually fetch (after filtering)
MAX_TOKENS_OUT     = 1500 # synthesis response budget
SYNTHESIS_MODEL    = "claude-sonnet-4-20250514"

SKILL_DIR  = Path(__file__).parent.parent          # ~/.claude/skills/doc-researcher/
CACHE_PATH = Path.home() / ".doc-researcher-last.json"


# ── search ───────────────────────────────────────────────────────────────────
def search(query: str) -> list[dict]:
    """Return top search results from DuckDuckGo."""
    print(f"[doc-researcher] Searching: {query!r}", file=sys.stderr)
    try:
        with DDGS() as ddgs:
            results = list(
                ddgs.text(query, max_results=MAX_SEARCH_RESULTS, safesearch="off")
            )
        print(f"[doc-researcher] Got {len(results)} search results", file=sys.stderr)
        return results
    except Exception as e:
        print(f"[doc-researcher] Search failed: {e}", file=sys.stderr)
        return []


# ── fetch all sources ────────────────────────────────────────────────────────
def fetch_sources(search_results: list[dict]) -> list[dict]:
    """Fetch and extract text from search result URLs."""
    good = []
    for r in search_results:
        if len(good) >= MAX_SOURCES:
            break
        url = r.get("href") or r.get("url", "")
        if not url:
            continue
        print(f"[doc-researcher] Fetching: {url}", file=sys.stderr)
        result = fetch(url)
        result["snippet"] = r.get("body", "")   # carry DDG snippet into cache
        if result["error"] and not result["text"]:
            print(f"[doc-researcher] Skip — {result['error']}", file=sys.stderr)
            continue
        if len(result["text"]) < 200:
            print(f"[doc-researcher] Skip — too short ({len(result['text'])} chars)", file=sys.stderr)
            continue
        good.append(result)
        print(f"[doc-researcher] OK — {len(result['text'])} chars from {url}", file=sys.stderr)

    print(f"[doc-researcher] Fetched {len(good)} usable sources", file=sys.stderr)
    return good


# ── load synthesis system prompt ─────────────────────────────────────────────
def load_system_prompt() -> str:
    prompt_path = SKILL_DIR / "SYNTHESIS_PROMPT.md"
    if prompt_path.exists():
        raw = prompt_path.read_text(encoding="utf-8")
        # Strip the markdown heading wrapper — keep only the content below
        lines = raw.splitlines()
        start = 0
        for i, line in enumerate(lines):
            if line.startswith("# ") or line.startswith("## "):
                continue
            if line.strip():
                start = i
                break
        return "\n".join(lines[start:]).strip()
    # Fallback inline prompt
    return (
        "You are a technical research synthesizer. Given a query and extracted "
        "source text, return a concise structured markdown summary with sections: "
        "Summary, Key concepts, Implementation steps, Code patterns (if any), "
        "Caveats and tradeoffs, Gaps / not found, Sources consulted. "
        "Ground every claim in the provided sources. Keep total under 800 words."
    )


# ── build user message ────────────────────────────────────────────────────────
def build_user_message(query: str, sources: list[dict]) -> str:
    parts = [f"RESEARCH QUERY: {query}\n"]
    for i, src in enumerate(sources, 1):
        title = src.get("title") or src["url"]
        parts.append(f"\n---\nSOURCE {i}: {title}\nURL: {src['url']}\n\n{src['text']}")
    return "\n".join(parts)


# ── LLM synthesis ─────────────────────────────────────────────────────────────
def synthesize(query: str, sources: list[dict]) -> str:
    """Call Anthropic API to synthesize sources into structured markdown."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return (
            "**[doc-researcher error]** ANTHROPIC_API_KEY not set. "
            "Claude Code should export this automatically. "
            "Try restarting your Claude Code session."
        )

    client = anthropic.Anthropic(api_key=api_key)
    system_prompt = load_system_prompt()
    user_message  = build_user_message(query, sources)

    print(
        f"[doc-researcher] Calling {SYNTHESIS_MODEL} with "
        f"{len(user_message)} chars of source material...",
        file=sys.stderr,
    )

    try:
        message = client.messages.create(
            model=SYNTHESIS_MODEL,
            max_tokens=MAX_TOKENS_OUT,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )
        result = message.content[0].text
        print(
            f"[doc-researcher] Synthesis complete — "
            f"{len(result)} chars, {message.usage.output_tokens} tokens used",
            file=sys.stderr,
        )
        return result
    except anthropic.APIError as e:
        return f"**[doc-researcher error]** Anthropic API error: {e}"


# ── cache for optional visual render ─────────────────────────────────────────
def save_cache(query: str, summary: str, sources: list[dict]) -> None:
    """Write research results to cache file for optional visual render."""
    cache = {
        "query":     query,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary":   summary,
        "sources": [
            {
                "title":          s.get("title") or s["url"],
                "url":            s["url"],
                "domain":         urlparse(s["url"]).netloc.lstrip("www."),
                "text_excerpt":   s.get("text", "")[:600].strip(),
                "search_snippet": s.get("snippet", ""),
            }
            for s in sources
        ],
    }
    try:
        CACHE_PATH.write_text(
            json.dumps(cache, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"[doc-researcher] Cache saved to {CACHE_PATH}", file=sys.stderr)
    except Exception as e:
        print(f"[doc-researcher] Cache write failed (non-fatal): {e}", file=sys.stderr)


# ── main ──────────────────────────────────────────────────────────────────────
def main():
    if len(sys.argv) < 2:
        print(
            "Usage: research.py \"<query>\"\n"
            'Example: research.py "BMAD method implementation codebase"',
            file=sys.stderr,
        )
        sys.exit(1)

    query = sys.argv[1].strip()
    if not query:
        print("[doc-researcher] Empty query.", file=sys.stderr)
        sys.exit(1)

    # 1. Search
    search_results = search(query)
    if not search_results:
        print(
            f"### Summary\nNo search results found for: {query}\n\n"
            "### Gaps / not found\nDDG search returned no results. "
            "Check your internet connection or try a different query.",
        )
        sys.exit(0)

    # 2. Fetch
    sources = fetch_sources(search_results)
    if not sources:
        print(
            f"### Summary\nSearch returned results but no sources could be fetched "
            f"for: {query}\n\n### Gaps / not found\nAll URLs were blocked, "
            "behind paywalls, or returned errors.",
        )
        sys.exit(0)

    # 3. Synthesize
    summary = synthesize(query, sources)

    # 4. Save cache for optional visual render
    save_cache(query, summary, sources)

    # 5. Output to stdout — main agent reads this
    print(summary)


if __name__ == "__main__":
    main()
```

---

## 9. Installation Steps

```bash
# 1. Confirm files are in place
ls -la ~/.claude/skills/doc-researcher/
ls -la ~/.claude/skills/doc-researcher/scripts/

# Expected:
#   SKILL.md  SYNTHESIS_PROMPT.md  scripts/
#   scripts/fetch_extract.py  scripts/research.py

# 2. Make scripts executable
chmod +x ~/.claude/skills/doc-researcher/scripts/research.py
chmod +x ~/.claude/skills/doc-researcher/scripts/fetch_extract.py

# 3. Smoke-test the fetcher
python3 ~/.claude/skills/doc-researcher/scripts/fetch_extract.py \
  "https://martinfowler.com/articles/strangler-fig.html"

# Expected: Title, text length, first 500 chars of clean article text

# 4. Smoke-test the full pipeline
python3 ~/.claude/skills/doc-researcher/scripts/research.py \
  "strangler fig pattern migration .NET"

# Expected:
#   Stderr: search/fetch/synthesis progress messages
#   Stdout: structured markdown summary with all 7 sections

# 5. Restart Claude Code
claude   # fresh session loads the new skill
```

---

## 10. Verification

After restarting, confirm the skill is registered:

```
/skills
# Should show: doc-researcher — Research any technical topic...
```

Then test with a live query — trigger the skill directly:

```
/doc-researcher "EF Core AsNoTracking best practices 2025"
```

Or let it trigger automatically with a natural question:

```
How do I implement the BMAD method in a monorepo?
```

The agent should:
1. Recognise it needs current information
2. Invoke the skill silently
3. Read the synthesized summary
4. Answer the question citing the sources

---

## 11. Trigger Phrase Reference

The skill's `description` field in SKILL.md is the only triggering mechanism —
Claude Code matches it semantically, not by keyword. The current description
covers these patterns:

| User says                                        | Triggers? |
|--------------------------------------------------|-----------|
| "How do I implement X?"                          | Yes       |
| "What is the best way to do Y?"                  | Yes       |
| "What are best practices for Z in 2025?"         | Yes       |
| "How does [unfamiliar tool] work?"               | Yes       |
| "What is [known concept like 'a for loop']?"     | No        |
| "Write me a function to sort a list"             | No        |
| "What is BMAD?"                                  | Yes       |
| "How does EF Core AsNoTracking work?"            | Yes       |

To widen or narrow triggering, edit the `description` field in SKILL.md.
A/B test phrasings using the `skill-creator` skill's description optimizer.

---

## 12. Tuning the Skill

### Change the number of sources

In `research.py`:
```python
MAX_SEARCH_RESULTS = 8   # how many DDG results to retrieve
MAX_SOURCES        = 6   # how many to actually fetch (after filtering)
```
More sources → richer synthesis, slower response. Recommended: 4–6.

### Change the text budget per source

In `fetch_extract.py`:
```python
MAX_CHARS = 4000  # characters per source before truncation
```
At ~4 chars/token, 4000 chars ≈ 1000 tokens. 6 sources × 4000 = 24000 chars
of raw material going into the synthesis prompt. Adjust for cost/quality
tradeoff.

### Change the synthesis model

In `research.py`:
```python
SYNTHESIS_MODEL = "claude-sonnet-4-20250514"   # default — fast, cheap, accurate
# SYNTHESIS_MODEL = "claude-opus-4-20250514"   # slower, more expensive, better reasoning
# SYNTHESIS_MODEL = "claude-haiku-4-5-20251001" # fastest, cheapest, lower quality
```

### Modify synthesis output format

Edit `SYNTHESIS_PROMPT.md` directly — no Python required. research.py reads
this file at runtime. The format section controls the exact sections and
structure returned to the main agent.

### Add blocked domains

In `fetch_extract.py`:
```python
BLOCKED_DOMAINS = {
    "twitter.com", "x.com", ...
    "your-problematic-domain.com",   # add here
}
```

---

## 13. Sharing the Skill

**As a file:**
```bash
cd ~/.claude/skills
zip -r doc-researcher.skill doc-researcher/
# Share doc-researcher.skill
# Recipient: unzip into ~/.claude/skills/ and restart Claude Code
```

**As a project-scoped skill (committed to repo):**
```bash
cp -r ~/.claude/skills/doc-researcher ./your-project/.claude/skills/doc-researcher
git add .claude/skills/doc-researcher
git commit -m "feat: add doc-researcher skill for grounded technical research"
```

Project teammates get the skill automatically when they clone and open
Claude Code in the project directory.

---

## 14. Troubleshooting

| Symptom                              | Cause                              | Fix                                                     |
|--------------------------------------|------------------------------------|---------------------------------------------------------|
| `ModuleNotFoundError: duckduckgo_search` | Dependency missing              | `pip3 install duckduckgo_search --break-system-packages` |
| DDG returns 0 results                | Rate-limited or bot detection      | Wait 60s and retry; avoid running >3 searches/min       |
| All sources blocked                  | Every URL hit a blocked domain     | Normal — DDG will return different URLs on retry        |
| `ANTHROPIC_API_KEY not set`          | Env var missing                    | Restart `claude` — it exports the key at startup        |
| Synthesis returns nonsense           | Source text was garbage (JS-heavy) | Increase `MAX_SOURCES` so more good sources compensate  |
| Skill never triggers automatically   | Description doesn't match phrasing | Edit `description` in SKILL.md to add the exact phrase  |
| Skill triggers too often             | Description too broad              | Narrow the "Also trigger when" clauses in description   |
| `readability` import fails           | lxml missing                       | `pip3 install readability-lxml lxml --break-system-packages` |

---

## 15. Design Decisions

**Why stdout → main agent rather than browser or file?**
The skill's output is context, not a deliverable. It flows back into the main
agent's reasoning loop. Writing to a file would require the agent to read the
file as an extra step; opening a browser would take the output out of the
agent's context entirely. stdout is the cleanest pipe.

**Why readability-lxml over BeautifulSoup alone?**
`readability-lxml` implements the same content-extraction algorithm as Firefox
Reader Mode and Safari Reader. It identifies the "main article" region of an
HTML page by scoring text density, discarding navbars, footers, ads, and
sidebars. BeautifulSoup alone would return all of that noise. For documentation
pages and technical articles, readability extraction gives 5–10× cleaner input
to the synthesis prompt.

**Why DuckDuckGo over a paid search API?**
Zero configuration — no API key, no account, no quota. For a Claude Code skill
that developers drop in and immediately use, adding a signup step creates
friction. The `duckduckgo_search` library is production-stable (v8.x, MIT,
actively maintained as of 2025). For teams wanting enterprise-grade reliability,
swap in SerpAPI or Brave Search by replacing the `search()` function with an
API call — the rest of the pipeline is unchanged.

**Why a separate SYNTHESIS_PROMPT.md?**
Prompt engineering is an iterative process. By externalising the system prompt
to a markdown file, anyone can tune the synthesis output format, verbosity, or
structure without touching Python code. The file is also readable by the main
agent if it wants to inspect or modify the synthesis behaviour.

**Why sequential fetching instead of parallel (threading/asyncio)?**
Simplicity and safety. Parallel fetching would be faster but risks hitting DDG
or target sites' bot detection. Sequential fetching with a 12s timeout per
source caps the worst-case wait at ~72 seconds for 6 sources, which is
acceptable for a research call that runs once per question. If speed is a
priority, replace `fetch_sources()` with a `concurrent.futures.ThreadPoolExecutor`
(pool size 3) — the rest of the pipeline doesn't change.

---

# Addendum: Visual Source Explorer

**Added after initial plan.** This addendum extends the skill with an optional
HTML page that displays the synthesized summary alongside the original scraped
sources. It is purely additive — the existing markdown pipeline is untouched.

---

## 16. How the Addition Works

`research.py` will be modified to write a sidecar cache file alongside its
existing stdout output. A new `render.py` script reads that cache and generates
a self-contained HTML page. The main agent opens it only when the user explicitly
asks to see the sources.

```
research.py  ──────► stdout: structured markdown    (existing, unchanged)
             │
             └──────► ~/.doc-researcher-last.json    (NEW: sidecar cache)
                              │
                              ▼
                       render.py  ──────► ~/doc-researcher.html
                                                │
                                                └──► webbrowser.open()
```

The cache JSON shape:

```json
{
  "query":     "BMAD method implementation monorepo",
  "timestamp": "2025-08-12T14:32:00+00:00",
  "summary":   "### Summary\n...",
  "sources": [
    {
      "title":          "BMAD Method — Official Guide",
      "url":            "https://example.com/bmad",
      "domain":         "example.com",
      "text_excerpt":   "First 600 chars of clean extracted text...",
      "search_snippet": "Short DDG result snippet..."
    }
  ]
}
```

---

## 17. Updated Directory Structure

```
~/.claude/skills/
└── doc-researcher/
    ├── SKILL.md              ← updated with render trigger instructions
    ├── SYNTHESIS_PROMPT.md   ← unchanged
    └── scripts/
        ├── research.py       ← complete final version (section 8)
        ├── fetch_extract.py  ← unchanged
        └── render.py         ← NEW: reads cache, generates HTML, opens browser
```

---

## 18. Note: `research.py` cache additions (already in section 8)

The complete `research.py` in section 8 already includes all cache writing
logic. No separate patch step is needed. For reference, the additions that
enable the visual renderer are:

- `datetime`, `timezone`, `urlparse` in top-level imports
- `CACHE_PATH = Path.home() / ".doc-researcher-last.json"` in config
- `save_cache()` function (writes `~/.doc-researcher-last.json`)
- `save_cache(query, summary, sources)` called in `main()` before `print(summary)`
- `result["snippet"] = r.get("body", "")` in `fetch_sources()` to carry the
  DDG result snippet into the cache for display in source cards

Write section 8 as-is. No modifications required.

---

## 19. New File: `scripts/render.py`

**Path**: `~/.claude/skills/doc-researcher/scripts/render.py`

Reads the cache JSON, generates a two-panel HTML page (synthesis left,
source cards right), and opens it in the browser. The page is fully
self-contained — no external dependencies, works offline.

Design: dark editorial aesthetic. Left column holds the synthesized summary
rendered as clean HTML (markdown headings, lists, code blocks converted).
Right column holds source cards — domain badge, title as a link, short
text excerpt, and a "Read source →" button.

```python
#!/usr/bin/env python3
"""
render.py — Deep Doc Researcher Skill
Reads ~/.doc-researcher-last.json and opens a visual research page in the browser.

Usage:
    python3 render.py
"""

import json
import re
import sys
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

CACHE_PATH  = Path.home() / ".doc-researcher-last.json"
OUTPUT_PATH = Path.home() / "doc-researcher.html"


# ── markdown → html (minimal, handles the SYNTHESIS_PROMPT.md output format) ──
def md_to_html(text: str) -> str:
    """
    Convert the structured markdown that the synthesis prompt produces into HTML.
    Handles: ### headings, ## headings, bullet lists, numbered lists,
    inline code, fenced code blocks, bold, and paragraphs.
    """
    lines   = text.splitlines()
    out     = []
    in_ul   = False
    in_ol   = False
    in_code = False
    code_buf: list[str] = []

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def inline(s: str) -> str:
        # bold
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        # inline code
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        return s

    for raw in lines:
        line = raw.rstrip()

        # fenced code block toggle
        if line.startswith("```"):
            if not in_code:
                close_lists()
                in_code = True
                lang = line[3:].strip()
                code_buf = []
                out.append(f'<pre><code class="lang-{lang}">' if lang else "<pre><code>")
            else:
                in_code = False
                out.append(html_escape("\n".join(code_buf)))
                out.append("</code></pre>")
            continue

        if in_code:
            code_buf.append(raw)
            continue

        # headings
        if line.startswith("### "):
            close_lists()
            out.append(f"<h3>{inline(line[4:])}</h3>")
            continue
        if line.startswith("## "):
            close_lists()
            out.append(f"<h2>{inline(line[3:])}</h2>")
            continue
        if line.startswith("# "):
            close_lists()
            out.append(f"<h1>{inline(line[2:])}</h1>")
            continue

        # unordered list item
        if re.match(r"^[-*] ", line):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline(line[2:])}</li>")
            continue

        # ordered list item
        if re.match(r"^\d+\. ", line):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            content = re.sub(r"^\d+\. ", "", line)
            out.append(f"<li>{inline(content)}</li>")
            continue

        # blank line → close lists or paragraph break
        if not line.strip():
            close_lists()
            out.append("<br>")
            continue

        # regular paragraph line
        close_lists()
        out.append(f"<p>{inline(line)}</p>")

    close_lists()
    return "\n".join(out)


def html_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ── domain → accent colour ────────────────────────────────────────────────────
DOMAIN_COLORS = {
    "martinfowler.com":       ("#C8FF00", "#141A00"),
    "docs.microsoft.com":     ("#00B4F0", "#001A22"),
    "learn.microsoft.com":    ("#00B4F0", "#001A22"),
    "github.com":             ("#E0E0E0", "#111111"),
    "stackoverflow.com":      ("#F48024", "#1C0C00"),
    "dev.to":                 ("#FFFFFF", "#0D0D0D"),
    "medium.com":             ("#FFFFFF", "#0D0D0D"),
    "refactoring.guru":       ("#FFC857", "#1A1200"),
    "roadmap.sh":             ("#FF6B6B", "#1A0000"),
}
DEFAULT_COLOR = ("#A78BFA", "#0F0A1E")


def domain_color(domain: str) -> tuple[str, str]:
    for key, val in DOMAIN_COLORS.items():
        if key in domain:
            return val
    return DEFAULT_COLOR


# ── source card ────────────────────────────────────────────────────────────────
def source_card(src: dict, index: int) -> str:
    title   = html_escape(src.get("title", "Untitled"))
    url     = src.get("url", "#")
    domain  = src.get("domain", "unknown")
    excerpt = html_escape(src.get("text_excerpt", ""))
    fg, bg  = domain_color(domain)

    return f"""
    <article class="src-card" style="animation-delay:{index * 0.07:.2f}s">
      <div class="src-meta">
        <span class="src-badge" style="background:{bg};color:{fg};border:1px solid {fg}28">
          {html_escape(domain)}
        </span>
        <span class="src-num">#{index + 1}</span>
      </div>
      <h3 class="src-title">
        <a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a>
      </h3>
      <p class="src-excerpt">{excerpt}</p>
      <a class="src-link" href="{url}" target="_blank" rel="noopener noreferrer">
        Read source →
      </a>
    </article>"""


# ── full HTML page ─────────────────────────────────────────────────────────────
def build_html(cache: dict) -> str:
    query     = html_escape(cache.get("query", "Research"))
    raw_ts    = cache.get("timestamp", "")
    sources   = cache.get("sources", [])
    summary   = cache.get("summary", "")

    try:
        dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
        ts = dt.strftime("%B %d, %Y at %H:%M UTC")
    except Exception:
        ts = raw_ts

    summary_html  = md_to_html(summary)
    source_cards  = "\n".join(source_card(s, i) for i, s in enumerate(sources))
    source_count  = len(sources)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Research: {query}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=DM+Mono:wght@400;500&family=DM+Sans:wght@300;400;500&display=swap" rel="stylesheet">
<style>
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}

:root{{
  --bg:       #0b0c0e;
  --surface:  #111316;
  --surface2: #181a1e;
  --border:   #252830;
  --text:     #dde1ea;
  --muted:    #636878;
  --accent:   #a78bfa;
  --serif:    'Instrument Serif', Georgia, serif;
  --sans:     'DM Sans', system-ui, sans-serif;
  --mono:     'DM Mono', 'Fira Code', monospace;
  --r:        10px;
}}

@media(prefers-color-scheme:light){{
  :root{{
    --bg:#f5f4f0;--surface:#ffffff;--surface2:#eeecea;
    --border:#d8d5cf;--text:#1a1916;--muted:#8a8780;--accent:#6d28d9;
  }}
}}

body{{
  background:var(--bg);color:var(--text);
  font-family:var(--sans);font-size:15px;line-height:1.7;
  min-height:100vh;
}}

/* ── header ── */
.hdr{{
  border-bottom:1px solid var(--border);
  padding:20px 40px;
  display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;
}}
.hdr-label{{
  font-family:var(--mono);font-size:11px;color:var(--accent);
  letter-spacing:.1em;text-transform:uppercase;
}}
.hdr-query{{
  font-family:var(--serif);font-size:22px;font-style:italic;
  color:var(--text);flex:1;min-width:200px;
}}
.hdr-meta{{font-size:12px;color:var(--muted);white-space:nowrap;}}

/* ── two-column layout ── */
.layout{{
  display:grid;
  grid-template-columns:1fr 380px;
  gap:0;
  min-height:calc(100vh - 72px);
}}
@media(max-width:900px){{
  .layout{{grid-template-columns:1fr;}}
  .sources-col{{border-left:none;border-top:1px solid var(--border);}}
}}

/* ── synthesis column ── */
.synthesis-col{{
  padding:40px 48px;
  overflow-y:auto;
}}

/* rendered markdown styles */
.synthesis-body h1{{font-family:var(--serif);font-size:26px;font-weight:400;
  font-style:italic;margin:32px 0 14px;color:var(--text);}}
.synthesis-body h2{{font-family:var(--serif);font-size:21px;font-weight:400;
  font-style:italic;margin:28px 0 10px;color:var(--text);}}
.synthesis-body h3{{
  font-family:var(--sans);font-size:13px;font-weight:500;
  letter-spacing:.08em;text-transform:uppercase;color:var(--accent);
  margin:28px 0 10px;padding-bottom:6px;
  border-bottom:1px solid var(--border);
}}
.synthesis-body p{{margin-bottom:14px;color:var(--text);}}
.synthesis-body ul,.synthesis-body ol{{
  margin:0 0 14px 20px;color:var(--text);
}}
.synthesis-body li{{margin-bottom:6px;}}
.synthesis-body code{{
  font-family:var(--mono);font-size:13px;
  background:var(--surface2);color:var(--accent);
  padding:2px 6px;border-radius:4px;
}}
.synthesis-body pre{{
  background:var(--surface2);border:1px solid var(--border);
  border-radius:var(--r);padding:20px;margin:16px 0;
  overflow-x:auto;
}}
.synthesis-body pre code{{
  background:none;color:var(--text);padding:0;
  font-size:13px;line-height:1.6;
}}
.synthesis-body strong{{font-weight:500;color:var(--text);}}
.synthesis-body br{{display:block;margin:4px 0;content:'';}}

/* ── sources column ── */
.sources-col{{
  border-left:1px solid var(--border);
  background:var(--surface);
  padding:24px 20px;
  overflow-y:auto;
}}
.sources-hdr{{
  font-family:var(--mono);font-size:11px;letter-spacing:.1em;
  text-transform:uppercase;color:var(--muted);
  margin-bottom:18px;display:flex;align-items:center;gap:10px;
}}
.sources-count{{
  background:var(--surface2);border:1px solid var(--border);
  color:var(--text);font-size:11px;padding:2px 8px;border-radius:20px;
}}

@keyframes slidein{{
  from{{opacity:0;transform:translateY(10px)}}
  to{{opacity:1;transform:translateY(0)}}
}}

.src-card{{
  background:var(--bg);
  border:1px solid var(--border);
  border-radius:var(--r);
  padding:16px;
  margin-bottom:12px;
  display:flex;flex-direction:column;gap:8px;
  animation:slidein .3s ease both;
  transition:border-color .15s;
}}
.src-card:hover{{border-color:var(--accent);}}

.src-meta{{display:flex;align-items:center;gap:8px;}}
.src-badge{{
  font-family:var(--mono);font-size:10px;font-weight:500;
  padding:3px 8px;border-radius:5px;letter-spacing:.02em;
  max-width:160px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
}}
.src-num{{font-size:11px;color:var(--muted);margin-left:auto;}}
.src-title{{font-size:13px;font-weight:500;line-height:1.4;}}
.src-title a{{
  color:var(--text);text-decoration:none;
}}
.src-title a:hover{{color:var(--accent);}}
.src-excerpt{{
  font-size:12px;color:var(--muted);line-height:1.5;
  display:-webkit-box;-webkit-line-clamp:4;
  -webkit-box-orient:vertical;overflow:hidden;
}}
.src-link{{
  font-family:var(--mono);font-size:11px;color:var(--accent);
  text-decoration:none;margin-top:4px;
}}
.src-link:hover{{text-decoration:underline;}}

footer{{
  border-top:1px solid var(--border);
  padding:16px 40px;
  font-size:11px;color:var(--muted);
  font-family:var(--mono);
}}
</style>
</head>
<body>

<header class="hdr">
  <span class="hdr-label">doc-researcher</span>
  <span class="hdr-query">{query}</span>
  <span class="hdr-meta">{ts}</span>
</header>

<div class="layout">

  <main class="synthesis-col">
    <div class="synthesis-body">
      {summary_html}
    </div>
  </main>

  <aside class="sources-col">
    <div class="sources-hdr">
      Sources consulted
      <span class="sources-count">{source_count}</span>
    </div>
    {source_cards}
  </aside>

</div>

<footer>
  Generated by doc-researcher · Claude Code skill · {ts}
</footer>

</body>
</html>"""


# ── main ───────────────────────────────────────────────────────────────────────
def main():
    if not CACHE_PATH.exists():
        print(
            "[doc-researcher] No cache file found. Run research.py first:\n"
            '  python3 ~/.claude/skills/doc-researcher/scripts/research.py "<query>"',
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"[doc-researcher] Cache file is corrupt: {e}", file=sys.stderr)
        sys.exit(1)

    html = build_html(cache)
    OUTPUT_PATH.write_text(html, encoding="utf-8")

    print(f"[doc-researcher] Research page written to {OUTPUT_PATH}", file=sys.stderr)
    webbrowser.open(OUTPUT_PATH.as_uri())
    print(f"Opening {OUTPUT_PATH.as_uri()}")


if __name__ == "__main__":
    main()
```

---

## 20. Updated `SKILL.md` — add visual render instructions

**Append this block to the bottom of `SKILL.md`** (after the "Reading the
synthesis prompt" section). Do not replace anything already in that file.

```markdown
## Showing the visual source page

When the user says any of:
- "show me the sources"
- "open the research page"
- "I want to see where this came from"
- "show me the original articles"
- "visualise the research"

Run the render script:

```bash
python3 ~/.claude/skills/doc-researcher/scripts/render.py
```

This reads the last research cache and opens a two-panel HTML page in the
browser. Left panel: the synthesized summary rendered as readable HTML.
Right panel: all source cards — domain badge, article title as a link,
text excerpt, and a "Read source →" link to the original page.

The render script requires that research.py has been run at least once in
the current session. If no cache exists, it will say so and exit cleanly.

You do NOT need to re-run research.py before rendering — the cache
persists until the next research.py call overwrites it.
```

---

## 21. End-to-End Flow After Addition

```
User: "How do I implement BMAD in a monorepo?"
  → Agent invokes skill
  → research.py runs
      ├── stdout: structured markdown  (agent reads → answers user)
      └── writes: ~/.doc-researcher-last.json

User: "Show me the sources for that"
  → Agent runs render.py
  → render.py reads cache
  → browser opens doc-researcher.html
      ├── Left:  synthesis summary as formatted HTML
      └── Right: source cards (domain, title, excerpt, link)
```

---

## 22. Installation Steps for the Addition

```bash
# 1. Write render.py
# (copy the full file content from section 19 into the path below)
~/.claude/skills/doc-researcher/scripts/render.py

# 2. Make it executable
chmod +x ~/.claude/skills/doc-researcher/scripts/render.py

# 3. Append the visual render block to SKILL.md (section 20)
#    research.py needs no changes — section 8 is already the complete version

# 4. Smoke-test the render in isolation
#    First, run a real research query to populate the cache:
python3 ~/.claude/skills/doc-researcher/scripts/research.py \
  "strangler fig migration pattern .NET"

#    Then render:
python3 ~/.claude/skills/doc-researcher/scripts/render.py
#    Expected: browser opens with two-panel research page

# 5. Restart Claude Code
claude
```

---

## 23. Troubleshooting (addition-specific)

| Symptom                              | Cause                              | Fix                                               |
|--------------------------------------|------------------------------------|---------------------------------------------------|
| "No cache file found"               | research.py not yet run            | Run research.py with a query first                |
| Page opens but sources panel empty  | research.py from old plan used     | Re-write research.py from section 8 (complete version) |
| Fonts not loading                   | No internet when page opened       | Expected on offline — system fonts used as fallback |
| Source excerpts are blank           | Old cache written before addendum  | Re-run research.py to regenerate cache            |
| Browser doesn't open               | webbrowser module issue            | Open `~/doc-researcher.html` manually             |
| Markdown renders as raw text        | md_to_html() missed a heading level | The synthesis prompt uses ### headings — verify SYNTHESIS_PROMPT.md is intact |
