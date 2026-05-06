#!/usr/bin/env python3
"""build_structural_findings.py — 6 跨公約結構性發現可視化頁(中英雙語)

Wave 133 / 2026-05-05
把「6 個結構性發現」做成一頁紙視覺化:
- 每個 finding 一張卡:三平台 bar chart + finding 描述 + 對應 PI / GR
- 配色按嚴重度:0 段 = 紅(critical)/ 1-9 段 = 橘(severe)/ 10+ 段 = 灰(noted)
- 列印友善

最後 anchor 連到具體 PI / 國際 GR / 倡議建議。
"""
from __future__ import annotations
import sqlite3, sys
from pathlib import Path

PROJECTS = Path('/Users/coachyang/Documents/Claude/Projects')
DBS = {
    'cedaw': PROJECTS / '婦女CEDAW監督平台/data/cedaw.db',
    'crc':   PROJECTS / '兒少權監督平台/data/crw.db',
    'crpd':  PROJECTS / 'CRPD監督平台/data/crpd.db',
}
OUT_ZH = PROJECTS / '婦女CEDAW監督平台/_public/structural-findings.html'
OUT_EN = PROJECTS / '婦女CEDAW監督平台/_public/structural-findings-en.html'

# 6 結構性發現定義
FINDINGS = [
    {
        'id': 1,
        'icon': '♀⚙',
        'kws': ['身心障礙婦女', '障礙女性', '身障婦女', '身心障礙者女性'],
        'zh_title': '身障女性議題在 CRPD 文件中隱形',
        'en_title': 'Disabled women — invisible in CRPD documents',
        'zh_desc': '違反 CEDAW GR-18 + CRPD §6 雙重要求',
        'en_desc': 'Violates CEDAW GR-18 + CRPD Article 6',
        'pi_links': [('CRPD', 'PI-17')],
        'gr': ['CEDAW GR-18 (1991)', 'CRPD §6', 'CRPD GC-3 (2016)'],
    },
    {
        'id': 2,
        'icon': '⚠',
        'kws': ['家庭暴力', '家暴', '親密關係暴力'],
        'zh_title': '家暴在 CRPD 缺席',
        'en_title': 'Domestic violence absent from CRPD',
        'zh_desc': '身障女性交織暴力幾無政府論述',
        'en_desc': 'Disabled women\'s intersectional violence has no government discourse',
        'pi_links': [('CRPD', 'PI-17'), ('CEDAW', 'PI-05')],
        'gr': ['CEDAW GR-19', 'CEDAW GR-35', 'CRPD §16'],
    },
    {
        'id': 3,
        'icon': '🔧',
        'kws': ['合理調整', '合理之調整', 'reasonable accommodation'],
        'zh_title': '「合理調整」在 CRPD 文件中竟最少',
        'en_title': '"Reasonable accommodation" paradox',
        'zh_desc': 'CRPD 招牌概念在身障文件 7 段,在 CRC 173、CEDAW 100',
        'en_desc': 'CRPD\'s flagship concept appears 7× in CRPD docs vs 173 in CRC and 100 in CEDAW',
        'pi_links': [('CRPD', 'PI-12')],
        'gr': ['CRPD §2', 'CRPD §5'],
    },
    {
        'id': 4,
        'icon': '🌈',
        'kws': ['LGBTI', 'LGBTQ', '跨性別', '多元性別', '性別認同'],
        'zh_title': 'SOGIESC 100× 集中於 CEDAW',
        'en_title': 'SOGIESC: 100× concentration in CEDAW',
        'zh_desc': 'LGBTI/性別認同政府論述壓倒性集中在婦女文件',
        'en_desc': 'LGBTI/gender-identity discourse overwhelmingly framed within women\'s rights, not children\'s or disability',
        'pi_links': [('CRPD', 'PI-18'), ('CEDAW', 'PI-21'), ('CRC', 'PI-14')],
        'gr': ['Yogyakarta Principles+10', 'CRPD §5'],
    },
    {
        'id': 5,
        'icon': '⌘',
        'kws': ['原住民身障', '原住民身心障礙'],
        'zh_title': '身障原住民全 0 段',
        'en_title': 'Disabled indigenous: total invisibility',
        'zh_desc': '三公約交集 0 段 — 三重弱勢族群不被政府識別',
        'en_desc': '0 segments across all 3 covenants — triple-disadvantage population unrecognized',
        'pi_links': [('CRPD', 'PI-19'), ('CEDAW', 'PI-15')],
        'gr': ['CEDAW GR-39 §54-58', 'CRPD §4.3 + §11', 'UNDRIP §21-23'],
    },
    {
        'id': 6,
        'icon': '☻♀',
        'kws': ['同志青少年', 'LGBTQI 兒少', '同志兒少', '青少年跨性別'],
        'zh_title': 'LGBTQI+ 兒少三公約都低',
        'en_title': 'LGBTQI+ children: low across all covenants',
        'zh_desc': 'CEDAW 2 / CRC 1 / CRPD 0 — 敏感交織議題缺乏系統政府論述',
        'en_desc': 'CEDAW 2 / CRC 1 / CRPD 0 — sensitive intersection lacks systematic government framing',
        'pi_links': [('CRC', 'PI-14'), ('CEDAW', 'PI-26'), ('CRPD', 'PI-18')],
        'gr': ['CRC GC-22', 'Yogyakarta Principles+10'],
    },
]

