#!/usr/bin/env python3
"""build_pi_evidence_scorecard.py — 三平台所有 PI 的證據強度評分表

Wave 114 / 2026-05-05
為每個 PI 計算 evidence strength score(0-100),根據:
  - 政府文件 passage 命中數(rel_issue_passage)
  - 倡議事件數(rel_issue_event)
  - 國際 CO 對應數(rel_issue_co)
  - 來源多元度(distinct issuing orgs)
  - 時間覆蓋(2007-2026 多少年有資料)

NGO 可看評分決定:
  - 高分(>70):證據充足,可直接做媒體 / 公聽會 / 倡議
  - 中分(30-70):需補強特定面向
  - 低分(<30):需先做基礎研究 / 公開要求
"""
from __future__ import annotations
import json, sqlite3, sys
from pathlib import Path

PROJECTS = Path('/Users/coachyang/Documents/Claude/Projects')
PLATFORMS = [
    {'id':'cedaw','short':'CEDAW','name':'婦女','color':'#4B2480',
     'db':PROJECTS / '婦女CEDAW監督平台/data/cedaw.db'},
    {'id':'crc','short':'CRC','name':'兒少','color':'#B5371F',
     'db':PROJECTS / '兒少權監督平台/data/crw.db'},
    {'id':'crpd','short':'CRPD','name':'身權','color':'#2D7059',
     'db':PROJECTS / 'CRPD監督平台/data/crpd.db'},
]
OUT = PROJECTS / '婦女CEDAW監督平台/_public/pi-evidence-scorecard.html'


def safe_int(v): return v if isinstance(v,int) else 0


def query_pi_stats(db, issue_id):
    if not db.exists():
        return None
    try:
        con = sqlite3.connect(db)
        cur = con.cursor()
        # passages linked
        passages = cur.execute("SELECT COUNT(*) FROM rel_issue_passage WHERE issue_id=?", (issue_id,)).fetchone()
        passages = passages[0] if passages else 0
        # events
        events = 0
        try:
            events = cur.execute("SELECT COUNT(*) FROM rel_issue_event WHERE issue_id=?", (issue_id,)).fetchone()[0]
        except Exception: pass
        # co
        cos = 0
        try:
            cos = cur.execute("SELECT COUNT(*) FROM rel_issue_co WHERE issue_id=?", (issue_id,)).fetchone()[0]
        except Exception: pass
        # distinct issuing orgs
        distinct_orgs = 0
        try:
            distinct_orgs = cur.execute("""
                SELECT COUNT(DISTINCT d.issuing_org)
                FROM rel_issue_passage rip
                JOIN passage p ON rip.passage_id = p.passage_id
                JOIN document_version dv ON p.version_id = dv.version_id
                JOIN document d ON dv.doc_id = d.doc_id
                WHERE rip.issue_id = ? AND d.issuing_org IS NOT NULL AND d.issuing_org != ''
            """, (issue_id,)).fetchone()[0]
        except Exception: pass
        # year coverage
        year_span = 0
        try:
            years = cur.execute("""
                SELECT DISTINCT d.year FROM rel_issue_passage rip
                JOIN passage p ON rip.passage_id = p.passage_id
                JOIN document_version dv ON p.version_id = dv.version_id
                JOIN document d ON dv.doc_id = d.doc_id
                WHERE rip.issue_id = ? AND d.year IS NOT NULL
            """, (issue_id,)).fetchall()
            year_span = len(set(y[0] for y in years if y[0]))
        except Exception: pass
        # title — detect schema: CEDAW/CRC use (issue_id, title_zh), CRPD uses (pi_id, title)
        title = ''
        try:
            cols = [r[1] for r in cur.execute("PRAGMA table_info(policy_issue)").fetchall()]
            id_col = 'issue_id' if 'issue_id' in cols else 'pi_id' if 'pi_id' in cols else None
            title_col = 'title_zh' if 'title_zh' in cols else 'title' if 'title' in cols else None
            if id_col and title_col:
                row = cur.execute(f"SELECT {title_col} FROM policy_issue WHERE {id_col}=?", (issue_id,)).fetchone()
                if row: title = row[0]
        except Exception: pass
        return {
            'issue_id': issue_id, 'title': title,
            'passages': passages, 'events': events, 'cos': cos,
            'distinct_orgs': distinct_orgs, 'year_span': year_span,
        }
    except Exception:
        return None


