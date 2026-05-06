# Tri-Covenant Watch — CHANGELOG (Waves 100-140)

> **Wave 141 · 2026-05-05 · CC BY 4.0**
>
> Decision log for the cross-covenant analytical layer. Each "Wave" is a 2-3 hour iteration delivering deployable scope. This log captures the *why* behind structure changes, not just *what*.

---

## Phase 1: Pipeline foundation (Waves 100-105)

### Wave 100-101 — Shared evidence_pipeline.py module
- Extracted scraping / extraction / SQLite indexing into reusable module
- MD5 sync verification across 3 platforms (`md5 -q file` cross-check)
- ASP.NET BulletinCtrl slug-collision fix (different `?c=A` vs `?c=B` same path)

### Wave 102-104 — Schema unification
- Settled on `passage / document / document_version / policy_issue / rel_issue_passage` as core
- JSON serialization: strip PosixPath before `json.dumps`
- `inferClusters` returns array (cross-issue docs get all cluster tags) — fixed Wave 90's "57/79 docs got 'ALL'" bug

### Wave 105 — First cross-covenant keyword analysis
- 8 shared keywords compared across 3 DBs
- **Killer finding**: "合理調整" (reasonable accommodation) — CRPD's flagship concept appears 7× in CRPD docs vs 100 in CEDAW vs 173 in CRC
- Established the "structural silence" framing

## Phase 2: Cross-platform analysis (Waves 106-115)

### Wave 106 — Intersectional topics + CRPD coverage diagnosis
- 6 cross-cutting issues page (disabled women, LGBTI children, disabled children, indigenous women, marriage migrants, disabled indigenous)
- 17 CRPD core topics with 5-tier severity grading
- Established: "single-issue NGOs miss intersections; cross-platform comparison surfaces them"

### Wave 107-109 — Frequency time series + cross-platform search
- SVG line chart 2007-2026 (3 platforms one chart)
- 1,658-entry FTS5 search index, JS-driven UI
- 62MB→1.4MB JSON via `passage` type filtering

### Wave 110-114 — PI evidence scorecard
- 5-dim formula: passages 0-40 / events 0-20 / cos 0-15 / orgs 0-15 / years 0-10
- ABCDF grading with thresholds 70 / 50 / 30 / 10
- Cross-platform anchor IDs (`{PLAT}-PI-XX`) — added in Wave 130 retroactively

### Wave 115 — D-grade research TODO
- For PIs scoring < 30, generate 4-dimensional action plan:
  - 📊 Data sources to collect
  - 👥 Interviews to conduct
  - 📨 FOI requests to file
  - 🌐 International CO/GR cross-references

## Phase 3: Bilingual UN-reviewer pack (Waves 116-122)

**Goal**: 10 EN pages so UN treaty body reviewers can read everything without translation.

### Wave 116-118 — Cross-platform dashboard EN + tour EN
- `cross-platform-en.html` for UN reviewers
- 6-persona tour (NGO advocate, treaty body reviewer, journalist, policymaker, researcher, citizen)

### Wave 119 — Hero banner with killer insight
- 3-platform homepage banners with the specific cross-covenant insight relevant to that platform's audience

### Wave 120-122 — Full bilingual coverage
- advocacy-brief-en, pi-evidence-scorecard-en (Wave 120)
- intersectional-topics-en, crpd-coverage-diagnosis-en, cross-platform-keywords-en (Wave 121)
- d-grade-research-todo-en, cross-platform-frequency-en, cross-platform-search-en (Wave 122)
- ZH↔EN switchers wired both ways

## Phase 4: Cross-covenant blind-spot infrastructure (Waves 123-127)

### Wave 123 — Sitemap with hreflang + bilingual hero
- `cross-platform-sitemap.xml` with `xhtml:link rel="alternate"` ZH/EN
- 24 URLs initially (grew to 42 by Wave 139)
- Hero banner adds EN second line with platform-specific insight

### Wave 124 — Executive Summary 1-pager
- `executive-summary.html` / `-en.html` — single-page brief
- 6 structural findings + 4 UN treaty body asks
- Print-friendly (`@media print` hides nav)

