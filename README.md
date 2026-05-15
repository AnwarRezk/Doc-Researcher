# Doc Researcher

A lightweight research skill that searches the web, extracts readable source
content, and synthesizes a structured markdown summary for agent use.

The current implementation is intentionally small:
- live web search via `ddgs`
- HTML extraction via `readability-lxml`
- synthesis via OpenAI or local Ollama
- dependency management via `uv`

## Current Status

This repo currently contains:
- the original implementation plan in [doc-researcher-skill-plan.md](./doc-researcher-skill-plan.md)
- a lean working implementation in [doc-researcher](./doc-researcher)

Validated so far:
- web search works
- source extraction works
- OpenAI synthesis works with `gpt-5-mini`
- Ollama integration is wired up, but small local models need a reduced prompt budget to be practical

## Project Layout

```text
.
├── .env.example
├── .gitignore
├── README.md
├── doc-researcher-skill-plan.md
└── doc-researcher/
    ├── SKILL.md
    ├── SYNTHESIS_PROMPT.md
    ├── pyproject.toml
    ├── uv.lock
    └── scripts/
        ├── fetch_extract.py
        ├── render.py
        └── research.py
```

## Quick Start

1. Create your local env file:

```powershell
Copy-Item .env.example .env
```

2. Add your API key to `.env` if you want OpenAI synthesis.

3. Sync dependencies with `uv`:

```powershell
uv sync --project doc-researcher
```

4. Run a test query:

```powershell
uv run --project doc-researcher python doc-researcher/scripts/research.py "strangler fig pattern .NET migration"
```

5. Render the latest cached run into an HTML source explorer:

```powershell
uv run --project doc-researcher python doc-researcher/scripts/render.py
```

## Backends

The synthesis backend is controlled by environment variables.

### OpenAI

Default low-cost path:

```env
OPENAI_API_KEY=...
DOC_RESEARCHER_PROVIDER=openai
DOC_RESEARCHER_OPENAI_MODEL=gpt-5-mini
```

Notes:
- `.env` is auto-loaded by `research.py`
- GPT-5 models use the OpenAI Responses API in the current implementation

### Ollama

For local synthesis:

```env
DOC_RESEARCHER_PROVIDER=ollama
DOC_RESEARCHER_OLLAMA_MODEL=qwen2.5:1.5b
OLLAMA_BASE_URL=http://localhost:11434
```

Notes:
- `ollama list` should show the model you plan to use
- small local models may time out on large prompts; prompt-budget tuning is the next planned improvement

## What the Tool Does

For a given technical query, the pipeline:
1. searches the web
2. filters and ranks likely relevant results
3. fetches readable article text
4. labels sources as `[S1]`, `[S2]`, etc.
5. sends the collected material to the selected synthesis backend
6. prints a structured markdown research summary to stdout
7. optionally renders the cached result into a modern HTML page with source links

The summary format includes:
- `Summary`
- `Key concepts`
- `Implementation steps`
- `Code patterns`
- `Caveats and tradeoffs`
- `Gaps / not found`
- `Sources consulted`

## Current Constraints

- Search quality is decent but still blog-heavy for some topics.
- Local Ollama models need a smaller source/text budget than cloud models.
- The next improvement is cost/performance tuning through simple runtime knobs, not a larger redesign.

## Source Explorer

The renderer reads the latest cache at `~/.doc-researcher-last.json` and writes a
standalone HTML page to `~/doc-researcher-report.html`.

It includes:
- the synthesized summary in a readable editorial layout
- source cards with domain badges
- captured excerpts/snippets
- direct links to the original pages

To generate and open it:

```powershell
uv run --project doc-researcher python doc-researcher/scripts/render.py --open
```

## First Commit Scope

This repo is ready for an initial commit containing:
- the implementation plan
- the lean working skill
- `uv` project metadata and lockfile
- root repo files for setup and hygiene