PLATFORM_COLORS = {'CEDAW': '#4B2480', 'CRC': '#B5371F', 'CRPD': '#2D7059'}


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


def severity_color(count):
    if count == 0: return ('#C2185B', '🔴 critical')
    if count <= 9: return ('#E65100', '🟠 severe')
    if count <= 50: return ('#C68822', '🟡 deficit')
    return ('#5C5C5C', '— noted')


def render_card(f, lang='zh'):
    counts = {plat: query_count(db, f['kws']) for plat, db in [('CEDAW', DBS['cedaw']), ('CRC', DBS['crc']), ('CRPD', DBS['crpd'])]}
    max_c = max(counts.values()) if max(counts.values()) > 0 else 1

    title = f['zh_title'] if lang == 'zh' else f['en_title']
    desc = f['zh_desc'] if lang == 'zh' else f['en_desc']
    finding_label = f'發現 {f["id"]}' if lang == 'zh' else f'Finding {f["id"]}'

    bars = []
    for plat, count in counts.items():
        color = PLATFORM_COLORS[plat]
        sev_color, sev_label = severity_color(count)
        bar_color = sev_color if count <= 9 else color
        pct = count / max_c * 100 if max_c > 0 else 0
        # Min visible bar so 0 段 still readable
        display_pct = max(pct, 1.5)
        seg_label = '段' if lang == 'zh' else 'segments'
        bars.append(
            f'<div style="display:flex;align-items:center;gap:8px;margin:4px 0;font-size:13px;">'
            f'<span style="display:inline-block;width:60px;color:{color};font-weight:700;font-size:12px;">{plat}</span>'
            f'<div style="flex:1;height:18px;background:#F1EFEA;border-radius:3px;overflow:hidden;position:relative;">'
            f'<div style="width:{display_pct:.1f}%;height:100%;background:{bar_color};"></div>'
            f'</div>'
            f'<span style="display:inline-block;width:90px;text-align:right;font-family:Inter,monospace;color:{sev_color};font-weight:700;">{count} {seg_label}</span>'
            f'</div>'
        )

    pi_chips = ''
    if f['pi_links']:
        # PI brief detail pages exist for these (Wave 130/134/136)
        en_brief_set = {('CRPD','PI-17'), ('CRPD','PI-18'), ('CRPD','PI-19'),
                        ('CEDAW','PI-15'), ('CEDAW','PI-16'),
                        ('CRC','PI-13'), ('CRC','PI-14')}
        zh_brief_set = en_brief_set  # ZH 詳細頁覆蓋同範圍(Wave 135 stub redirect)
        chips = []
        for plat, pid in f['pi_links']:
            color = PLATFORM_COLORS[plat]
            scorecard = 'pi-evidence-scorecard.html' if lang == 'zh' else 'pi-evidence-scorecard-en.html'
            # Scorecard anchor chip (always)
            chips.append(
                f'<a href="{scorecard}#{plat}-{pid}" style="display:inline-block;background:{color};color:#fff;padding:3px 9px;border-radius:12px;font-size:11px;font-weight:600;text-decoration:none;margin:2px 4px 2px 0;line-height:1.4;">{plat} {pid}</a>'
            )
            # Detail brief chip (when available)
            brief_set = zh_brief_set if lang == 'zh' else en_brief_set
            if (plat, pid) in brief_set:
                href = f'issues/{pid}.html' if lang == 'zh' else f'issues/{pid}-en.html'
                detail_label = '📄 詳細頁' if lang == 'zh' else '📄 brief'
                chips.append(
                    f'<a href="{href}" style="display:inline-block;background:#fff;color:{color};border:1.5px solid {color};padding:2px 7px;border-radius:12px;font-size:10.5px;font-weight:600;text-decoration:none;margin:2px 6px 2px -2px;line-height:1.4;">{detail_label}</a>'
                )
        label = '對應 PI' if lang == 'zh' else 'Mapped PI'
        pi_chips = f'<div style="margin-top:10px;font-size:11px;color:#8A8A8A;font-weight:600;">🔗 {label}: {"".join(chips)}</div>'

    gr_label = '國際 GR / CO' if lang == 'zh' else 'Intl GR / CO'
    gr_html = f'<div style="margin-top:6px;font-size:11px;color:#8A8A8A;">🌐 {gr_label}: {" · ".join(f["gr"])}</div>'

    return f'''<section style="background:#fff;padding:18px 22px;border-radius:8px;box-shadow:0 1px 4px rgba(0,0,0,0.06);border-left:5px solid {severity_color(min(counts.values()))[0]};">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
    <h3 style="margin:0;font-family:{"Noto Serif TC" if lang == "zh" else "Georgia"},serif;font-size:17px;color:#1F1F1F;line-height:1.3;">
      <span style="font-size:20px;margin-right:6px;">{f["icon"]}</span>{finding_label}: {title}
    </h3>
    <span style="background:{severity_color(min(counts.values()))[0]};color:#fff;padding:2px 8px;border-radius:10px;font-size:10.5px;font-weight:700;letter-spacing:0.04em;text-transform:uppercase;">{severity_color(min(counts.values()))[1]}</span>
  </div>
  <p style="margin:0 0 12px;font-size:13px;color:#5C5C5C;line-height:1.6;">{desc}</p>
  <div style="margin:8px 0;">{"".join(bars)}</div>
  {pi_chips}
  {gr_html}
</section>'''