### Wave 125 — Monthly snapshot infrastructure
- `monthly_snapshots.json` — append-only one-entry-per-month
- `monthly-trend.html` / `-en.html` SVG trend visualization
- Established baseline: 102,728 segments, 7A/9B/14C/7D/14F PI grade dist (post-128 fix)

### Wave 126 — Automation tooling
- `scripts/run_monthly_pipeline.sh` one-button refresh (24 files synced)
- `.github/workflows/monthly-snapshot.yml` GH Action template
- `scripts/AUTOMATION_README.md` 3 operating modes (manual / cron / GH Action)

### Wave 127 — Structural blind-spot PIs added
- **Critical decision**: Add 3 new CRPD PIs for known blind spots:
  - PI-17 身障女性受暴 (disabled women DV)
  - PI-18 身障 LGBTQI+ (disabled SOGIESC)
  - PI-19 身障原住民 (disabled indigenous)
- All score F (0 passages) — but their existence makes the gap *visible* in the scorecard
- Snapshot D-threshold bug fixed (was 15, should be 10 to match scorecard)

## Phase 5: 1-click navigation paths (Waves 128-132)

### Wave 128 — schema-divergence fix
- **Critical bug discovered**: scorecard / d-grade scripts hardcoded `SELECT issue_id` but CRPD's column is `pi_id`
- Wave 116-127's scorecard had been silently skipping all 19 CRPD PIs
- Fixed: dynamic `id_col` detection
- Result: scorecard 32 PIs → **51 PIs**, d-grade list 5 → **21**
- Authored 3 PI markdown files (PI-17/18/19) using international GR/CO since domestic data is 0

### Wave 129 — Intersectional → PI chip mapping
- 6 intersectional topics each link to mapped PI scorecard anchors
- Establishes the navigation primitive: chip → scorecard anchor → PI detail

### Wave 130 — Anchor IDs + PI-17/18/19 detail pages
- Scorecard rows get `id="{PLAT}-{PI-XX}"` anchors
- `render_intersectional_pis.py` zero-dependency markdown→HTML renderer
- 3-layer navigation complete: page → chip → anchor → detail page

### Wave 131 — EN detail pages + sitemap
- 3 EN markdown briefs for PI-17/18/19
- ZH↔EN switcher in detail pages
- Sitemap +6 URLs

### Wave 132 — Homepage 1-click strip
- "🆕 三個跨公約結構性盲點 PI" strip below hero
- Reduced first-time-user click depth from 3-4 → 1
- Per-platform deployed

## Phase 6: Outward-facing visualization (Waves 133-140)

### Wave 133 — 6 Structural Findings dashboard
- `structural-findings.html` / `-en.html` 21KB visualization
- Each finding: 3-platform bar chart + severity chip + PI chips + GR/CO citations
- Severity grading: 🔴 critical (0) / 🟠 severe (1-9) / 🟡 deficit (10-50) / — noted (50+)

### Wave 134 — Other intersectional EN briefs
- CEDAW PI-15 (indigenous women, GR-39)
- CEDAW PI-16 (marriage migrants, GR-26)
- CRC PI-13 (migrant/stateless children, GC-22/23)
- Generalized renderer with platform-specific theming

### Wave 135 — Cross-platform redirect stubs
- ZH chip "📄 詳細頁" links to `issues/PI-XX.html`
- Solved cross-platform existence: stub `<meta refresh>` + canonical to source platform
- 4 stub pages generated (CEDAW PI-13/14, CRC PI-15/16)

### Wave 136 — Final EN brief + tour entry
- CRC PI-14 EN brief (LGBTQI+ children & adolescents, CRC GC-4/15/20 + Yogyakarta+10)
- Cross-platform-tour ZH/EN nav adds structural-findings entry
- All 7 intersectional PIs now have EN briefs

### Wave 137-138 — Executive summary / structural-findings PI direct links
- Each finding row gains "→ PI brief" chip
- Both 1-pagers now 1-click to specific PI action

### Wave 139 — About / methodology pages
- `tri-covenant-about.html` / `-en.html` 15KB outward-facing about
- Methodology + citation + CC BY 4.0 + cross-platform collaboration model
- Filename collision avoided (CRPD has own `about.html`)

### Wave 140 — Developer / replication guide
- `scripts/DEVELOPER_GUIDE.md` 235 lines step-by-step
- Architecture / schema / 7-step bootstrap / replication checklist
- Allows external NGOs to set up same architecture for any covenant

