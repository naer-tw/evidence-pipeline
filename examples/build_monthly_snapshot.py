#!/usr/bin/env python3
"""build_monthly_snapshot.py — 月度快照 + 趨勢 JSON

Wave 125 / 2026-05-05
讀取三平台 DB 取得本月狀態(passages / 交織議題 / D 級數量),append 到
data/cross_platform/monthly_snapshots.json — 之後可繪趨勢圖。
不破壞既有資料,只 append 新月份。
"""
from __future__ import annotations
import json, sqlite3, sys, time
from pathlib import Path

PROJECTS = Path('/Users/coachyang/Documents/Claude/Projects')
DBS = {
    'cedaw': PROJECTS / '婦女CEDAW監督平台/data/cedaw.db',
    'crc':   PROJECTS / '兒少權監督平台/data/crw.db',
    'crpd':  PROJECTS / 'CRPD監督平台/data/crpd.db',
}
OUT_JSON = PROJECTS / '婦女CEDAW監督平台/data/cross_platform/monthly_snapshots.json'

# 3 個 anchor 交織議題對 cross-covenant comparison
INTERSECTIONAL = {
    'disabled_women':       ['身心障礙婦女', '障礙女性', '身障婦女', '身心障礙者女性'],
    'disabled_children':    ['身障兒少', '身心障礙兒童', '特教生', '身障青少年'],
    'reasonable_accommodation': ['合理調整', '合理之調整', 'reasonable accommodation'],
    'domestic_violence':    ['家庭暴力', '家暴', '親密關係暴力'],
    'lgbti':                ['LGBTI', 'LGBTQ', '跨性別', '多元性別', '性別認同'],
    'disabled_indigenous':  ['原住民身障', '原住民身心障礙'],
}


def passage_count(db_path, kws=None):
    if not db_path.exists():
        return 0
    try:
        con = sqlite3.connect(db_path)
        cur = con.cursor()
        if kws is None:
            return cur.execute("SELECT COUNT(*) FROM passage").fetchone()[0]
        like = ' OR '.join(['raw_text LIKE ?'] * len(kws))
        params = [f'%{k}%' for k in kws]
        return cur.execute(f"SELECT COUNT(*) FROM passage WHERE {like}", params).fetchone()[0]
    except Exception:
        return 0


def pi_score_distribution(db_path):
    """Return {A: n, B: n, C: n, D: n, F: n} based on build_pi_evidence_scorecard.score()"""
    if not db_path.exists():
        return {}
    sys.path.insert(0, str(PROJECTS / '婦女CEDAW監督平台/scripts'))
    try:
        from build_pi_evidence_scorecard import score, query_pi_stats
    except Exception:
        return {}
    try:
        con = sqlite3.connect(db_path)
        # Locate id column dynamically — could be issue_id or pi_id
        cols = [r[1] for r in con.execute("PRAGMA table_info(policy_issue)").fetchall()]
        id_col = 'issue_id' if 'issue_id' in cols else 'pi_id' if 'pi_id' in cols else None
        if not id_col: return {}
        ids = [r[0] for r in con.execute(f"SELECT {id_col} FROM policy_issue ORDER BY {id_col}")]
        dist = {'A':0, 'B':0, 'C':0, 'D':0, 'F':0}
        for pid in ids:
            stats = query_pi_stats(db_path, pid)
            if not stats:
                continue
            sc = score(stats)
            # Thresholds match build_pi_evidence_scorecard.grade()
            grade = ('A' if sc >= 70 else 'B' if sc >= 50 else
                     'C' if sc >= 30 else 'D' if sc >= 10 else 'F')
            dist[grade] += 1
        return dist
    except Exception:
        return {}


def main():
    today = time.strftime('%Y-%m-%d')
    month_key = time.strftime('%Y-%m')

    snapshot = {
        'date': today,
        'month': month_key,
        'totals': {plat: passage_count(db) for plat, db in DBS.items()},
        'intersectional': {
            iid: {plat: passage_count(db, kws) for plat, db in DBS.items()}
            for iid, kws in INTERSECTIONAL.items()
        },
        'pi_grades': {plat: pi_score_distribution(db) for plat, db in DBS.items()},
    }
    snapshot['totals']['ALL'] = sum(snapshot['totals'].values())

    # Load existing
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    if OUT_JSON.exists():
        try:
            existing = json.loads(OUT_JSON.read_text())
            if not isinstance(existing, dict) or 'snapshots' not in existing:
                existing = {'snapshots': []}
        except Exception:
            existing = {'snapshots': []}
    else:
        existing = {'snapshots': []}

    # Replace any same-month entry to keep one snapshot per month
    existing['snapshots'] = [s for s in existing['snapshots'] if s.get('month') != month_key]
    existing['snapshots'].append(snapshot)
    existing['snapshots'].sort(key=lambda s: s['month'])
    existing['updated_at'] = today
    existing['note'] = ('Monthly snapshot of Tri-Covenant Watch state. '
                        'One entry per month (re-running same month overwrites). '
                        'Appendable for time-series visualization.')

    OUT_JSON.write_text(json.dumps(existing, ensure_ascii=False, indent=2))
    print(f'✓ {OUT_JSON.name}: {len(existing["snapshots"])} snapshots, latest {month_key}')
    print(f'\n=== {month_key} Snapshot ===')
    print(f'  Totals: CEDAW {snapshot["totals"]["cedaw"]:,} / CRC {snapshot["totals"]["crc"]:,} / CRPD {snapshot["totals"]["crpd"]:,} = {snapshot["totals"]["ALL"]:,}')
    print(f'  Intersectional anchors:')
    for iid, counts in snapshot['intersectional'].items():
        print(f'    {iid:26s}  CEDAW {counts["cedaw"]:>4} / CRC {counts["crc"]:>4} / CRPD {counts["crpd"]:>4}')
    print(f'  PI grades:')
    for plat, dist in snapshot['pi_grades'].items():
        if dist:
            print(f'    {plat:6s}  {dict(dist)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