def score(stat):
    """0-100 score 計算法
    passages 0-40 / events 0-20 / cos 0-15 / distinct_orgs 0-15 / year_span 0-10
    """
    passages_score = min(40, stat['passages'] / 50 * 40)  # 50 段 = 滿分
    events_score = min(20, stat['events'] * 2)             # 10 件 = 滿分
    co_score = min(15, stat['cos'] * 1.5)                  # 10 段 = 滿分
    org_score = min(15, stat['distinct_orgs'] * 3)         # 5 機構 = 滿分
    year_score = min(10, stat['year_span'] * 0.7)          # ~14 年 = 滿分
    return round(passages_score + events_score + co_score + org_score + year_score)


def grade(s):
    if s >= 70: return ('A', '#2D5F3E', '高 - 可直接倡議')
    if s >= 50: return ('B', '#C68822', '中高 - 補強後可倡議')
    if s >= 30: return ('C', '#E65100', '中 - 需補特定面向')
    if s >= 10: return ('D', '#C2185B', '低 - 需先做基礎研究')
    return ('F', '#5C5C5C', '極低 - 需公開要求 / 田野')


def main():
    all_pis = {}
    for plat in PLATFORMS:
        if not plat['db'].exists():
            continue
        try:
            con = sqlite3.connect(plat['db'])
            # Detect id column: CEDAW/CRC use issue_id, CRPD uses pi_id
            cols = [r[1] for r in con.execute("PRAGMA table_info(policy_issue)").fetchall()]
            id_col = 'issue_id' if 'issue_id' in cols else 'pi_id' if 'pi_id' in cols else None
            if not id_col:
                continue
            pi_ids = [r[0] for r in con.execute(f"SELECT {id_col} FROM policy_issue ORDER BY {id_col}")]
        except Exception:
            continue
        for pi in pi_ids:
            stats = query_pi_stats(plat['db'], pi)
            if not stats: continue
            stats['platform'] = plat['id']
            stats['plat_short'] = plat['short']
            stats['plat_color'] = plat['color']
            stats['score'] = score(stats)
            stats['grade'], stats['grade_color'], stats['grade_label'] = grade(stats['score'])
            all_pis[(plat['id'], pi)] = stats

    # 按 score 降序
    rows_data = sorted(all_pis.values(), key=lambda x: -x['score'])

    # 統計
    by_grade = {'A':0,'B':0,'C':0,'D':0,'F':0}
    for r in rows_data: by_grade[r['grade']] += 1

    # HTML
    rows_html = []
    for r in rows_data:
        anchor_id = f'{r["plat_short"]}-{r["issue_id"]}'
        rows_html.append(
            f'<tr id="{anchor_id}" style="scroll-margin-top:80px;">'
            f'<td style="padding:10px 12px;text-align:center;background:{r["plat_color"]};color:#fff;font-weight:700;font-size:11px;">'
            f'{r["plat_short"]}</td>'
            f'<td style="padding:10px 12px;font-family:Inter,monospace;font-weight:700;color:{r["plat_color"]};">{r["issue_id"]}</td>'
            f'<td style="padding:10px 12px;font-size:13px;">{(r["title"] or "")[:50]}</td>'
            f'<td style="padding:10px 12px;text-align:center;font-family:Inter;font-weight:700;color:{r["grade_color"]};font-size:18px;">{r["score"]}</td>'
            f'<td style="padding:10px 12px;text-align:center;background:{r["grade_color"]};color:#fff;font-weight:700;">{r["grade"]}</td>'
            f'<td style="padding:10px 12px;font-size:11.5px;color:#5C5C5C;">{r["grade_label"]}</td>'
            f'<td style="padding:10px;text-align:right;font-family:Inter;font-size:12px;">{r["passages"]}</td>'
            f'<td style="padding:10px;text-align:right;font-family:Inter;font-size:12px;">{r["events"]}</td>'
            f'<td style="padding:10px;text-align:right;font-family:Inter;font-size:12px;">{r["cos"]}</td>'
            f'<td style="padding:10px;text-align:right;font-family:Inter;font-size:12px;">{r["distinct_orgs"]}</td>'
            f'<td style="padding:10px;text-align:right;font-family:Inter;font-size:12px;">{r["year_span"]}</td>'
            f'</tr>'
        )

    grade_summary = ' · '.join(
        f'<span style="background:#fff;padding:4px 10px;border-radius:12px;border:1px solid #DDD8CD;">'
        f'<strong style="color:{grade(70 if g=="A" else 50 if g=="B" else 30 if g=="C" else 10 if g=="D" else 0)[1]};">{g}</strong>: {by_grade[g]}'
        f'</span>'
        for g in ['A','B','C','D','F']
    )

    html_doc = f"""<!doctype html><html lang="zh-TW"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>三公約 PI 證據強度評分表</title>
<meta name="description" content="為三平台所有 PI 議題打分 — 證據愈強分數愈高。NGO 可看評分決定哪些 PI 可直接倡議、哪些需先研究。">
<style>
body {{ font-family: "Noto Sans TC", -apple-system, sans-serif; background: #FAFAF7; color: #1F1F1F; line-height: 1.65; margin: 0; }}
header {{ background: linear-gradient(135deg, #4B2480, #B5371F, #2D7059); color: #fff; padding: 28px 24px; text-align: center; }}
header h1 {{ font-family: "Noto Serif TC", serif; font-size: 26px; margin: 0 0 6px; }}
header p {{ font-size: 14px; max-width: 800px; margin: 6px auto 0; opacity: 0.95; line-height: 1.7; }}
nav {{ background: #fff; padding: 12px 24px; border-bottom: 1px solid #E8E3D6; }}
nav a {{ color: #4B2480; text-decoration: none; font-size: 13.5px; font-weight: 600; margin-right: 14px; }}
main {{ max-width: 1200px; margin: 24px auto; padding: 0 24px; }}
.intro {{ background: #ECE0F2; padding: 18px 22px; border-left: 4px solid #4B2480; border-radius: 0 6px 6px 0; margin-bottom: 24px; font-size: 13.5px; line-height: 1.75; }}
.summary {{ background: #fff; padding: 16px 20px; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.06); margin-bottom: 16px; font-size: 13px; }}
table {{ width: 100%; border-collapse: collapse; background: #fff; box-shadow: 0 1px 4px rgba(0,0,0,0.06); }}
th {{ background: #0E2238; color: #fff; padding: 12px; text-align: left; font-size: 12px; }}
td, th {{ border-bottom: 1px solid #E8E3D6; }}
tr:hover {{ background: #FAFAF7; }}
.method {{ background: #F1EFEA; padding: 18px 22px; border-radius: 6px; margin-top: 24px; font-size: 13px; }}
footer {{ background: #0E2238; color: #fff; padding: 20px; text-align: center; font-size: 12px; margin-top: 40px; }}
</style></head><body>
<header>
<h1>三公約 PI 證據強度評分表</h1>
<p>為三平台所有 PI 計算 0-100 證據強度分數,協助 NGO 排序倡議優先級<br>
共 {len(rows_data)} PI · 5 級 ABCDF · 5 維度評分</p>
</header>
<nav style="background:#fff;padding:12px 24px;border-bottom:1px solid #E8E3D6;">
<a href="cross-platform.html" style="color:#4B2480;text-decoration:none;font-size:13.5px;font-weight:600;margin-right:14px;">統合儀表板</a>
<a href="cross-platform-keywords.html" style="color:#4B2480;text-decoration:none;font-size:13.5px;font-weight:600;margin-right:14px;">📊 關鍵字比對</a>
<a href="crpd-coverage-diagnosis.html" style="color:#4B2480;text-decoration:none;font-size:13.5px;font-weight:600;margin-right:14px;">🔬 CRPD 覆蓋</a>
<a href="intersectional-topics.html" style="color:#4B2480;text-decoration:none;font-size:13.5px;font-weight:600;margin-right:14px;">🎯 交織議題</a>
<a href="cross-platform-frequency.html" style="color:#4B2480;text-decoration:none;font-size:13.5px;font-weight:600;margin-right:14px;">📈 詞頻時序</a>
<a href="cross-platform-search.html" style="color:#4B2480;text-decoration:none;font-size:13.5px;font-weight:600;margin-right:14px;">🔍 跨平台搜尋</a>
<span style="color:#1F1F1F;background:#ECE0F2;padding:5px 10px;border-radius:4px;font-size:13px;font-weight:700;border:1px solid #4B2480;">📊 PI 證據評分</span>
<a href="pi-evidence-scorecard-en.html" style="float:right;background:#4B2480;color:#fff;text-decoration:none;font-size:13px;font-weight:600;padding:5px 10px;border-radius:4px;">🌐 English</a>
</nav>
<main>
<div class="intro">
<strong>📋 NGO 倡議排序工具</strong><br>
本表為三平台所有 PI 議題打分(0-100),協助決定:
<ul style="font-size:13px;line-height:1.85;margin:8px 0 0;">
<li><strong>A 級(70-100)</strong>:證據強且來源多,可直接做媒體 / 公聽會 / 立委質詢</li>
<li><strong>B 級(50-69)</strong>:證據可用,但建議補強特定面向(例如年度資料)</li>
<li><strong>C 級(30-49)</strong>:中度證據,需研究補充特定面向</li>
<li><strong>D 級(10-29)</strong>:證據薄弱,需先做基礎研究 / 訪談</li>
<li><strong>F 級(0-9)</strong>:極弱,可能要先公開資訊請求 / 田野訪查</li>
</ul>
</div>

<div class="summary">
<strong>📊 評分分布:</strong> {grade_summary}
</div>

<table>
<thead><tr>
<th>平台</th><th>PI</th><th>議題</th>
<th style="text-align:center">分數</th><th style="text-align:center">等級</th><th>建議</th>
<th style="text-align:right">passage</th>
<th style="text-align:right">events</th>
<th style="text-align:right">CO</th>
<th style="text-align:right">orgs</th>
<th style="text-align:right">years</th>
</tr></thead>
<tbody>{''.join(rows_html)}</tbody>
</table>

<div class="method">
<strong>📐 5 維度評分計算法</strong><br>
總分 = passage 得分(0-40) + events(0-20) + CO(0-15) + 來源多元度(0-15) + 年度覆蓋(0-10)<br>
<ul style="font-size:13px;line-height:1.85;">
<li><strong>passage(40 分滿)</strong>:rel_issue_passage 命中 50 段 = 滿</li>
<li><strong>events(20 分滿)</strong>:rel_issue_event 連到 10 件倡議事件 = 滿</li>
<li><strong>CO(15 分滿)</strong>:rel_issue_co 連到 10 段國際結論性意見 = 滿</li>
<li><strong>來源多元度(15 分滿)</strong>:passage 來自 5 個不同 issuing_org = 滿</li>
<li><strong>年度覆蓋(10 分滿)</strong>:passage 涵蓋 14 年(2007-2020+) = 滿</li>
</ul>
</div>

</main>
<footer>Generated 2026-05-05 · Wave 114 · build_pi_evidence_scorecard.py</footer>
</body></html>"""

    OUT.write_text(html_doc)
    print(f'✓ {OUT}: {OUT.stat().st_size:,} bytes')
    print(f'\n=== 評分分布 ===')
    for g in ['A','B','C','D','F']: print(f'  {g}: {by_grade[g]}')
    print(f'\n=== Top 5 高分 PI ===')
    for r in rows_data[:5]:
        print(f'  {r["plat_short"]:6s} {r["issue_id"]} {r["title"][:30]:30s}  {r["score"]} ({r["grade"]})')
    print(f'\n=== Bottom 5 低分 PI(優先研究)===')
    for r in rows_data[-5:]:
        print(f'  {r["plat_short"]:6s} {r["issue_id"]} {r["title"][:30]:30s}  {r["score"]} ({r["grade"]})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
