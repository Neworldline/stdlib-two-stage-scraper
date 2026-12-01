# Zero-Dependency Two-Stage Python Scraper

A lightweight, **Python standard-library-only** (`urllib`, `json`, `csv`, `re`, `pathlib`) two-stage web scraping and HTML-to-Markdown archival pipeline.

Built to archive structured programming contest exam papers and problem statements with **zero third-party package dependencies**, isolated cookie injection, schema-resilient parsing, and per-paper failure isolation.

## Architecture

```text
Stage 1: lanqiao_paper_spider.py (Public API, no auth required)
   └─ Paginates paper catalog -> filters target groups -> exports index JSON + CSV

Stage 2: lanqiao_problem_detail_spider.py (Session cookie via env or local file)
   └─ Reads paper index -> ensures session join -> fetches problem metadata & details
   └─ Strips HTML to clean Markdown (statement.md) + preserves raw JSON snapshots
```

## Engineering Highlights

- **Zero External Dependencies**: Runs out-of-the-box on any Python 3.9+ environment without `pip install`.
- **Isolated Credential Handling**: `cookie_provider.py` reads credentials from environment variable `LQ_COOKIE` first, falling back to an untracked local `cookie.txt` file.
- **Schema-Resilient Extraction**: Handles inconsistent API field naming via alias lookup tables (`pick_value`) and nested payload detection (`extract_problem_list`).
- **Clean Structured Output**: Generates normalized `statement.md` files (problem description, input/output specs, formatted test cases) alongside lossless `problem_raw.json` and per-paper `summary.json` manifests.
- **Verified Scale**: Tested across 14 full exam papers (**307 structured output files**).

## Quick Start

```bash
# Stage 1: Fetch and filter the paper index (no authentication needed)
python lanqiao_paper_spider.py

# Stage 2: Fetch full problem statements (requires your own authorized session cookie)
# Option A: Environment variable
export LQ_COOKIE="your_session_cookie_here"
# Option B: Copy cookie.txt.example -> cookie.txt and paste your cookie

python lanqiao_problem_detail_spider.py
```

## Project Layout

```text
stdlib-two-stage-scraper/
├── lanqiao_paper_spider.py           # Stage 1: Paginated index discovery (CSV + JSON)
├── lanqiao_problem_detail_spider.py  # Stage 2: Detail extraction + HTML -> Markdown
├── cookie_provider.py                # Env-first isolated cookie loader
├── sample_papers.json                # 3-record index schema preview
├── cookie.txt.example                # Local cookie placeholder (gitignored)
└── LICENSE                           # MIT License
```

## Notice

For personal study archival and engineering demonstration only. Never commit your `cookie.txt` or redistribute copyrighted exam content.