def render_html(lang='zh'):
    cards = ''.join(render_card(f, lang) for f in FINDINGS)

    if lang == 'zh':
        title_str = '6 跨公約結構性發現 — 視覺化儀表板'
        desc_str = '把三公約共構平台的 6 個關鍵結構性發現一頁總覽:每個盲點的三平台段數對比 + 對應 PI 條目 + 國際 GR/CO 引用。'
        h1 = '🔬 6 跨公約結構性發現'
        subhead = '單一公約都不重視的議題正是聯合倡議切入點'
        nav_html = '''
<a href="cross-platform.html">◂ 統合儀表板</a>
<a href="executive-summary.html">📋 執行摘要</a>
<a href="intersectional-topics.html">🎯 交織議題</a>
<a href="pi-evidence-scorecard.html">📋 PI 評分</a>
<a href="structural-findings-en.html" style="float:right;background:#4B2480;color:#fff;padding:4px 10px;border-radius:4px;text-decoration:none;font-weight:600;">🌐 English</a>'''
        intro = '''<p>本頁濃縮 Wave 100-130 跨平台分析的核心發現。每個「結構性發現」都是「應出現但未出現」的政府論述空缺,
經三平台 102,728 段交叉比對方能浮現。點擊每張卡片中的 PI chip,可直達對應 PI 評分 + 行動清單。</p>'''
        font = 'Noto Sans TC'
        rule = '''
<div style="background:#FFF8E1;border-left:4px solid #C68822;padding:12px 16px;border-radius:0 6px 6px 0;margin:24px 0;">
<strong style="color:#8E5A0E;">📐 嚴重度判定規則:</strong><br>
<span style="font-size:13px;color:#5C4A2A;line-height:1.7;">
🔴 critical = 該議題在最少平台 0 段(完全結構性盲點) ·
🟠 severe = 1-9 段(高度不足) ·
🟡 deficit = 10-50 段(中度不足) ·
— noted = 50+ 段(已有論述基礎)
</span></div>'''
    else:
        title_str = '6 Cross-Covenant Structural Findings — Visualization Dashboard'
        desc_str = '6 key structural findings from Tri-Covenant Watch, with per-platform segment comparisons, mapped PI entries, and international GR/CO citations.'
        h1 = '🔬 6 Cross-Covenant Structural Findings'
        subhead = 'Issues invisible to single covenants are entry points for joint advocacy'
        nav_html = '''
<a href="cross-platform-en.html">◂ Tri-Covenant Dashboard</a>
<a href="executive-summary-en.html">📋 Executive Summary</a>
<a href="intersectional-topics-en.html">🎯 Intersectional</a>
<a href="pi-evidence-scorecard-en.html">📋 PI Scorecard</a>
<a href="structural-findings.html" style="float:right;background:#4B2480;color:#fff;padding:4px 10px;border-radius:4px;text-decoration:none;font-weight:600;">中文版</a>'''
        intro = '''<p>This page condenses the core findings from Wave 100-130 cross-platform analysis.
Each structural finding is a "should-appear-but-missing" gap in government discourse, surfaced only by cross-referencing 102,728 segments across 3 platforms.
Click any PI chip to jump to the scorecard + action plan for that issue.</p>'''
        font = 'Inter'
        rule = '''
<div style="background:#FFF8E1;border-left:4px solid #C68822;padding:12px 16px;border-radius:0 6px 6px 0;margin:24px 0;">
<strong style="color:#8E5A0E;">📐 Severity grading rule:</strong><br>
<span style="font-size:13px;color:#5C4A2A;line-height:1.7;">
🔴 critical = lowest-platform 0 segments (complete structural blind spot) ·
🟠 severe = 1-9 segments (high deficit) ·
🟡 deficit = 10-50 segments (moderate deficit) ·
— noted = 50+ segments (baseline discourse exists)
</span></div>'''

    return f'''<!doctype html><html lang="{'zh-TW' if lang == 'zh' else 'en'}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title_str}</title>
<meta name="description" content="{desc_str}">
<style>
body {{ font-family: "{font}", -apple-system, sans-serif; background: #FAFAF7; color: #1F1F1F; line-height: 1.65; margin: 0; }}
header {{ background: linear-gradient(135deg, #4B2480 0%, #B5371F 50%, #2D7059 100%); color: #fff; padding: 26px 24px; text-align: center; }}
header h1 {{ font-family: {"Noto Serif TC" if lang == 'zh' else "Georgia"}, serif; font-size: 26px; margin: 0 0 4px; }}
header p {{ font-size: 14px; opacity: 0.95; margin: 4px 0 0; max-width: 760px; margin-left: auto; margin-right: auto; }}
nav {{ background: #fff; padding: 11px 24px; border-bottom: 1px solid #E8E3D6; }}
nav a {{ color: #4B2480; text-decoration: none; font-size: 13.5px; font-weight: 600; margin-right: 14px; }}
main {{ max-width: 1000px; margin: 24px auto; padding: 0 24px; }}
.intro {{ background: #ECE0F2; padding: 16px 22px; border-left: 4px solid #4B2480; border-radius: 0 6px 6px 0; margin-bottom: 22px; font-size: 13.5px; line-height: 1.7; }}
.cards {{ display: grid; grid-template-columns: 1fr; gap: 14px; }}
@media (min-width: 800px) {{ .cards {{ grid-template-columns: 1fr 1fr; }} }}
footer {{ background: #0E2238; color: #fff; padding: 20px; text-align: center; font-size: 12px; margin-top: 40px; }}
@media print {{ nav, header {{ display: none; }} body {{ background: #fff; }} }}
</style></head><body>
<header>
<h1>{h1}</h1>
<p>{subhead}</p>
</header>
<nav>{nav_html}</nav>
<main>
<div class="intro">{intro}</div>
<div class="cards">{cards}</div>
{rule}
</main>
<footer>Generated · Wave 133 · build_structural_findings.py · CC BY 4.0</footer>
</body></html>'''


def main():
    OUT_ZH.write_text(render_html('zh'), encoding='utf-8')
    OUT_EN.write_text(render_html('en'), encoding='utf-8')
    print(f'✓ {OUT_ZH.name}: {OUT_ZH.stat().st_size:,} bytes')
    print(f'✓ {OUT_EN.name}: {OUT_EN.stat().st_size:,} bytes')

    print('\n=== 6 結構性發現 platform 段數 ===')
    for f in FINDINGS:
        counts = {plat: query_count(db, f['kws']) for plat, db in [('CEDAW', DBS['cedaw']), ('CRC', DBS['crc']), ('CRPD', DBS['crpd'])]}
        print(f'  Finding {f["id"]} {f["en_title"][:40]:40s}  CEDAW {counts["CEDAW"]:>5} / CRC {counts["CRC"]:>5} / CRPD {counts["CRPD"]:>5}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
