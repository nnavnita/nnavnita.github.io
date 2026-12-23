# nnavnita.github.io

Personal landing page. Plain static HTML (`index.html`), deployed to GitHub Pages on push to `main`. Custom domain via `CNAME`.

## Setup

No build step. Edit `index.html` / `scripts/` directly, open in a browser to preview.

```sh
git clone https://github.com/nnavnita/nnavnita.github.io
```

## Curated project list

The page lists an explicit, curated set of projects — the ones **a stranger can actually use**: it runs in a browser, or it installs from an official marketplace. That set is the `LISTED` array at the top of `scripts/update_projects.py`, in page order. Nothing else renders.

**New repos do not appear here on their own.** Adding one is a deliberate one-line edit to `LISTED`, and only if it clears the rule above. The exhaustive list is at `github.com/nnavnita`, which the hero already links to — the page doesn't owe anyone completeness.

Deliberately not listed, despite being the most substantial work: `kerby`, `kural`, `tempo`. Each has a landing page but nothing a visitor can obtain, so each fails the rule. Don't "fix" this by adding them back.

**Card text is the repo's GitHub description, verbatim.** There is no override table — edit the description on the repo and the next refresh carries it over. Note `api.github.com` caches for ~60s, so a refresh immediately after a description edit can lag one cycle. That's not a bug.

`scripts/update_projects.py` runs daily (cron, 06:00 UTC) via `.github/workflows/update-projects.yml` and commits a regenerated projects section into `index.html` if it changed. It is self-*maintaining*, not self-*growing*: it refreshes descriptions, language dots and chips for listed repos, and fails loudly if a listed repo disappeared. **Don't hand-edit the block between `<!-- PROJECTS:START -->` and `<!-- PROJECTS:END -->`** — the cron overwrites it. Curation lives in the script's config.

`select_listed()` fails the build if any `LISTED` name lacks a `LANDING_URL`, lacks a GitHub description, or no longer exists. That's the inclusion rule as a build invariant, so the page can't drift back into advertising things nobody can get.

## Deploy

`.github/workflows/deploy.yml` — push to `main` → GitHub Pages.

## Roadmap

`bullseye.yaml` — managed by the bullseye MCP server. Use `bullseye_frontier` (cwd = this repo) for what's next.
