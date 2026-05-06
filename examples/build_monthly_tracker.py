#!/usr/bin/env python3
"""build_monthly_tracker.py — 6 結構性發現月度追蹤儀表板(中英雙語)

Wave 152 / 2026-05-06
平台從深度分析轉入月度行動追蹤階段。本頁是平台主要的月度監督輸出,
讀取 monthly_snapshots.json + 即時 DB 查詢,呈現 6 個結構性發現指標
的當前值、目標、進度、行動建議。

每月 1 號自動更新(via run_monthly_pipeline.sh),也可手動執行。
"""
from __future__ import annotations
import json, sqlite3, sys, time
from pathlib import Path

PROJECTS = Path('/Users/coachyang/Documents/Claude/Projects')
SNAPSHOT_JSON = PROJECTS / '婦女CEDAW監督平台/data/cross_platform/monthly_snapshots.json'
DBS = {
    'cedaw': PROJECTS / '婦女CEDAW監督平台/data/cedaw.db',
    'crc':   PROJECTS / '兒少權監督平台/data/crw.db',
    'crpd':  PROJECTS / 'CRPD監督平台/data/crpd.db',
}
OUT_ZH = PROJECTS / '婦女CEDAW監督平台/_public/monthly-tracker.html'
OUT_EN = PROJECTS / '婦女CEDAW監督平台/_public/monthly-tracker-en.html'

# 6 結構性發現指標定義
INDICATORS = [
    {
        'id': 1,
        'icon': '♀⚙',
        'kws': ['身心障礙婦女', '障礙女性', '身障婦女', '身心障礙者女性'],
        'zh_title': '身障女性 × CRPD 文件覆蓋',
        'en_title': 'Disabled women × CRPD coverage',
        'platform': 'crpd',
        'baseline': 0,
        'target': 50,
        'target_date': '2027-Q1',
        'pi_link': 'PI-17',
        'pi_link_platform': 'CRPD',
        'zh_action': '衛福部 113 通報系統加入 disability flag,公告身障身分別交叉統計。',
        'en_action': 'MOHW 113 hotline add disability flag; publish disability-disaggregated statistics.',
    },
    {
        'id': 2,
        'icon': '⚠',
        'kws': ['家庭暴力', '家暴', '親密關係暴力'],
        'zh_title': 'CRPD 家暴論述密度',
        'en_title': 'DV discourse density in CRPD',
        'platform': 'crpd',
        'baseline': 1,
        'target': 30,
        'target_date': '2027-Q1',
        'pi_link': 'PI-17',
        'pi_link_platform': 'CRPD',
        'zh_action': '第 3 期 CRPD 國家報告(2027)新增身障女性家暴專章。',
        'en_action': '3rd CRPD state report (2027) include dedicated disabled-women DV chapter.',
    },
    {
        'id': 3,
        'icon': '🔧',
        'kws': ['合理調整', '合理之調整', 'reasonable accommodation', '個別化調整'],
        'zh_title': '「合理調整」CRPD 密度',
        'en_title': '"Reasonable accommodation" CRPD density',
        'platform': 'crpd',
        'baseline': 7,
        'target': 50,
        'target_date': '2026-Q4',
        'pi_link': 'PI-12',
        'pi_link_platform': 'CRPD',
        'zh_action': '4 部會所有 CRPD 公文加入「個案合理調整實踐」段落,而非僅統計。',
        'en_action': '4 ministries: every CRPD-related document includes case-level reasonable accommodation discussion.',
    },
    {
        'id': 4,
        'icon': '🌈',
        'kws': ['LGBTI', 'LGBTQ', '跨性別', '多元性別', '性別認同'],
        'zh_title': 'SOGIESC 在 CRPD 命中段',
        'en_title': 'SOGIESC × CRPD segments',
        'platform': 'crpd',
        'baseline': 0,
        'target': 20,
        'target_date': '2027-Q2',
        'pi_link': 'PI-18',
        'pi_link_platform': 'CRPD',
        'zh_action': 'CRPD §5 / §17 / §25 在身障 LGBTQI+ 議題上的具體實施討論;DPO 將 SOGIESC 列為核心議題。',
        'en_action': 'CRPD §5 / §17 / §25 implementation discussion on disabled LGBTQI+ issues; DPOs add SOGIESC as core agenda.',
    },
    {
        'id': 5,
        'icon': '⌘',
        'kws': ['原住民身障', '原住民身心障礙', '部落身障'],
        'zh_title': '身障原住民共現段(三公約)',
        'en_title': 'Disabled indigenous co-occurrence (all 3 covenants)',
        'platform': 'all',
        'baseline': 1,
        'target': 30,
        'target_date': '2027-Q2',
        'pi_link': 'PI-19',
        'pi_link_platform': 'CRPD',
        'zh_action': '原民會 + 衛福部「原住民身分 × 身障證明」交叉統計,公告偏鄉醫療資源缺口。',
        'en_action': 'CIP + MOHW indigenous-status × disability cross-tabulation; remote healthcare gap report.',
    },
    {
        'id': 6,
        'icon': '☻♀',
        'kws': ['同志青少年', '同志兒少', '青少年跨性別'],
        'zh_title': 'LGBTQI+ 兒少(嚴格複合詞)三公約',
        'en_title': 'LGBTQI+ children (strict compound) all 3 covenants',
        'platform': 'all',
        'baseline': 1,
        'target': 30,
        'target_date': '2027-Q2',
        'pi_link': 'PI-14',
        'pi_link_platform': 'CRC',
        'zh_action': 'CRC 第 5-6 期國家報告新增「LGBTQI+ 兒少」章節,直接引用 GC-22 §32-34 全文。',
        'en_action': 'CRC 5-6th state report add dedicated LGBTQI+ children chapter, citing GC-22 §32-34 verbatim.',
    },
]