---

## Key architectural decisions (with rationale)

| Decision | Wave | Rationale |
|----------|------|-----------|
| 3 separate platforms not one | 100 | NGO editorial autonomy on framing (e.g. SOGIESC framework expansion) |
| SQLite + FTS5 not Postgres | 102 | Single-file portability, NGO can fork DB locally |
| Static HTML deploy not dynamic | 110 | GitHub Pages free, DDoS-resistant, fork-friendly |
| Bilingual (ZH+EN) by default | 116 | UN treaty body reviewers read EN; avoid "translate later" trap |
| Wave-based development | all | 2-3 hour scope = deployable iteration; aligned with autonomous-agent loops |
| Cross-platform PI anchor `{PLAT}-{PI-XX}` | 130 | Same PI ID may exist on multiple platforms with different content |
| Markdown source for PI briefs | 128 | Easier for NGO authors than HTML; renderer is zero-dependency |
| Snapshot one-entry-per-month | 125 | Re-run idempotent; trends visible without storage explosion |

## Recurring patterns (use these in your replication)

### Pattern: Schema divergence detection

```python
cols = [r[1] for r in con.execute("PRAGMA table_info(policy_issue)").fetchall()]
id_col = 'issue_id' if 'issue_id' in cols else 'pi_id' if 'pi_id' in cols else None
```

Used in: scorecard, d-grade, monthly-snapshot. Avoids fragile assumptions when platforms diverge.

### Pattern: Severity grading from min(values)

```python
def severity_color(count):
    if count == 0: return ('#C2185B', '🔴 critical')
    if count <= 9: return ('#E65100', '🟠 severe')
    ...
```

Used for finding cards. Severity = the worst-platform count, since that's the gap.

### Pattern: ZH↔EN bidirectional switcher chip

```html
<a href="page-en.html" class="en">🌐 English</a>  <!-- in ZH page -->
<a href="page.html" class="zh">中文版</a>          <!-- in EN page -->
```

Used in 12 cross-platform pages. Float-right + branded color.

### Pattern: Detail-link chip with platform color

```python
color = PLATFORM_COLORS[plat]  # CEDAW purple / CRC red / CRPD green
chip = f'<a href="{detail_url}" style="background:{color};color:#fff;...">{plat} {pi_id}</a>'
```

Used in intersectional-topics, structural-findings, executive-summary.

### Pattern: 3-platform sync after build

```bash
SRC=".../婦女CEDAW監督平台/_public"
CRC=".../兒少權監督平台/_public"
CRPD=".../CRPD監督平台/_public"
for f in page1.html page2.html; do
  cp "$SRC/$f" "$CRC/$f"; cp "$SRC/$f" "$CRPD/$f"
  m=$(md5 -q "$SRC/$f"); m1=$(md5 -q "$CRC/$f"); m2=$(md5 -q "$CRPD/$f")
  [ "$m" = "$m1" ] && [ "$m" = "$m2" ] && echo "OK: $f"
done
```

Used in every monthly refresh + ad-hoc deploy.

## Anti-patterns / things that didn't work

- **Wave 128's discovery**: Wave 116-127 silently skipped 19 CRPD PIs because column-name assumption was wrong. Lesson: always test cross-platform queries explicitly.
- **Wave 139's collision**: Initial `about.html` overwrote CRPD's pre-existing about page. Lesson: check before naming new files; `tri-covenant-about.html` would have avoided it.
- **Wave 113 OCR diminishing returns**: Round 4 added +270 passages, Round 5 +96, Round 6 +4 (mostly banner images). Stop OCR sweeps after diminishing returns are clear.
- **Wave 105's pdftoppm fail on >100MB audiobook PDFs**: Skip files over 50MB and named `有聲書/audio`.

## Where to next

Future Waves should consider:
- More platforms (CAT / ICCPR / ICESCR / CERD)
- More language coverage (CN reviewers also read EN; FR for Francophone reviewers)
- Real-time RSS feed for new gov't doc detection
- API endpoints for third-party tooling
- Notebook tutorials for replication

---

**License**: CC BY 4.0. Use this log to learn the *why* behind any structural decision. Replicate freely.
