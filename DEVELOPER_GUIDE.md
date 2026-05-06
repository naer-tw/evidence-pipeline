# Tri-Covenant Watch — Developer / Replication Guide

> **Wave 140 · 2026-05-05 · CC BY 4.0 / MIT**
>
> Pour another covenant the same way. This document tells outside NGOs / researchers how to set up a Tri-Covenant-Watch-style monitoring platform for a different UN treaty, region, or issue cluster.

## What is this?

A reproducible architecture for **civil-society quantitative monitoring** of government discourse on UN human-rights covenants. Three Taiwan NGOs use it to monitor CEDAW, CRC, and CRPD; each platform is independently hosted but shares:

1. A **common evidence pipeline** (Python, ~900 lines): scrape → extract → SQLite + FTS5 index
2. A **cross-platform analytical layer** that compares all 3 platforms' DBs to surface intersectional findings
3. A **deploy structure** of static HTML + JSON via GitHub Pages

Live deployments:
- CEDAW: https://cedaw.taiwanmommies.org
- CRC: https://naer-tw.github.io/child-rights-watch/
- CRPD: https://naer-tw.github.io/disability-rights-watch/

## When to replicate

Replicate when **two or more conditions** apply:
- You have a covenant-specific NGO with editorial position to publish
- Government publishes structured-but-poorly-indexed documents (PDFs, HTML reports)
- You want to surface "what government doesn't say" — quantified silence as evidence
- You aim for UN treaty body engagement (List of Issues, shadow reports)

If you only need a single-issue advocacy site, this architecture is overkill. If you need a multi-NGO coalition for cross-cutting issues, this fits.

## Architecture overview

```
covenant_X_platform/
├── data/
│   ├── covenant_x.db          ← SQLite + FTS5
│   ├── covenant_x_official/   ← per-source crawled raw files
│   │   ├── moe_official/      ← e.g. Ministry of Education
│   │   │   ├── md/            ← extracted markdown
│   │   │   ├── pdf/           ← original PDFs
│   │   │   └── index.json     ← crawl manifest
│   │   └── ...other agencies
│   ├── policy_issues/         ← PI-XX_*.md (manually authored)
│   └── cross_platform/        ← shared cross-covenant outputs
│       ├── monthly_snapshots.json
│       ├── keyword_comparison.json
│       └── crpd_coverage.json
├── scripts/
│   ├── evidence_pipeline.py   ← shared module (sync MD5 across platforms)
│   ├── crawl_X_agency.py      ← per-source scrapers
│   ├── ocr_scanned_pdfs.py    ← Tesseract chi_tra+eng OCR
│   ├── build_*.py             ← per-page builders
│   ├── render_intersectional_pis.py  ← markdown → HTML PI briefs
│   ├── run_monthly_pipeline.sh       ← one-button refresh
│   ├── AUTOMATION_README.md          ← operational guide
│   └── DEVELOPER_GUIDE.md            ← this file
├── _public/                    ← deployment sub-repo (GitHub Pages)
│   ├── index.html              ← per-NGO front page
│   ├── cross-platform.html     ← Tri-Covenant Dashboard (shared)
│   ├── structural-findings.html
│   ├── intersectional-topics.html
│   ├── pi-evidence-scorecard.html
│   ├── monthly-trend.html
│   ├── tri-covenant-about.html
│   ├── issues/                 ← PI detail pages (rendered)
│   └── api/                    ← machine-readable JSON
└── .github/workflows/          ← optional GH Action automation
    └── monthly-snapshot.yml
```

## Schema basics

Each platform's SQLite DB has these core tables:

