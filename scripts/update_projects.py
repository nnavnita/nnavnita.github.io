#!/usr/bin/env python3
"""Regenerate the Projects section of index.html from the GitHub API.

The page lists an explicit, curated set of projects — the ones a stranger can
actually use, meaning it runs in a browser or installs from an official
marketplace. `LISTED` below is that set, in page order; nothing else renders.
The full list of repos lives at github.com/nnavnita and the page links there.

Card text is the repo's GitHub description, verbatim. There is deliberately no
override table: a description is edited on the repo, and the daily refresh
carries it here.

Each card includes: title, description, primary-language dot, tech chips, and a
link to the project plus a small GitHub-icon link to the source.

Runs in CI (see .github/workflows/update-projects.yml) and locally.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

GITHUB_USER = os.environ.get("GITHUB_USER", "nnavnita")
INDEX_PATH = Path(__file__).resolve().parent.parent / "index.html"
START = "<!-- PROJECTS:START -->"
END = "<!-- PROJECTS:END -->"

# The page, in order. A project earns a slot by being usable by a stranger:
# it runs in a browser, or it installs from an official marketplace. Adding a
# project is a deliberate edit here — repos do not appear on their own.
#
# Every name here must also have a LANDING_URL entry and a GitHub description;
# `select_listed` fails the build otherwise, so a card cannot advertise
# something nobody can get.
LISTED: list[str] = [
    "iso20022",
    "jars",
    "gambit",
    "migrate",
    "BrainParse",
]

# Where each card points. The card title links here; a small GitHub icon links
# to the source repo alongside it.
LANDING_URL: dict[str, str] = {
    "iso20022": "https://nnavnita.com/iso20022/",
    "jars": "https://nnavnita.com/jars/",
    "gambit": "https://nnavnita.com/gambit/",
    "migrate": "https://github.com/logseq/marketplace/tree/master/packages/migrate",
    "BrainParse": "https://marketplace.visualstudio.com/items?itemName=NNavnita.brainparse",
}

# Curated tech chips per repo. If a repo is not listed here, we fall back to
# the top 3 languages from the GitHub "languages" endpoint.
TECH_MAP: dict[str, list[str]] = {
    "iso20022": ["JavaScript", "Python", "ISO 20022", "SWIFT MT"],
    "jars": ["Rust", "WebAssembly", "Leptos", "Canvas2D", "IndexedDB"],
    "gambit": ["Rust", "WebAssembly", "JavaScript"],
    "migrate": ["TypeScript", "Logseq Plugin API"],
    "BrainParse": ["TypeScript", "VS Code API"],
}

# GitHub linguist-style colors for language dots. Fallback = neutral. Kept
# broader than TECH_MAP needs, so a newly listed project usually already has
# its colours here.
LANG_COLORS: dict[str, str] = {
    # Languages
    "Python": "#FFD43B",
    "Rust": "#B7410E",
    "JavaScript": "#67ACF3",
    "TypeScript": "#3178C6",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "Dart": "#00B4AB",
    "Go": "#00ADD8",
    "Shell": "#89E051",
    "Swift": "#F05138",
    "Kotlin": "#A97BFF",
    "C++": "#F34B7D",
    "C": "#555555",
    "Ruby": "#701516",
    "Java": "#B07219",
    # BGP / net protocol chips
    "eBPF": "#00568C",
    "XDP": "#00568C",
    "BGP-4": "#EB6C25",
    "TCP": "#4B8BBE",
    "Docker": "#2496ED",
    # Libraries
    "cilium/ebpf": "#00568C",
    "gonum/graph": "#375EAB",
    "cobra": "#00ADD8",
    "YAML": "#CB171E",
    # Frameworks / runtimes
    "Node": "#339933",
    "Node.js": "#339933",
    "React": "#149ECA",
    "React Native": "#149ECA",
    "Next.js": "#000000",
    "FastAPI": "#009688",
    "Flask": "#3B3B3B",
    "Django": "#0C4B33",
    "Streamlit": "#FF4B4B",
    "Flutter": "#02569B",
    "Firebase": "#FFCA28",
    "Cloud Functions": "#F5820B",
    "Riverpod": "#40C4FF",
    "Hive": "#FFB300",
    "Typer": "#4B8BBE",
    "Leptos": "#EF3939",
    # SDKs / APIs
    "Pipecat": "#8B5CF6",
    "Twilio": "#F22F46",
    "VS Code API": "#007ACC",
    "Logseq Plugin API": "#85C8C8",
    "Google Calendar API": "#4285F4",
    "MCP": "#8B5CF6",
    "OpenAI Responses API": "#10A37F",
    "Pydantic": "#E92063",
    # Platforms
    "WebAssembly": "#654FF0",
    "PostGIS": "#336791",
    "pdfplumber": "#FFD43B",
    "Supabase": "#3ECF8E",
    "Canvas2D": "#E8A33D",
    "IndexedDB": "#4B8BBE",
    # Payments standards
    "ISO 20022": "#0E5A56",
    "SWIFT MT": "#8A6A14",
    # Rule / policy engines
    "GoRules JDM": "#FF9800",
}


def _api_get(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_repos(user: str) -> list[dict]:
    repos: list[dict] = []
    page = 1
    while True:
        url = (
            f"https://api.github.com/users/{user}/repos"
            f"?per_page=100&type=owner&sort=pushed&direction=desc&page={page}"
        )
        batch = _api_get(url)
        if not isinstance(batch, list) or not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def fetch_languages(user: str, repo_name: str) -> list[str]:
    """Return language names sorted by bytes desc from the GitHub languages endpoint."""
    try:
        data = _api_get(f"https://api.github.com/repos/{user}/{repo_name}/languages")
        if isinstance(data, dict):
            return [k for k, _ in sorted(data.items(), key=lambda kv: kv[1], reverse=True)]
    except urllib.error.HTTPError:
        pass
    return []


def select_listed(repos: list[dict]) -> list[dict]:
    """Return the LISTED repos in page order, or fail loudly.

    This is the inclusion rule as a build invariant. A card must link somewhere
    a visitor can actually go, and must carry text from the repo itself — so a
    listed project missing any of those three things breaks the build rather
    than shipping a card that advertises nothing.
    """
    by_name = {r["name"]: r for r in repos}

    missing = [name for name in LISTED if name not in by_name]
    if missing:
        raise RuntimeError(
            f"LISTED names not found among {GITHUB_USER}'s repos: {', '.join(missing)}. "
            "Renamed, deleted, or made private?"
        )

    no_landing = [name for name in LISTED if name not in LANDING_URL]
    if no_landing:
        raise RuntimeError(
            f"LISTED but no LANDING_URL: {', '.join(no_landing)}. Every card must link "
            "to something usable — add a URL, or drop the name from LISTED."
        )

    no_desc = [name for name in LISTED if not (by_name[name].get("description") or "").strip()]
    if no_desc:
        raise RuntimeError(
            f"LISTED but no GitHub description: {', '.join(no_desc)}. Card text comes "
            "from the repo description — set it on GitHub."
        )

    return [by_name[name] for name in LISTED]


def tech_chips_for(user: str, repo: dict) -> list[str]:
    name = repo["name"]
    if name in TECH_MAP:
        return TECH_MAP[name]
    langs = fetch_languages(user, name)
    return langs[:3] if langs else []


GITHUB_ICON_SVG = (
    '<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">'
    '<path d="M8 0C3.58 0 0 3.58 0 8a8 8 0 0 0 5.47 7.59c.4.07.55-.17.55-.38 '
    "0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13"
    "-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66"
    ".07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15"
    "-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 "
    "1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 "
    "1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 "
    '1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/>'
    "</svg>"
)


def _card_body(name: str, desc: str, dot_color: str, chip_html: str) -> str:
    return (
        f'            <div class="card-head">\n'
        f'              <span class="dot" style="background:{dot_color}"></span>\n'
        f'              <h3 class="card-title">{name}</h3>\n'
        f'            </div>\n'
        f'            <p class="card-desc">{desc}</p>\n'
        f'            <div class="chips">{chip_html}</div>'
    )


def render_cards(user: str, repos: list[dict]) -> str:
    lines = ['      <div class="grid">']
    for r in repos:
        raw_name = r["name"]
        name = html.escape(raw_name)
        source_url = html.escape(r["html_url"], quote=True)
        desc = html.escape((r.get("description") or "").strip())
        chips = tech_chips_for(user, r)
        primary_lang = chips[0] if chips else (r.get("language") or "")
        dot_color = LANG_COLORS.get(primary_lang, "#9a9a9a")

        chip_html = "".join(
            f'<span class="chip" style="--c:{LANG_COLORS.get(c, "#9a9a9a")}">{html.escape(c)}</span>'
            for c in chips
        )

        landing_url = html.escape(LANDING_URL[raw_name], quote=True)
        body = _card_body(name, desc, dot_color, chip_html)
        card = (
            f'        <div class="card">\n'
            f'          <a class="card-repo" href="{source_url}" '
            f'aria-label="{name} source on GitHub" title="Source on GitHub">\n'
            f'            {GITHUB_ICON_SVG}\n'
            f'          </a>\n'
            f'          <a class="card-primary" href="{landing_url}">\n'
            f'{body}\n'
            f'          </a>\n'
            f'        </div>'
        )
        lines.append(card)
    lines.append("      </div>")
    return "\n".join(lines)


def rewrite_index(new_block: str) -> bool:
    text = INDEX_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START) + r".*?" + re.escape(END),
        re.DOTALL,
    )
    replacement = f"{START}\n{new_block}\n      {END}"
    new_text, n = pattern.subn(replacement, text)
    if n == 0:
        raise RuntimeError(f"Markers {START} / {END} not found in {INDEX_PATH}")
    if new_text == text:
        return False
    INDEX_PATH.write_text(new_text, encoding="utf-8")
    return True


def main() -> int:
    try:
        repos = fetch_repos(GITHUB_USER)
    except urllib.error.HTTPError as e:
        print(f"GitHub API error: {e}", file=sys.stderr)
        return 1
    try:
        selected = select_listed(repos)
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"Fetched {len(repos)} repos, listing {len(selected)}.")
    block = render_cards(GITHUB_USER, selected)
    changed = rewrite_index(block)
    print("index.html updated." if changed else "index.html unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
