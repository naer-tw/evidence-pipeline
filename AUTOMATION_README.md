# Tri-Covenant Watch — Automation Flow (Wave 126)

## TL;DR

Each month, run **one shell command** to refresh the platform across all 3 covenants:

```bash
bash scripts/run_monthly_pipeline.sh
```

This:
1. Records a snapshot of the current state (passages × intersectional × PI grades) into `data/cross_platform/monthly_snapshots.json`
2. Rebuilds the trend pages (`monthly-trend.html` / `monthly-trend-en.html`)
3. Rebuilds the 12 cross-platform analytical pages (intersectional, coverage, keywords, frequency, scorecard, d-grade research)
4. Syncs all output to CRC + CRPD `_public/` (with MD5 cross-verification)

After the run, manually `git commit` + `git push` in each `_public/` sub-repo for GitHub Pages deployment.

## Architecture

```
parent-repo (婦女CEDAW監督平台) — local-only, contains:
├── data/                           ← SQLite DBs, JSON outputs
├── scripts/                         ← evidence_pipeline + builders
└── _public/                         ← rendered HTML/JSON for deployment

3 _public/ deployment repos (GitHub Pages):
├── github.com/naer-tw/cedaw-watch              (CEDAW)
├── github.com/naer-tw/child-rights-watch       (CRC)
└── github.com/naer-tw/disability-rights-watch  (CRPD)
```

The 12 cross-platform analytical pages are generated **once** in CEDAW's `_public/`, then `cp`'d to CRC's and CRPD's `_public/` (MD5-verified). All 3 deployments serve identical bytes for these pages.

## Three operating modes

### A. Manual monthly refresh (current)

```bash
bash scripts/run_monthly_pipeline.sh
cd _public && git add -A && git commit -m "monthly refresh" && git push
cd ../../兒少權監督平台/_public && git add -A && git commit -m "monthly refresh" && git push
cd ../../CRPD監督平台/_public && git add -A && git commit -m "monthly refresh" && git push
```

### B. Local cron (semi-automated)

Add to `crontab -e`:

```cron
# 1st of each month, 09:00 Taipei (01:00 UTC)
0 9 1 * * /bin/bash /Users/coachyang/Documents/Claude/Projects/婦女CEDAW監督平台/scripts/run_monthly_pipeline.sh > /tmp/tri-covenant-monthly.log 2>&1
```

Manual `git push` still needed afterward.

### C. GitHub Actions (full automation, future)

The workflow at `.github/workflows/monthly-snapshot.yml` is wired but requires:

1. **Push parent repo to GitHub** (e.g. `github.com/naer-tw/cedaw-watch-parent`).
2. **Create a fine-grained PAT** with `Contents: write` on:
   - `naer-tw/cedaw-watch` (or whatever the CEDAW deploy repo is)
   - `naer-tw/child-rights-watch`
   - `naer-tw/disability-rights-watch`
3. **Add as repo secret** named `DEPLOY_TOKEN`.
4. **Set repo variables** `GIT_USER_NAME` + `GIT_USER_EMAIL` for the bot identity.

After that, the action runs on the 1st of each month at 02:00 UTC and pushes to all 3 deploy repos automatically.

## Snapshot schema

`data/cross_platform/monthly_snapshots.json`:

```json
{
  "snapshots": [
    {
      "date": "2026-05-05",
      "month": "2026-05",
      "totals": {"cedaw": 29638, "crc": 69597, "crpd": 3493, "ALL": 102728},
      "intersectional": {
        "disabled_women":           {"cedaw": 190, "crc": 3,   "crpd": 0},
        "disabled_children":        {"cedaw": 10,  "crc": 446, "crpd": 3},
        "reasonable_accommodation": {"cedaw": 20,  "crc": 29,  "crpd": 7},
        "domestic_violence":        {"cedaw": 459, "crc": 515, "crpd": 1},
        "lgbti":                    {"cedaw": 1403,"crc": 362, "crpd": 0},
        "disabled_indigenous":      {"cedaw": 0,   "crc": 1,   "crpd": 0}
      },
      "pi_grades": {
        "cedaw": {"A":5,"B":4,"C":6,"D":3,"F":0},
        "crc":   {"A":2,"B":5,"C":5,"D":2,"F":0},
        "crpd":  {"A":0,"B":0,"C":3,"D":0,"F":13}
      }
    }
  ],
  "updated_at": "2026-05-05",
  "note": "Monthly snapshot of Tri-Covenant Watch state. One entry per month..."
}
```

Re-running `build_monthly_snapshot.py` in the same month overwrites that month's entry — guaranteeing exactly one snapshot per calendar month.

## Update cadence rationale

- **Monthly** strikes a balance between "platform feels alive" and "data quality stable."
- Treaty body review cycles span years; weekly snapshots would be noise.
- After a major collection wave (e.g. OCR Round N or new agency added), trigger an extra manual run.

## Verification checklist after each run

```bash
# Confirm sync MD5 across 3 platforms
for f in cross-platform.html cross-platform-en.html monthly-trend.html monthly-trend-en.html; do
  echo "$f:"
  md5 -q "婦女CEDAW監督平台/_public/$f"
  md5 -q "兒少權監督平台/_public/$f"
  md5 -q "CRPD監督平台/_public/$f"
done
# All 3 columns should match for each row.

# Confirm new month appended
jq '.snapshots | length, .snapshots[-1].month' \
  婦女CEDAW監督平台/data/cross_platform/monthly_snapshots.json
```

CC BY 4.0 · Wave 126 · 2026-05-05