```sql
-- Document → version → passage chain
CREATE TABLE document (
  doc_id TEXT PRIMARY KEY, title TEXT, issuing_org TEXT, year INTEGER, ...);
CREATE TABLE document_version (
  version_id TEXT PRIMARY KEY, doc_id TEXT, ...);
CREATE TABLE passage (
  passage_id TEXT PRIMARY KEY, version_id TEXT,
  raw_text TEXT, page_start INTEGER, ...);
CREATE VIRTUAL TABLE passage_fts USING fts5(raw_text, ...);

-- Policy issues + linkage
CREATE TABLE policy_issue (
  issue_id TEXT PRIMARY KEY,  -- or pi_id, see schema-divergence note below
  title_zh TEXT, axis INTEGER, status TEXT, ...);
CREATE TABLE rel_issue_passage (
  issue_id TEXT, passage_id TEXT, keyword TEXT, score INTEGER,
  PRIMARY KEY (issue_id, passage_id));

-- Optional: events, CO tracking, accountability
CREATE TABLE rel_issue_event (...);
CREATE TABLE rel_issue_co (...);
```

**Schema divergence note**: CEDAW + CRC use `issue_id` as PI primary key; CRPD uses `pi_id`. Detect dynamically:

```python
cols = [r[1] for r in con.execute("PRAGMA table_info(policy_issue)").fetchall()]
id_col = 'issue_id' if 'issue_id' in cols else 'pi_id' if 'pi_id' in cols else None
```

This pattern appears in `build_pi_evidence_scorecard.py`, `build_monthly_snapshot.py`, etc. See Wave 128 commit for the historical fix.

## Bootstrap a new platform

### Step 1 — Pick the covenant + scope

Decide:
- Which UN covenant (CEDAW / CRC / CRPD / CAT / ICCPR / ICESCR / CERD / CMW / CED)
- Which time horizon (Taiwan reviews are 4-year cycles)
- Which axes (e.g. axis 1: review history, axis 2: implementation, axis 3: substantive rights, axis 4: framework debates)

### Step 2 — Set up data folder

```bash
mkdir covenant_X_platform/{data,scripts,_public}
mkdir covenant_X_platform/data/{policy_issues,covenant_x_official,cross_platform}
```

Copy `evidence_pipeline.py` from one of the existing platforms (the file MD5 should match across all 3 — keep it that way).

### Step 3 — Define your sources

For each government agency / institution publishing covenant-relevant documents, write a small `crawl_AGENCY.py`:

```python
from evidence_pipeline import PipelineConfig, run_pipeline

config = PipelineConfig(
    source_id='moe_official',
    seed_urls=['https://www.edu.tw/...'],
    main_content_selectors=['#main_content', '.article-body'],
    inner_noise_ids=['nav', 'footer', '.sidebar'],
    crawl_interval=3.0,  # seconds between requests
    max_depth=2,
    output_dir=Path('data/covenant_x_official/moe_official'),
)
run_pipeline(config)
```

The pipeline handles HTML→markdown extraction, PDF→text, MD5 deduplication, slug generation, sitemap output.

### Step 4 — Index into SQLite

```bash
python3 scripts/ingest_to_sqlite.py --source moe_official --db data/covenant_x.db
```

This populates `document`, `document_version`, `passage`, and the FTS5 virtual table.

### Step 5 — Define Policy Issues

Manually author `data/policy_issues/PI-01_*.md` files with YAML frontmatter:

```yaml
---
issue_id: PI-01
title_zh: 例如「家暴防治 20 年」
axis: 3
status: active
agencies: [mohw_pa, moi_dgo, moj_doh]
covenant_articles: [A2, A4]
problem_tags: [DATA_GAP, ACTION_PLAN]
---
```

Then run a keyword-linking pass:

```python
# Pseudo-code; adapt from existing platforms
from evidence_pipeline import link_keywords_to_pi
link_keywords_to_pi(db='data/covenant_x.db',
                    pi_id='PI-01',
                    keywords=['家暴', '家庭暴力'])
```

This populates `rel_issue_passage`.

### Step 6 — Add to cross-covenant pipeline

Add your new platform to `scripts/build_pi_evidence_scorecard.py`'s `PLATFORMS` list:

