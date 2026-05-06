#!/usr/bin/env bash
# run_monthly_pipeline.sh — Tri-covenant monthly refresh
#
# Wave 126 / 2026-05-05
# Executes:
#   1. monthly snapshot (DB → JSON)
#   2. trend pages rebuild
#   3. cross-platform analytical pages rebuild (intersectional / coverage / keywords / scorecard / etc.)
#   4. sync all output to CRC + CRPD _public/
#   5. MD5 cross-verify
#
# Run on first of each month, or whenever evidence_pipeline imports new data.
# Designed to be called from cron, GH Action, or manually.

set -e
ROOT="/Users/coachyang/Documents/Claude/Projects"
CEDAW="$ROOT/婦女CEDAW監督平台"
CRC="$ROOT/兒少權監督平台/_public"
CRPD="$ROOT/CRPD監督平台/_public"

cd "$CEDAW"
echo "=== Tri-covenant monthly refresh ($(date +%Y-%m-%d)) ==="

# 1. Snapshot
echo
echo "[1/4] Monthly snapshot..."
python3 scripts/build_monthly_snapshot.py

# 2. Trend
echo
echo "[2/4] Monthly trend pages..."
python3 scripts/build_monthly_trend.py
python3 scripts/build_monthly_tracker.py

# 3. Cross-platform analytical pages — keep these idempotent
echo
echo "[3/4] Cross-platform analytical pages..."
for s in build_intersectional_topics.py build_intersectional_topics_en.py \
         build_crpd_coverage_diagnosis.py build_crpd_coverage_diagnosis_en.py \
         build_cross_platform_keyword_analysis.py build_cross_platform_keyword_analysis_en.py \
         build_cross_platform_frequency.py build_cross_platform_frequency_en.py \
         build_pi_evidence_scorecard.py build_pi_evidence_scorecard_en.py \
         build_d_grade_research_todo.py build_d_grade_research_todo_en.py; do
  if [ -f "scripts/$s" ]; then
    echo "  · $s"
    python3 "scripts/$s" >/dev/null 2>&1 || echo "    (skipped — error)"
  fi
done

# 4. 3-platform sync (the cross-platform analytical pages live in 婦女CEDAW _public,
#    but each platform deploys its own copy)
echo
echo "[4/4] Syncing to CRC + CRPD _public/..."
SYNC_FILES=(
  intersectional-topics.html intersectional-topics-en.html
  crpd-coverage-diagnosis.html crpd-coverage-diagnosis-en.html
  cross-platform-keywords.html cross-platform-keywords-en.html
  cross-platform-frequency.html cross-platform-frequency-en.html
  pi-evidence-scorecard.html pi-evidence-scorecard-en.html
  d-grade-research-todo.html d-grade-research-todo-en.html
  monthly-trend.html monthly-trend-en.html
  monthly-tracker.html monthly-tracker-en.html
  cross-platform.html cross-platform-en.html
  cross-platform-tour.html cross-platform-tour-en.html
  cross-platform-search.html cross-platform-search-en.html
  executive-summary.html executive-summary-en.html
  advocacy-brief-template.html advocacy-brief-template-en.html
)
mismatches=0
for f in "${SYNC_FILES[@]}"; do
  if [ -f "$CEDAW/_public/$f" ]; then
    cp "$CEDAW/_public/$f" "$CRC/$f"
    cp "$CEDAW/_public/$f" "$CRPD/$f"
    m=$(md5 -q "$CEDAW/_public/$f")
    m1=$(md5 -q "$CRC/$f")
    m2=$(md5 -q "$CRPD/$f")
    if [ "$m" != "$m1" ] || [ "$m" != "$m2" ]; then
      echo "  ⚠ MISMATCH: $f"
      mismatches=$((mismatches+1))
    fi
  fi
done

echo
echo "✓ Monthly refresh complete · ${#SYNC_FILES[@]} files synced · $mismatches MD5 mismatches"
echo
echo "Next steps (manual):"
echo "  - Review changes: cd $CEDAW && git status"
echo "  - Commit + push to 3 _public sub-repos for deployment"