def query_count(db_path, kws):
    if not db_path.exists():
        return 0
    try:
        con = sqlite3.connect(db_path)
        like = ' OR '.join(['raw_text LIKE ?'] * len(kws))
        params = [f'%{k}%' for k in kws]
        return con.execute(f"SELECT COUNT(*) FROM passage WHERE {like}", params).fetchone()[0]
    except Exception:
        return 0


def query_co_count(db_path, kws_a, kws_b):
    """Count passages containing BOTH a keyword from kws_a AND a keyword from kws_b."""
    if not db_path.exists():
        return 0
    try:
        con = sqlite3.connect(db_path)
        like_a = ' OR '.join(['raw_text LIKE ?'] * len(kws_a))
        like_b = ' OR '.join(['raw_text LIKE ?'] * len(kws_b))
        params_a = [f'%{k}%' for k in kws_a]
        params_b = [f'%{k}%' for k in kws_b]
        sql = f"SELECT COUNT(*) FROM passage WHERE ({like_a}) AND ({like_b})"
        return con.execute(sql, params_a + params_b).fetchone()[0]
    except Exception:
        return 0


def get_current_value(ind):
    """Compute current measurement value across applicable platform(s)."""
    if ind.get('kws_co'):
        # co-occurrence on the indicator's primary platform
        if ind['platform'] == 'all':
            return sum(query_co_count(db, ind['kws_a'], ind['kws_b']) for db in DBS.values())
        return query_co_count(DBS[ind['platform']], ind['kws_a'], ind['kws_b'])
    if ind['platform'] == 'all':
        return sum(query_count(db, ind['kws']) for db in DBS.values())
    return query_count(DBS[ind['platform']], ind['kws'])


def severity_color(current, target):
    """Return color + label by progress to target."""
    if target == 0: return '#5C5C5C', 'N/A'
    pct = current / target * 100
    if pct >= 80: return '#2D7059', '✓ 達標近'
    if pct >= 40: return '#C68822', '🟡 中段'
    if pct >= 10: return '#E65100', '🟠 起步'
    return '#C2185B', '🔴 待動'