```python
PLATFORMS = [
    {'id': 'cedaw', 'short': 'CEDAW', 'name': '婦女', 'color': '#4B2480',
     'db': PROJECTS / '婦女CEDAW監督平台/data/cedaw.db'},
    # ... existing
    {'id': 'covenantX', 'short': 'CovX', 'name': '...', 'color': '#XXXXXX',
     'db': PROJECTS / '..._platform/data/covenant_x.db'},
]
```

Same for `build_intersectional_topics.py`, `build_monthly_snapshot.py`, etc. The cross-platform pages will then automatically include your platform.

### Step 7 — Deploy

GitHub Pages: push `_public/` as a deployment sub-repo. See `AUTOMATION_README.md` for the GH Action template.

## Key design decisions

### Why 3 separate platforms instead of one?

Each NGO has distinct editorial position. Forcing them into one platform would require political consensus on framing (e.g. CEDAW NGO opposes SOGIESC framework expansion; CRC NGO is more open). Separation lets editorial autonomy coexist with shared infrastructure.

### Why SQLite + FTS5 instead of Postgres / Elasticsearch?

- Single-file portability (no server)
- FTS5 is fast enough for 100k segments
- NGOs can fork the DB and analyze locally
- Backup = `cp data/*.db backup/`

### Why static HTML deployment instead of dynamic API?

- GitHub Pages free hosting
- Survives DDoS / political pressure (cached by archive.org)
- Easy to fork and self-host
- Search via client-side JS reading JSON

### Why bilingual (ZH/EN) by default?

UN treaty body reviewers read in EN/FR/ES/AR. Making EN parity from the start avoids the "translate later" trap.

### Why Wave-based development?

Each "Wave" is a 2-3 hour iteration that delivers something deployable. Inspired by autonomous-agent loops; see commits with `Wave NN` prefix for full history.

## Replication checklist

- [ ] Identified covenant + hosting NGO + editorial line
- [ ] Cloned `evidence_pipeline.py` (preserve MD5 sync)
- [ ] Set up data folder + crawled at least 3 agencies
- [ ] Schema test: `SELECT COUNT(*) FROM passage` shows expected order of magnitude
- [ ] Authored 5-10 PI markdown files
- [ ] Linked keyword → passages via `rel_issue_passage`
- [ ] Built scorecard locally; checked grade distribution
- [ ] Added platform to `cross-platform-*` build scripts
- [ ] Committed `_public/` as GitHub Pages source
- [ ] Set CNAME (optional) and verified GitHub Pages live
- [ ] Wrote per-platform `index.html` with NGO branding
- [ ] Added per-platform "About" page
- [ ] Verified bilingual coverage on key pages
- [ ] Joined cross-platform monthly snapshot cycle

## Known limitations

- **No real-time crawling**: pipeline runs on demand or monthly; agencies may publish new docs that aren't yet captured
- **Chinese-language bias**: scripts work for any language but FTS5 tokenizer is configured for `unicode61` (works for Chinese / English / mixed) — adjust if your covenant focuses on different languages
- **PI scoring is opinionated**: 5-dim formula reflects "advocacy-readiness" framing; adjust weights if your audience is different (e.g. policy researchers may weight `events` lower)
- **Cross-platform anchor IDs use `{PLAT}-{PI-XX}`**: ensure no collision (e.g. don't have "CEDAW PI-17" if CRPD also uses "PI-17" with different content; use unique prefix per platform)

## Where to ask for help

- Code-level: open an issue at https://github.com/naer-tw/evidence-pipeline
- Methodology / advocacy: contact one of the 3 host NGOs
- Cross-covenant collaboration: see `tri-covenant-about-en.html` for join protocol

## Related documents

- `AUTOMATION_README.md` — operational pipeline (cron / GH Action)
- `tri-covenant-about-en.html` — public-facing about page
- `EVIDENCE_PIPELINE_README_EN.md` — pipeline-specific deep dive (Wave 116)

---

**License**: MIT for code, CC BY 4.0 for documentation. Replicate freely.
