#!/usr/bin/env python3
"""
Render the latest cached research result into a modern HTML page.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import webbrowser
from datetime import datetime

from config import CACHE_PATH, RENDER_OUTPUT_PATH, configure_stdio, load_dotenv, log

configure_stdio()
load_dotenv()


def escape(text: str) -> str:
    return html.escape(text or "", quote=True)


def inline_markdown(text: str) -> str:
    text = escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\[([A-Z]\d+)\]", r'<span class="cite">[\1]</span>', text)
    return text


def markdown_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    out: list[str] = []
    in_ul = False
    in_ol = False
    in_code = False
    code_lines: list[str] = []

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for raw_line in lines:
        line = raw_line.rstrip()

        if line.startswith("```"):
            if not in_code:
                close_lists()
                in_code = True
                code_lines = []
                out.append('<pre class="code-block"><code>')
            else:
                out.append(escape("\n".join(code_lines)))
                out.append("</code></pre>")
                in_code = False
            continue

        if in_code:
            code_lines.append(raw_line)
            continue

        if line.startswith("### "):
            close_lists()
            out.append(f"<h3>{inline_markdown(line[4:])}</h3>")
            continue

        if line.startswith("## "):
            close_lists()
            out.append(f"<h2>{inline_markdown(line[3:])}</h2>")
            continue

        if re.match(r"^\d+\. ", line):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{inline_markdown(re.sub(r'^\d+\. ', '', line))}</li>")
            continue

        if re.match(r"^[-*] ", line):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline_markdown(line[2:])}</li>")
            continue

        if not line.strip():
            close_lists()
            continue

        close_lists()
        out.append(f"<p>{inline_markdown(line)}</p>")

    close_lists()
    if in_code:
        out.append(escape("\n".join(code_lines)))
        out.append("</code></pre>")

    return "\n".join(out)


def source_card(source: dict, index: int) -> str:
    title = escape(source.get("title", "Untitled"))
    url = escape(source.get("url", "#"))
    domain = source.get("domain", "unknown")
    snippet = source.get("search_snippet", "").strip()
    excerpt = source.get("text_excerpt", "").strip()
    body = excerpt or snippet or "No excerpt captured."

    return f"""
    <article class="source-card">
      <div class="source-rail">
        <span class="source-avatar">{escape(source.get("source_id", f"S{index + 1}"))}</span>
      </div>
      <div class="source-content">
        <div class="source-meta">
          <span class="source-domain">{escape(domain)}</span>
          <span class="source-dot">·</span>
          <span class="source-id">{escape(source.get("source_id", f"S{index + 1}"))}</span>
        </div>
        <h3 class="source-title">
          <a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a>
        </h3>
        <p class="source-body">{inline_markdown(body[:420])}</p>
        <div class="source-actions">
          <a class="source-link" href="{url}" target="_blank" rel="noopener noreferrer">Read more</a>
        </div>
      </div>
    </article>
    """


def build_html(cache: dict) -> str:
    query = escape(cache.get("query", "Research"))
    summary_html = markdown_to_html(cache.get("summary", ""))
    sources = cache.get("sources", [])
    source_html = "\n".join(source_card(source, index) for index, source in enumerate(sources))

    timestamp = cache.get("timestamp", "")
    try:
        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        rendered_time = dt.strftime("%b %d, %Y · %H:%M UTC")
    except Exception:
        rendered_time = timestamp or "Unknown time"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Doc Researcher · {query}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Ubuntu:wght@400;500;700&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg: #070a12;
      --surface: #0d1220;
      --surface-soft: #111a2b;
      --surface-hover: #141f34;
      --border: #22304a;
      --text: #edf4ff;
      --muted: #92a3bd;
      --muted-2: #64738d;
      --accent: #35c8ff;
      --accent-2: #a476ff;
      --accent-3: #40e0a0;
      --warn: #ffd166;
      --code-bg: #151d2e;
      --shadow: 0 22px 70px rgba(0, 0, 0, 0.34);
      --radius-xl: 18px;
      --radius-md: 12px;
      --font: "Ubuntu", "Segoe UI", sans-serif;
    }}

    * {{ box-sizing: border-box; }}

    html, body {{
      margin: 0;
      min-height: 100%;
      background:
        radial-gradient(circle at 18% 0%, rgba(53, 200, 255, 0.18), transparent 30%),
        radial-gradient(circle at 82% 10%, rgba(164, 118, 255, 0.16), transparent 28%),
        linear-gradient(180deg, #070a12 0%, #090d17 48%, #05070c 100%);
      color: var(--text);
      font-family: var(--font);
    }}

    body::before {{
      content: "";
      position: fixed;
      inset: 0;
      pointer-events: none;
      background-image:
        linear-gradient(rgba(255, 255, 255, 0.025) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255, 255, 255, 0.025) 1px, transparent 1px);
      background-size: 36px 36px;
      mask-image: linear-gradient(to bottom, rgba(0,0,0,0.48), transparent 70%);
    }}

    .page {{
      position: relative;
      width: min(980px, calc(100% - 32px));
      margin: 18px auto 38px;
    }}

    .topbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 16px 18px;
      margin-bottom: 14px;
      background: rgba(13, 18, 32, 0.86);
      border: 1px solid var(--border);
      border-radius: var(--radius-xl);
      box-shadow: var(--shadow);
      backdrop-filter: blur(18px);
    }}

    .brand {{
      display: inline-flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }}

    .brand-mark {{
      width: 40px;
      height: 40px;
      border-radius: 50%;
      display: grid;
      place-items: center;
      background:
        linear-gradient(135deg, rgba(53, 200, 255, 0.28), rgba(164, 118, 255, 0.32)),
        #111a2b;
      color: var(--text);
      font: 700 13px/1 var(--font);
      border: 1px solid rgba(53, 200, 255, 0.32);
      box-shadow: 0 0 28px rgba(53, 200, 255, 0.2);
    }}

    .brand-copy {{
      min-width: 0;
    }}

    .brand-label {{
      margin: 0 0 4px;
      color: var(--muted);
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }}

    .brand-query {{
      margin: 0;
      font-size: 0.98rem;
      font-weight: 600;
      max-width: 48ch;
      line-height: 1.35;
    }}

    .topbar-stats {{
      display: inline-flex;
      align-items: center;
      gap: 10px;
      flex-shrink: 0;
    }}

    .chip {{
      padding: 8px 12px;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: rgba(53, 200, 255, 0.08);
      color: #c8efff;
      font-size: 12px;
      font-weight: 500;
    }}

    .layout {{
      display: grid;
      gap: 14px;
      margin-top: 14px;
    }}

    .panel {{
      border: 1px solid var(--border);
      border-radius: var(--radius-xl);
      background: rgba(13, 18, 32, 0.92);
      box-shadow: var(--shadow);
      overflow: hidden;
      backdrop-filter: blur(14px);
    }}

    .panel-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      padding: 16px 18px;
      border-bottom: 1px solid var(--border);
      background: linear-gradient(90deg, rgba(53, 200, 255, 0.08), rgba(164, 118, 255, 0.06));
    }}

    .panel-title {{
      margin: 0;
      font-size: 0.98rem;
      font-weight: 700;
    }}

    .panel-kicker {{
      color: var(--muted);
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }}

    .summary-body {{
      padding: 18px 18px 22px;
    }}

    .summary-body h2,
    .summary-body h3 {{
      margin: 18px 0 10px;
    }}

    .summary-body h3 {{
      font-size: 12px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--accent);
    }}

    .summary-body p,
    .summary-body li {{
      color: var(--text);
      line-height: 1.75;
      font-size: 0.95rem;
    }}

    .summary-body ul,
    .summary-body ol {{
      padding-left: 20px;
      margin: 10px 0 14px;
    }}

    .summary-body li + li {{
      margin-top: 8px;
    }}

    .summary-body code {{
      font-size: 0.92em;
      padding: 0.14rem 0.38rem;
      border-radius: 7px;
      background: var(--code-bg);
      color: #c8efff;
    }}

    .code-block {{
      overflow-x: auto;
      padding: 14px 14px 12px;
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      background: #080d18;
    }}

    .code-block code {{
      padding: 0;
      background: transparent;
      color: var(--text);
      white-space: pre;
      display: block;
    }}

    .cite {{
      color: var(--accent);
      font-size: 0.92em;
    }}

    .sources-list {{
      display: grid;
      gap: 0;
    }}

    .source-card {{
      display: grid;
      grid-template-columns: 52px minmax(0, 1fr);
      gap: 16px;
      padding: 18px;
      border-bottom: 1px solid var(--border);
      background:
        linear-gradient(90deg, rgba(53, 200, 255, 0.035), transparent 36%),
        var(--surface);
      transition: background 140ms ease, transform 140ms ease;
      position: relative;
    }}

    .source-card:hover {{
      background:
        linear-gradient(90deg, rgba(53, 200, 255, 0.11), rgba(164, 118, 255, 0.06)),
        var(--surface-hover);
      transform: translateY(-1px);
    }}

    .source-card::before {{
      content: "";
      position: absolute;
      inset: 0 auto 0 0;
      width: 3px;
      background: linear-gradient(180deg, var(--accent), var(--accent-2), var(--accent-3));
      opacity: 0.85;
    }}

    .source-rail {{
      display: grid;
      justify-items: center;
      align-content: start;
    }}

    .source-avatar {{
      width: 42px;
      height: 42px;
      border-radius: 50%;
      display: grid;
      place-items: center;
      background:
        linear-gradient(135deg, rgba(53, 200, 255, 0.24), rgba(64, 224, 160, 0.18)),
        #0a101d;
      color: #e8fbff;
      font-size: 12px;
      font-weight: 700;
      border: 1px solid rgba(53, 200, 255, 0.26);
    }}

    .source-content {{
      min-width: 0;
    }}

    .source-meta {{
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 8px;
      color: var(--muted);
      font-size: 12px;
    }}

    .source-domain {{
      color: #d5e6f7;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 200px;
    }}

    .source-dot {{
      color: var(--muted-2);
    }}

    .source-id {{
      color: var(--muted);
    }}

    .source-title {{
      margin: 0 0 8px;
      font: 700 1rem/1.35 var(--font);
    }}

    .source-title a {{
      color: var(--text);
      text-decoration: none;
    }}

    .source-title a:hover {{
      color: var(--accent);
    }}

    .source-body {{
      margin: 0;
      color: var(--muted);
      line-height: 1.65;
      font-size: 0.93rem;
    }}

    .source-actions {{
      margin-top: 12px;
      display: flex;
      align-items: center;
      justify-content: flex-end;
    }}

    .source-link {{
      display: inline-flex;
      align-items: center;
      color: var(--accent);
      padding: 8px 12px;
      background: rgba(53, 200, 255, 0.08);
      border: 1px solid rgba(53, 200, 255, 0.18);
      border-radius: 999px;
      text-decoration: none;
      font-weight: 700;
      font-size: 0.92rem;
    }}

    .source-link:hover {{
      background: rgba(53, 200, 255, 0.14);
    }}

    @media (max-width: 640px) {{
      .page {{
        width: min(100% - 20px, 980px);
        margin: 14px auto 24px;
      }}

      .topbar,
      .summary-body,
      .panel-head,
      .source-card {{
        padding-left: 18px;
        padding-right: 18px;
      }}

      .brand-query {{
        max-width: 22ch;
      }}

      .topbar-stats {{
        display: none;
      }}

      .source-card {{
        grid-template-columns: 42px minmax(0, 1fr);
        gap: 12px;
      }}

      .source-avatar {{
        width: 38px;
        height: 38px;
      }}
    }}
  </style>
</head>
<body>
  <main class="page">
    <header class="topbar">
      <div class="brand">
        <div class="brand-mark">DR</div>
        <div class="brand-copy">
          <p class="brand-label">Doc Researcher · Source Feed</p>
          <p class="brand-query">{query}</p>
        </div>
      </div>
      <div class="topbar-stats">
        <span class="chip">{len(sources)} sources</span>
        <span class="chip">{escape(rendered_time)}</span>
      </div>
    </header>

    <section class="layout">
      <article class="panel">
        <div class="panel-head">
          <div>
            <p class="panel-kicker">Summary</p>
            <h2 class="panel-title">Synthesized answer for this topic</h2>
          </div>
        </div>
        <div class="summary-body">
          {summary_html}
        </div>
      </article>

      <aside class="panel">
        <div class="panel-head">
          <div>
            <p class="panel-kicker">Sources</p>
            <h2 class="panel-title">Reference list</h2>
          </div>
          <span class="source-id">{len(sources)} items</span>
        </div>
        <div class="sources-list">
          {source_html}
        </div>
      </aside>
    </section>
  </main>
</body>
</html>"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Render the last doc-researcher cache into an HTML page.")
    parser.add_argument("--open", action="store_true", help="Open the rendered page in the default browser.")
    args = parser.parse_args()

    if not CACHE_PATH.exists():
        log(f"No cache file found at {CACHE_PATH}. Run research.py first.", "error")
        return 1

    try:
        cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        log(f"Cache file is not valid JSON: {exc}", "error")
        return 1

    html_output = build_html(cache)
    RENDER_OUTPUT_PATH.write_text(html_output, encoding="utf-8")
    log(f"Rendered page written to {RENDER_OUTPUT_PATH}", "success")

    if args.open:
        webbrowser.open(RENDER_OUTPUT_PATH.as_uri())
        log("Opened rendered page in the default browser", "info")

    print(RENDER_OUTPUT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