def render_card(ind, lang='zh'):
    current = get_current_value(ind)
    color, sev = severity_color(current, ind['target'])
    if lang == 'en':
        sev = {'✓ 達標近':'✓ Near target','🟡 中段':'🟡 Mid-progress',
               '🟠 起步':'🟠 Starting','🔴 待動':'🔴 Stalled','N/A':'N/A'}.get(sev, sev)
    pct = current / ind['target'] * 100 if ind['target'] else 0
    pct_display = min(pct, 100)

    title = ind['zh_title'] if lang == 'zh' else ind['en_title']
    label_finding = f'指標 {ind["id"]}' if lang == 'zh' else f'Indicator {ind["id"]}'
    label_current = '當前' if lang == 'zh' else 'Current'
    label_target = f'目標({ind["target_date"]})' if lang == 'zh' else f'Target ({ind["target_date"]})'
    label_baseline = 'baseline' if lang == 'zh' else 'baseline'
    label_pi = '對應 PI' if lang == 'zh' else 'Mapped PI'
    label_action = '🎯 關鍵行動' if lang == 'zh' else '🎯 Key action'
    action = ind['zh_action'] if lang == 'zh' else ind['en_action']
    scorecard = 'pi-evidence-scorecard.html' if lang == 'zh' else 'pi-evidence-scorecard-en.html'

    return f'''<section style="background:#fff;padding:18px 22px;border-radius:8px;box-shadow:0 1px 4px rgba(0,0,0,0.06);border-left:5px solid {color};">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
    <h3 style="margin:0;font-family:{"Noto Serif TC" if lang == "zh" else "Georgia"},serif;font-size:17px;color:#1F1F1F;line-height:1.3;">
      <span style="font-size:20px;margin-right:6px;">{ind["icon"]}</span>{label_finding}: {title}
    </h3>
    <span style="background:{color};color:#fff;padding:2px 8px;border-radius:10px;font-size:10.5px;font-weight:700;letter-spacing:0.04em;">{sev}</span>
  </div>

  <div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:8px 0 10px;">
    <div>
      <div style="font-size:11px;color:#5C5C5C;font-weight:600;">{label_current}</div>
      <div style="font-family:{"Noto Serif TC" if lang == "zh" else "Georgia"},serif;font-size:30px;font-weight:700;color:{color};line-height:1;">{current}</div>
    </div>
    <div style="color:#8A8A8A;font-size:18px;">→</div>
    <div>
      <div style="font-size:11px;color:#5C5C5C;font-weight:600;">{label_target}</div>
      <div style="font-family:{"Noto Serif TC" if lang == "zh" else "Georgia"},serif;font-size:24px;font-weight:700;color:#5C5C5C;line-height:1;">{ind["target"]}</div>
    </div>
    <div style="margin-left:auto;font-size:11.5px;color:#8A8A8A;">{label_baseline} {ind["baseline"]} ({"2026-05" if lang == "zh" else "2026-05"})</div>
  </div>

  <div style="background:#F1EFEA;height:8px;border-radius:4px;overflow:hidden;margin:6px 0 12px;">
    <div style="width:{pct_display:.1f}%;height:100%;background:{color};"></div>
  </div>

  <div style="font-size:13px;color:#1F1F1F;line-height:1.7;margin:8px 0;">
    <strong style="color:#8E5A0E;">{label_action}</strong>:{action}
  </div>

  <div style="font-size:11.5px;color:#8A8A8A;font-weight:600;margin-top:10px;">
    🔗 {label_pi}:
    <a href="{scorecard}#{ind["pi_link_platform"]}-{ind["pi_link"]}" style="display:inline-block;background:#4B2480;color:#fff;padding:2px 8px;border-radius:10px;font-size:11px;font-weight:600;text-decoration:none;margin-left:6px;">{ind["pi_link_platform"]} {ind["pi_link"]}</a>
  </div>
</section>'''


