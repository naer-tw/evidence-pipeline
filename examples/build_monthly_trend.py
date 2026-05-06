#!/usr/bin/env python3
"""build_monthly_trend.py — 月度趨勢視覺化頁(中英雙語)

Wave 125 / 2026-05-05
讀取 monthly_snapshots.json,產出趨勢頁:
- 三平台總段數成長 SVG
- 6 交織議題月度數值表
- PI 評級分布趨勢

如果只 1 個月份,單點顯示「baseline」並提示之後會展開趨勢線。
"""
from __future__ import annotations
import json, sys
from pathlib import Path

PROJECTS = Path('/Users/coachyang/Documents/Claude/Projects')
SNAPSHOT_JSON = PROJECTS / '婦女CEDAW監督平台/data/cross_platform/monthly_snapshots.json'
OUT_ZH = PROJECTS / '婦女CEDAW監督平台/_public/monthly-trend.html'
OUT_EN = PROJECTS / '婦女CEDAW監督平台/_public/monthly-trend-en.html'

PLATFORMS = [
    ('cedaw', 'CEDAW', '婦女', '#4B2480'),
    ('crc',   'CRC',   '兒少', '#B5371F'),
    ('crpd',  'CRPD',  '身障', '#2D7059'),
]

# Wave milestones — Wave 142 timeline (2026)
# Each entry: (wave_number, ymd, zh_label, en_label)
WAVE_MILESTONES = [
    (100, '2026-05-01', '管線基礎', 'Pipeline foundation'),
    (105, '2026-05-02', '8 共通關鍵字 + 合理調整悖論', '8 keywords + RA paradox'),
    (110, '2026-05-03', 'PI 評分公式 5 維', 'PI scoring 5-dim formula'),
    (116, '2026-05-04', '英文版開始', 'EN platform pack starts'),
    (122, '2026-05-04', '10 EN 頁齊備', '10 EN pages complete'),
    (124, '2026-05-05', '執行摘要 1 頁紙', 'Executive Summary 1-pager'),
    (127, '2026-05-05', '結構性盲點 PI-17/18/19', 'Blind-spot PIs added'),
    (130, '2026-05-05', '3 層導覽 chip→anchor→detail', '3-layer navigation'),
    (133, '2026-05-05', '6 結構性發現視覺化', 'Structural Findings dashboard'),
    (139, '2026-05-05', 'About / 方法論', 'About + methodology'),
    (140, '2026-05-05', '複製指南 DEVELOPER_GUIDE', 'Replication guide'),
]

INTERSECTIONAL_LABELS = {
    'disabled_women':        ('身障女性', 'Disabled women'),
    'disabled_children':     ('身障兒少', 'Disabled children'),
    'reasonable_accommodation': ('合理調整', 'Reasonable accommodation'),
    'domestic_violence':     ('家庭暴力', 'Domestic violence'),
    'lgbti':                 ('LGBTI', 'LGBTI'),
    'disabled_indigenous':   ('身障原住民', 'Disabled indigenous'),
}