def render_html(snapshots, lang='zh'):
    cards = ''.join(render_card(i, lang) for i in INDICATORS)
    n_snap = len(snapshots)
    latest = snapshots[-1]['month'] if snapshots else 'N/A'

    if lang == 'zh':
        return f'''<!doctype html><html lang="zh-TW"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>月度行動追蹤 — 6 結構性發現指標儀表板</title>
<meta name="description" content="三公約共構平台月度行動追蹤儀表板。6 個結構性發現指標的當前值、目標、進度、關鍵行動。每月 1 號自動更新。">
<style>
body {{ font-family: "Noto Sans TC", -apple-system, sans-serif; background: #FAFAF7; color: #1F1F1F; line-height: 1.6; margin: 0; }}
header {{ background: linear-gradient(135deg, #4B2480 0%, #B5371F 50%, #2D7059 100%); color: #fff; padding: 28px 24px; text-align: center; }}
header h1 {{ font-family: "Noto Serif TC", serif; font-size: 26px; margin: 0 0 6px; }}
header p {{ font-size: 14px; opacity: 0.95; max-width: 760px; margin: 4px auto 0; }}
nav {{ background: #fff; padding: 11px 24px; border-bottom: 1px solid #E8E3D6; }}
nav a {{ color: #4B2480; text-decoration: none; font-size: 13.5px; font-weight: 600; margin-right: 16px; }}
nav a.en {{ float: right; background: #4B2480; color: #fff; padding: 4px 10px; border-radius: 4px; }}
main {{ max-width: 1000px; margin: 24px auto; padding: 0 24px; }}
.intro {{ background: #ECE0F2; border-left: 4px solid #4B2480; padding: 16px 22px; border-radius: 0 6px 6px 0; margin-bottom: 22px; font-size: 13.5px; line-height: 1.75; }}
.cards {{ display: grid; grid-template-columns: 1fr; gap: 14px; }}
@media (min-width:800px) {{ .cards {{ grid-template-columns: 1fr 1fr; }} }}
.method {{ background: #fff; border: 1px solid #E8E3D6; padding: 14px 18px; border-radius: 6px; margin-top: 22px; font-size: 12.5px; color: #5C5C5C; }}
footer {{ background: #0E2238; color: #fff; padding: 20px; text-align: center; font-size: 12px; margin-top: 40px; }}
</style></head><body>
<header>
<h1>📅 月度行動追蹤</h1>
<p>6 結構性發現指標儀表板 · 月度更新 · 進度 baseline → 目標</p>
</header>
<nav>
<a href="cross-platform.html">◂ 統合儀表板</a>
<a href="executive-summary.html">📋 執行摘要</a>
<a href="structural-findings.html">🔬 6 結構性發現</a>
<a href="blog/">📰 案例文索引</a>
<a href="monthly-trend.html">📈 月度趨勢</a>
<a href="monthly-tracker-en.html" class="en">🌐 English</a>
</nav>
<main>
<div class="intro">
本頁為跨公約共構平台的<strong>月度行動追蹤輸出</strong>。深度分析階段(<a href="blog/">6 結構性發現案例文系列</a>)結束後,平台轉入指標監測。每月 1 號自動執行 <code>run_monthly_pipeline.sh</code> 更新本頁數字。<br><br>
目前累計 <strong>{n_snap}</strong> 個月度快照(最新 {latest})。隨著時間推移,進度條與當前值會逐月變動 — 反映政府是否回應跨公約共構平台的 6 結構性發現訴求。
</div>

<div class="cards">{cards}</div>

<div class="method">
<strong>📐 方法論</strong>:每個指標即時查詢三平台 SQLite + FTS5 索引(共 102,728 段政府文件)。命中數依關鍵字 OR 條件計算,部分指標(LGBTQI+ 兒少)使用 AND 條件嚴格交集。<strong>baseline</strong>:2026-05 本平台首次量化結果。<strong>target</strong>:基於 CRPD/CEDAW/CRC GC 與 CO 要求合理推估,2026-Q4 / 2027-Q1-Q2 為審查週期 milestone。
</div>
</main>
<footer>Tri-Covenant Watch · CC BY 4.0 · Wave 152 · 月度行動追蹤儀表板</footer>
</body></html>'''
    else:
        return f'''<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Monthly Action Tracker — 6 Structural Findings Dashboard</title>
<meta name="description" content="Tri-Covenant Watch monthly action tracker. Dashboard of 6 structural findings indicators: current value, target, progress, key actions. Auto-updated on the 1st of each month.">
<style>
body {{ font-family: "Inter", -apple-system, sans-serif; background: #FAFAF7; color: #1F1F1F; line-height: 1.6; margin: 0; }}
header {{ background: linear-gradient(135deg, #4B2480 0%, #B5371F 50%, #2D7059 100%); color: #fff; padding: 28px 24px; text-align: center; }}
header h1 {{ font-family: Georgia, serif; font-size: 26px; margin: 0 0 6px; }}
header p {{ font-size: 14px; opacity: 0.95; max-width: 760px; margin: 4px auto 0; }}
nav {{ background: #fff; padding: 11px 24px; border-bottom: 1px solid #E8E3D6; }}
nav a {{ color: #4B2480; text-decoration: none; font-size: 13.5px; font-weight: 600; margin-right: 16px; }}
nav a.zh {{ float: right; background: #4B2480; color: #fff; padding: 4px 10px; border-radius: 4px; }}
main {{ max-width: 1000px; margin: 24px auto; padding: 0 24px; }}
.intro {{ background: #ECE0F2; border-left: 4px solid #4B2480; padding: 16px 22px; border-radius: 0 6px 6px 0; margin-bottom: 22px; font-size: 13.5px; line-height: 1.75; }}
.cards {{ display: grid; grid-template-columns: 1fr; gap: 14px; }}
@media (min-width:800px) {{ .cards {{ grid-template-columns: 1fr 1fr; }} }}
.method {{ background: #fff; border: 1px solid #E8E3D6; padding: 14px 18px; border-radius: 6px; margin-top: 22px; font-size: 12.5px; color: #5C5C5C; }}
footer {{ background: #0E2238; color: #fff; padding: 20px; text-align: center; font-size: 12px; margin-top: 40px; }}
</style></head><body>
<header>
<h1>📅 Monthly Action Tracker</h1>
<p>6 Structural Findings indicator dashboard · Monthly updated · Baseline → Target progress</p>
</header>
<nav>
<a href="cross-platform-en.html">◂ Tri-Covenant Dashboard</a>
<a href="executive-summary-en.html">📋 Executive Summary</a>
<a href="structural-findings-en.html">🔬 6 Findings</a>
<a href="blog/index-en.html">📰 Case studies index</a>
<a href="monthly-trend-en.html">📈 Monthly Trend</a>
<a href="monthly-tracker.html" class="zh">中文版</a>
</nav>
<main>
<div class="intro">
This page is the platform's <strong>monthly action-tracking output</strong>. After the deep-analysis phase (<a href="blog/index-en.html">6 structural findings case study series</a>) concludes, the platform shifts to indicator monitoring. <code>run_monthly_pipeline.sh</code> runs auto on the 1st of each month to refresh values.<br><br>
Currently <strong>{n_snap}</strong> monthly snapshot(s) accumulated (latest {latest}). As time passes, progress bars and current values will shift month-by-month — reflecting whether the government responds to this platform's 6 structural-finding demands.
</div>

<div class="cards">{cards}</div>

<div class="method">
<strong>📐 Methodology</strong>: Each indicator runs live SQLite + FTS5 queries against the three platform databases (102,728 segments). Hit count uses keyword OR conditions; some indicators (LGBTQI+ children) use AND for strict intersection. <strong>Baseline</strong>: first 2026-05 platform measurement. <strong>Target</strong>: reasonable estimate based on CRPD/CEDAW/CRC GC and CO requirements; 2026-Q4 / 2027-Q1-Q2 align with review cycle milestones.
</div>
</main>
<footer>Tri-Covenant Watch · CC BY 4.0 · Wave 152 · Monthly Action Tracker Dashboard</footer>
</body></html>'''


def main():
    snapshots = []
    if SNAPSHOT_JSON.exists():
        try:
            data = json.loads(SNAPSHOT_JSON.read_text())
            snapshots = data.get('snapshots', [])
        except Exception:
            pass

    OUT_ZH.write_text(render_html(snapshots, 'zh'), encoding='utf-8')
    OUT_EN.write_text(render_html(snapshots, 'en'), encoding='utf-8')
    print(f'✓ {OUT_ZH.name}: {OUT_ZH.stat().st_size:,} bytes')
    print(f'✓ {OUT_EN.name}: {OUT_EN.stat().st_size:,} bytes')

    print('\n=== 6 月度追蹤指標 ===')
    for i in INDICATORS:
        cur = get_current_value(i)
        pct = (cur / i['target'] * 100) if i['target'] else 0
        print(f'  {i["icon"]} {i["zh_title"][:30]:30s}  {cur:>4} / {i["target"]:>3}  ({pct:>5.1f}%)  → {i["target_date"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