def render_growth_svg(snapshots, max_height=180):
    """SVG line chart of platform totals over snapshots."""
    if not snapshots:
        return '<p style="color:#8A8A8A">尚無資料</p>'
    months = [s['month'] for s in snapshots]
    n = len(months)
    W = 760
    H = max_height + 70
    M = {'top': 30, 'right': 70, 'bottom': 40, 'left': 70}
    inner_w = W - M['left'] - M['right']
    inner_h = max_height
    max_val = max(s['totals'][p[0]] for s in snapshots for p in PLATFORMS) or 1

    # x positions: if 1 snapshot, center it; else evenly spread
    def x_pos(i):
        if n == 1: return M['left'] + inner_w / 2
        return M['left'] + i / (n - 1) * inner_w
    def y_pos(v):
        return M['top'] + inner_h - (v / max_val) * inner_h

    parts = [f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" style="background:#FAFAF7;border-radius:6px;">']
    # Y grid
    for i in range(5):
        v = max_val * i / 4
        y = y_pos(v)
        parts.append(f'<line x1="{M["left"]}" y1="{y}" x2="{W-M["right"]}" y2="{y}" stroke="#E8E3D6" stroke-dasharray="2,2"/>')
        parts.append(f'<text x="{M["left"]-8}" y="{y+3}" text-anchor="end" font-size="10" fill="#5C5C5C">{int(v):,}</text>')
    # X labels
    for i, m in enumerate(months):
        x = x_pos(i)
        parts.append(f'<text x="{x}" y="{H-M["bottom"]+18}" text-anchor="middle" font-size="10" fill="#5C5C5C">{m}</text>')
    # Lines per platform
    for plat_id, short, _zh, color in PLATFORMS:
        path_d = ''
        for i, s in enumerate(snapshots):
            v = s['totals'][plat_id]
            x = x_pos(i); y = y_pos(v)
            cmd = 'M' if path_d == '' else 'L'
            path_d += f'{cmd}{x:.1f},{y:.1f}'
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"/>')
            if n == 1 or i == n - 1:
                parts.append(f'<text x="{x+8}" y="{y+4}" font-size="10" fill="{color}" font-weight="700">{short}: {v:,}</text>')
        if n >= 2:
            parts.append(f'<path d="{path_d}" stroke="{color}" stroke-width="2.5" fill="none"/>')
    parts.append('</svg>')
    return '\n'.join(parts)


def render_intersectional_table(snapshots, lang='zh'):
    if not snapshots:
        return ''
    latest = snapshots[-1]
    rows = []
    for iid, (zh, en) in INTERSECTIONAL_LABELS.items():
        label = zh if lang == 'zh' else en
        counts = latest['intersectional'][iid]
        # Trend hint
        if len(snapshots) >= 2:
            prev = snapshots[-2]['intersectional'].get(iid, {})
            deltas = []
            for p in ['cedaw', 'crc', 'crpd']:
                d = counts[p] - prev.get(p, 0)
                if d == 0: deltas.append('—')
                elif d > 0: deltas.append(f'+{d}')
                else: deltas.append(str(d))
            trend = ' / '.join(deltas)
        else:
            trend = '—' if lang == 'zh' else 'baseline'
        rows.append(f'<tr><td>{label}</td><td style="text-align:center;color:#4B2480;font-weight:700">{counts["cedaw"]}</td>'
                    f'<td style="text-align:center;color:#B5371F;font-weight:700">{counts["crc"]}</td>'
                    f'<td style="text-align:center;color:#2D7059;font-weight:700">{counts["crpd"]}</td>'
                    f'<td style="text-align:center;font-size:11px;color:#8A8A8A">{trend}</td></tr>')
    return ''.join(rows)


def render_pi_grades(snapshots, lang='zh'):
    if not snapshots:
        return ''
    latest = snapshots[-1]['pi_grades']
    cards = []
    for plat_id, short, zh, color in PLATFORMS:
        dist = latest.get(plat_id) or {}
        if not dist: continue
        total = sum(dist.values())
        bars = ''
        for grade, count in [('A', dist.get('A',0)), ('B', dist.get('B',0)),
                             ('C', dist.get('C',0)), ('D', dist.get('D',0)),
                             ('F', dist.get('F',0))]:
            if total == 0: pct = 0
            else: pct = count / total * 100
            grade_color = {'A':'#2D7059','B':'#5C8B3E','C':'#C68822','D':'#E65100','F':'#C2185B'}[grade]
            bars += (f'<div style="display:flex;align-items:center;gap:8px;margin:3px 0;font-size:12px;">'
                     f'<span style="width:14px;color:{grade_color};font-weight:700">{grade}</span>'
                     f'<div style="flex:1;height:14px;background:#E8E3D6;border-radius:3px;overflow:hidden;">'
                     f'<div style="width:{pct:.1f}%;height:100%;background:{grade_color};"></div></div>'
                     f'<span style="width:30px;text-align:right;color:#5C5C5C">{count}</span></div>')
        name = (short + ('('+zh+')') if lang == 'zh' else short)
        cards.append(f'<div style="background:#fff;padding:14px 16px;border-radius:6px;border-left:4px solid {color};">'
                     f'<h4 style="margin:0 0 6px;color:{color};font-size:14px">{name} · {total} PI</h4>{bars}</div>')
    return f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:14px 0;">{"".join(cards)}</div>'


def render_wave_timeline(lang='zh'):
    """Wave milestone horizontal timeline — Wave 142."""
    if not WAVE_MILESTONES:
        return ''
    waves = [m[0] for m in WAVE_MILESTONES]
    w_min, w_max = min(waves), max(waves)
    if w_max == w_min:
        return ''

    W = 760
    H = 130
    M = {'top': 28, 'bottom': 52, 'left': 30, 'right': 30}
    inner_w = W - M['left'] - M['right']
    axis_y = M['top'] + 22

    parts = [f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" style="background:#FAFAF7;border-radius:6px;">']
    # Title
    title = '🌊 Wave 里程碑時間軸' if lang == 'zh' else '🌊 Wave Milestones Timeline'
    parts.append(f'<text x="{M["left"]}" y="18" font-size="13" font-weight="700" fill="#4B2480" font-family="{"Noto Serif TC" if lang == "zh" else "Georgia"}">{title}</text>')
    # Horizontal axis
    parts.append(f'<line x1="{M["left"]}" y1="{axis_y}" x2="{W-M["right"]}" y2="{axis_y}" stroke="#8A8A8A" stroke-width="1.5"/>')
    # Marker per milestone
    for i, (wave, ymd, zh_label, en_label) in enumerate(WAVE_MILESTONES):
        x = M['left'] + (wave - w_min) / (w_max - w_min) * inner_w
        label = zh_label if lang == 'zh' else en_label
        # Alternate label position above / below to avoid overlap
        above = (i % 2 == 0)
        ly = axis_y - 8 if above else axis_y + 18
        wy = axis_y - 22 if above else axis_y + 38
        # Color gradient from purple → red → green based on wave#
        if wave < 115: color = '#4B2480'
        elif wave < 130: color = '#B5371F'
        else: color = '#2D7059'
        parts.append(f'<circle cx="{x:.1f}" cy="{axis_y}" r="5" fill="{color}"/>')
        # Wave number label
        parts.append(f'<text x="{x:.1f}" y="{wy}" text-anchor="middle" font-size="10" font-weight="700" fill="{color}" font-family="Inter">W{wave}</text>')
        # Description
        parts.append(f'<text x="{x:.1f}" y="{ly}" text-anchor="middle" font-size="9" fill="#5C5C5C" font-family="{"Noto Sans TC" if lang == "zh" else "Inter"}">{label[:14]}</text>')

    # Legend
    legend_y = H - 10
    legend_label = '紫=管線/分析 · 紅=雙語/盲點 · 綠=導覽/對外' if lang == 'zh' else 'Purple=Pipeline/Analysis · Red=Bilingual/Blind-spots · Green=Navigation/Outward'
    parts.append(f'<text x="{M["left"]}" y="{legend_y}" font-size="10" fill="#8A8A8A" font-family="{"Noto Sans TC" if lang == "zh" else "Inter"}">{legend_label}</text>')
    parts.append('</svg>')
    return '\n'.join(parts)


def main():
    if not SNAPSHOT_JSON.exists():
        print(f'❌ {SNAPSHOT_JSON} not found — run build_monthly_snapshot.py first')
        return 1
    data = json.loads(SNAPSHOT_JSON.read_text())
    snapshots = data.get('snapshots', [])
    n = len(snapshots)
    latest_month = snapshots[-1]['month'] if snapshots else 'N/A'

    growth_svg = render_growth_svg(snapshots)
    wave_timeline_zh = render_wave_timeline('zh')
    wave_timeline_en = render_wave_timeline('en')
    int_rows_zh = render_intersectional_table(snapshots, 'zh')
    int_rows_en = render_intersectional_table(snapshots, 'en')
    pi_zh = render_pi_grades(snapshots, 'zh')
    pi_en = render_pi_grades(snapshots, 'en')

    note_zh = (f'目前累計 <strong>{n}</strong> 個月度快照(最新 {latest_month})。'
               '繼續每月執行 build_monthly_snapshot.py,趨勢線會逐月延伸。')
    note_en = (f'Currently <strong>{n}</strong> monthly snapshot(s) accumulated (latest {latest_month}). '
               'Run build_monthly_snapshot.py each month — the trend line will extend automatically.')

    # ZH
    OUT_ZH.write_text(f"""<!doctype html><html lang="zh-TW"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>三公約共構平台月度趨勢 — 跨平台</title>
<meta name="description" content="三公約共構平台每月快照趨勢:總段數成長、6 交織議題月度變化、PI 評級分布演進。">
<style>
body {{ font-family: "Noto Sans TC", -apple-system, sans-serif; background: #FAFAF7; color: #1F1F1F; line-height: 1.65; margin: 0; }}
header {{ background: linear-gradient(135deg, #4B2480 0%, #B5371F 50%, #2D7059 100%); color: #fff; padding: 28px 24px; text-align: center; }}
header h1 {{ font-family: "Noto Serif TC", serif; font-size: 26px; margin: 0 0 6px; }}
nav {{ background: #fff; padding: 12px 24px; border-bottom: 1px solid #E8E3D6; }}
nav a {{ color: #4B2480; text-decoration: none; font-size: 13.5px; font-weight: 600; margin-right: 16px; }}
nav a.en {{ float: right; background: #4B2480; color: #fff; padding: 4px 10px; border-radius: 4px; }}
main {{ max-width: 1000px; margin: 24px auto; padding: 0 24px; }}
.intro {{ background: #ECE0F2; padding: 18px 22px; border-left: 4px solid #4B2480; border-radius: 0 6px 6px 0; margin-bottom: 22px; font-size: 13.5px; }}
h2 {{ font-family: "Noto Serif TC", serif; color: #1F1F1F; border-bottom: 2px solid #4B2480; padding-bottom: 6px; margin: 28px 0 14px; font-size: 19px; }}
table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); overflow: hidden; font-size: 13.5px; }}
th {{ background: #0E2238; color: #fff; padding: 10px 14px; text-align: left; }}
td {{ padding: 10px 14px; border-top: 1px solid #E8E3D6; }}
.svg-wrap {{ background: #fff; padding: 14px; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); overflow-x: auto; }}
footer {{ background: #0E2238; color: #fff; padding: 20px; text-align: center; font-size: 12px; margin-top: 40px; }}
</style></head><body>
<header><h1>📈 三公約共構平台月度趨勢</h1>
<p style="opacity:0.95;font-size:14px;margin:6px 0 0;">每月快照追蹤平台演進 — 段數成長、交織議題覆蓋變化、PI 評級分布</p></header>
<nav>
<a href="cross-platform.html">◂ 統合儀表板</a>
<a href="cross-platform-tour.html">🧭 使用者導覽</a>
<a href="executive-summary.html">📋 執行摘要</a>
<a href="monthly-trend-en.html" class="en">🌐 English</a>
</nav>
<main>
<div class="intro">{note_zh}</div>

<h2>📊 三平台總段數成長</h2>
<div class="svg-wrap">{growth_svg}</div>

<h2>🌊 平台演進 — Wave 里程碑</h2>
<div class="svg-wrap">{wave_timeline_zh}</div>
<p style="font-size:12px;color:#5C5C5C;margin:6px 0 22px;">每個 Wave 是 2-3 小時可部署迭代。完整紀錄見 <a href="https://github.com/naer-tw/evidence-pipeline/blob/main/CHANGELOG.md" style="color:#4B2480">CHANGELOG.md</a>。</p>

<h2>🎯 6 交織議題覆蓋(最新月)</h2>
<table>
<thead><tr><th>議題</th><th style="text-align:center">CEDAW</th><th style="text-align:center">CRC</th><th style="text-align:center">CRPD</th><th style="text-align:center">較上月變化</th></tr></thead>
<tbody>{int_rows_zh}</tbody>
</table>

<h2>📋 PI 評級分布(最新月)</h2>
{pi_zh}

<p style="font-size:12px;color:#5C5C5C;margin-top:24px;">
資料源:<code>data/cross_platform/monthly_snapshots.json</code> · 由 <code>build_monthly_snapshot.py</code> 月度執行 · CC BY 4.0
</p>
</main>
<footer>Generated · Wave 125 · build_monthly_trend.py</footer>
</body></html>""")

    # EN
    OUT_EN.write_text(f"""<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tri-Covenant Watch Monthly Trend — Tri-Covenant Watch</title>
<meta name="description" content="Monthly snapshot trends of Tri-Covenant Watch: total-segment growth, 6 intersectional topic monthly evolution, PI grade distribution.">
<style>
body {{ font-family: "Inter", -apple-system, sans-serif; background: #FAFAF7; color: #1F1F1F; line-height: 1.65; margin: 0; }}
header {{ background: linear-gradient(135deg, #4B2480 0%, #B5371F 50%, #2D7059 100%); color: #fff; padding: 28px 24px; text-align: center; }}
header h1 {{ font-family: Georgia, serif; font-size: 26px; margin: 0 0 6px; }}
nav {{ background: #fff; padding: 12px 24px; border-bottom: 1px solid #E8E3D6; }}
nav a {{ color: #4B2480; text-decoration: none; font-size: 13.5px; font-weight: 600; margin-right: 16px; }}
nav a.zh {{ float: right; background: #4B2480; color: #fff; padding: 4px 10px; border-radius: 4px; }}
main {{ max-width: 1000px; margin: 24px auto; padding: 0 24px; }}
.intro {{ background: #ECE0F2; padding: 18px 22px; border-left: 4px solid #4B2480; border-radius: 0 6px 6px 0; margin-bottom: 22px; font-size: 13.5px; }}
h2 {{ font-family: Georgia, serif; color: #1F1F1F; border-bottom: 2px solid #4B2480; padding-bottom: 6px; margin: 28px 0 14px; font-size: 19px; }}
table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); overflow: hidden; font-size: 13.5px; }}
th {{ background: #0E2238; color: #fff; padding: 10px 14px; text-align: left; }}
td {{ padding: 10px 14px; border-top: 1px solid #E8E3D6; }}
.svg-wrap {{ background: #fff; padding: 14px; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); overflow-x: auto; }}
footer {{ background: #0E2238; color: #fff; padding: 20px; text-align: center; font-size: 12px; margin-top: 40px; }}
</style></head><body>
<header><h1>📈 Tri-Covenant Watch Monthly Trend</h1>
<p style="opacity:0.95;font-size:14px;margin:6px 0 0;">Monthly snapshots tracking platform evolution — segment growth, intersectional coverage shifts, PI grade distribution</p></header>
<nav>
<a href="cross-platform-en.html">◂ Tri-Covenant Dashboard</a>
<a href="cross-platform-tour-en.html">🧭 Reviewer Tour</a>
<a href="executive-summary-en.html">📋 Executive Summary</a>
<a href="monthly-trend.html" class="zh">中文版</a>
</nav>
<main>
<div class="intro">{note_en}</div>

<h2>📊 Total segments growth across 3 platforms</h2>
<div class="svg-wrap">{growth_svg}</div>

<h2>🌊 Platform evolution — Wave milestones</h2>
<div class="svg-wrap">{wave_timeline_en}</div>
<p style="font-size:12px;color:#5C5C5C;margin:6px 0 22px;">Each Wave is a 2-3 hour deployable iteration. Full log: <a href="https://github.com/naer-tw/evidence-pipeline/blob/main/CHANGELOG.md" style="color:#4B2480">CHANGELOG.md</a>.</p>

<h2>🎯 6 intersectional topics (latest month)</h2>
<table>
<thead><tr><th>Topic</th><th style="text-align:center">CEDAW</th><th style="text-align:center">CRC</th><th style="text-align:center">CRPD</th><th style="text-align:center">Δ vs prev month</th></tr></thead>
<tbody>{int_rows_en}</tbody>
</table>

<h2>📋 PI grade distribution (latest month)</h2>
{pi_en}

<p style="font-size:12px;color:#5C5C5C;margin-top:24px;">
Source: <code>data/cross_platform/monthly_snapshots.json</code> · Run <code>build_monthly_snapshot.py</code> monthly · CC BY 4.0
</p>
</main>
<footer>Generated · Wave 125 · build_monthly_trend.py · CC BY 4.0</footer>
</body></html>""")

    print(f'✓ {OUT_ZH.name}: {OUT_ZH.stat().st_size:,} bytes')
    print(f'✓ {OUT_EN.name}: {OUT_EN.stat().st_size:,} bytes')
    return 0


if __name__ == '__main__':
    sys.exit(main())
