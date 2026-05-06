#!/usr/bin/env python3
"""build_intersectional_topics.py — 三公約交織議題頁

Wave 106.2 / 2026-05-05
聚焦在「單一公約都不重視 → 三公約聯合倡議切入點」的交織議題。
從三平台 passage 表抓樣本,呈現:
  1. 該議題在哪平台有資料(政府文件)
  2. 樣本段落
  3. 倡議空缺說明
"""
from __future__ import annotations
import json, sqlite3, sys
from pathlib import Path

PROJECTS = Path('/Users/coachyang/Documents/Claude/Projects')
DB_CEDAW = PROJECTS / '婦女CEDAW監督平台/data/cedaw.db'
DB_CRC = PROJECTS / '兒少權監督平台/data/crw.db'
DB_CRPD = PROJECTS / 'CRPD監督平台/data/crpd.db'
OUT = PROJECTS / '婦女CEDAW監督平台/_public/intersectional-topics.html'

# 6 個交織議題
INTERSECTIONAL = [
    {
        'id': 'disabled-women',
        'label': '身心障礙女性 (CEDAW × CRPD)',
        'icon': '♀⚙',
        'kws': ['身心障礙婦女', '障礙女性', '身障婦女', '身心障礙者女性'],
        'context': '身障女性面臨 CEDAW 性別歧視 + CRPD 障礙歧視雙重結構,'
                   '尤其在性侵害、家暴、生育自主、就業上權益更弱。'
                   '台灣身障女性失業率高於身障男性,但政府資料缺乏 sex-disaggregated。',
        'pi_links': [('CRPD', 'PI-17', '身心障礙女性受暴 — 性別×障礙交織歧視')],
    },
    {
        'id': 'lgbti-children',
        'label': 'LGBTQI+ 兒少 (CEDAW × CRC)',
        'icon': '☻♀',
        'kws': ['同志青少年', 'LGBTQI 兒少', '同志兒少', '青少年跨性別', '青少年同志'],
        'context': '本平台軸四關注此交織:CRC 第 22 號一般性建議承認兒少 SOGIESC 權利,'
                   '但與婦女實質權利(生理性別保護)張力。'
                   '台灣性平教育課綱多元性別教材爭議的核心(2018 公投 + 2024 修綱)。',
        'pi_links': [('CEDAW', 'PI-26', '兒少性別醫療化爭議'),
                     ('CRC', 'PI-14', 'LGBTQI+ 兒少'),
                     ('CRPD', 'PI-18', '身心障礙 LGBTQI+ — SOGIESC 交織')],
    },
    {
        'id': 'disabled-children',
        'label': '身心障礙兒少 (CRC × CRPD)',
        'icon': '☻⚙',
        'kws': ['身障兒少', '身心障礙兒童', '特教生', '身障青少年', '心智障礙兒少'],
        'context': 'CRPD §7 + CRC §23 都關注,但實務上分屬教育部特教 vs 衛福部社家署,'
                   '常出現服務斷層。包括早療、IEP、過渡期成年(18 歲後)、'
                   '住宿型機構安置決策等議題。',
        'pi_links': [('CRC', 'PI-12', '替代照顧與機構安置'),
                     ('CRPD', 'PI-10', '特殊教育學生人數 / 安置型態 12 年時序'),
                     ('CRPD', 'PI-14', '身障兒少校園霸凌與融合下支持不足')],
    },
    {
        'id': 'indigenous-women',
        'label': '原住民女性 (CEDAW × ICCPR/UNDRIP)',
        'icon': '♀⌘',
        'kws': ['原住民婦女', '原住民女性', '原住民部落婦女'],
        'context': '原住民女性面臨性別 + 族群雙重歧視。'
                   'CEDAW GR-39(2022)首份原住民女性專題建議。'
                   '台灣議題:離鄉就業、土地繼承、文化身分等。',
        'pi_links': [('CEDAW', 'PI-15', '原住民女性 — GR-39')],
    },
    {
        'id': 'migrant-women-children',
        'label': '新住民女性 / 移工子女 (CEDAW × CRC)',
        'icon': '♀☻',
        'kws': ['新住民女性', '外籍配偶', '移工子女', '失聯兒少', '無國籍兒'],
        'context': '婚姻移民 + 移工的弱勢母嬰。'
                   '婚姻、國籍、暴力庇護、移工子女教育權等。',
        'pi_links': [('CEDAW', 'PI-16', '新住民女性'),
                     ('CRC', 'PI-13', '移工子女 / 無國籍兒少')],
    },
    {
        'id': 'disabled-migrants',
        'label': '身障原住民 / 身障新住民 (3 公約交織)',
        'icon': '⚙♀⌘',
        'kws': ['原住民身障', '原住民身心障礙', '新住民身障', '身障外籍'],
        'context': '三重弱勢交織,政府資料極其稀缺。'
                   '本平台軌跡可能成為首次跨公約聯合倡議切入點。',
        'pi_links': [('CRPD', 'PI-19', '身心障礙原住民 — 族群×障礙×偏鄉三重交織')],
    },
]


def query(db, kws, limit=2):
    if not db.exists():
        return {'count': 0, 'samples': [], 'total': 0}
    try:
        con = sqlite3.connect(db)
        cur = con.cursor()
        total = cur.execute("SELECT COUNT(*) FROM passage").fetchone()[0]
        like_clauses = ' OR '.join(['raw_text LIKE ?'] * len(kws))
        params = [f'%{kw}%' for kw in kws]
        count = cur.execute(f"SELECT COUNT(*) FROM passage WHERE {like_clauses}",
                           params).fetchone()[0]
        samples = cur.execute(
            f"SELECT raw_text FROM passage WHERE {like_clauses} "
            f"ORDER BY length(raw_text) DESC LIMIT ?",
            params + [limit]
        ).fetchall()
        return {'count': count, 'total': total,
                'samples': [r[0][:280] for r in samples]}
    except Exception as e:
        return {'count': 0, 'samples': [], 'total': 0, 'error': str(e)}


def main():
    sections = []
    for topic in INTERSECTIONAL:
        cedaw = query(DB_CEDAW, topic['kws'])
        crc = query(DB_CRC, topic['kws'])
        crpd = query(DB_CRPD, topic['kws'])
        sections.append({**topic, 'cedaw': cedaw, 'crc': crc, 'crpd': crpd})

    # HTML
    sec_html = []
    for s in sections:
        platforms = [
            ('CEDAW', '#4B2480', s['cedaw']),
            ('CRC',   '#B5371F', s['crc']),
            ('CRPD',  '#2D7059', s['crpd']),
        ]
        # 計算出現的平台
        present_count = sum(1 for _, _, d in platforms if d['count'] > 0)
        gap_label = (
            '✓ 三平台都有資料' if present_count == 3
            else f'⚠ 只 {present_count}/3 平台有資料(嚴重交織盲點)'
            if present_count <= 1
            else f'⚠ {present_count}/3 平台有資料'
        )
        gap_color = '#2D5F3E' if present_count == 3 else '#C2185B' if present_count <= 1 else '#C68822'

        plat_html = ''
        for label, color, d in platforms:
            sample_html = ''
            if d['samples']:
                samples_inner = ''.join(
                    f'<details style="margin-top:6px;font-size:11px;line-height:1.5;">'
                    f'<summary style="cursor:pointer;color:{color};font-size:11px;font-weight:600;">▸ 樣本 {i+1}</summary>'
                    f'<p style="margin:4px 0 0;background:#FAFAF7;padding:8px 10px;'
                    f'border-radius:3px;font-size:11px;color:#1F1F1F;">{ss}{"…" if len(ss)>=280 else ""}</p>'
                    f'</details>'
                    for i, ss in enumerate(d['samples'][:2])
                )
                sample_html = samples_inner
            count_color = color if d['count'] > 0 else '#8A8A8A'
            plat_html += (
                f'<div style="background:#fff;padding:14px 16px;border-radius:6px;'
                f'border-left:4px solid {color};box-shadow:0 1px 2px rgba(0,0,0,0.04);">'
                f'<div style="font-size:11px;color:{color};font-weight:700;letter-spacing:0.06em;text-transform:uppercase;">{label}</div>'
                f'<div style="font-size:24px;color:{count_color};font-weight:700;font-family:Inter,sans-serif;line-height:1;margin:4px 0;">{d["count"]}</div>'
                f'<div style="font-size:11px;color:#5C5C5C;">段落數</div>'
                f'{sample_html}'
                f'</div>'
            )

        # PI links — 對應到平台的 PI 條目(讓「盲點」連到具體 PI 行動清單)
        pi_chip_html = ''
        if s.get('pi_links'):
            chips = []
            color_map = {'CEDAW': '#4B2480', 'CRC': '#B5371F', 'CRPD': '#2D7059'}
            for plat, pi_id, pi_title in s['pi_links']:
                color = color_map.get(plat, '#5C5C5C')
                # 詳細頁覆蓋(Wave 130 + 134 + 135 stub)
                detail_link = ''
                has_detail = (
                    (plat == 'CRPD' and pi_id in ('PI-17', 'PI-18', 'PI-19')) or
                    (plat == 'CEDAW' and pi_id in ('PI-15', 'PI-16')) or
                    (plat == 'CRC'   and pi_id in ('PI-13', 'PI-14'))
                )
                if has_detail:
                    detail_link = (
                        f'<a href="issues/{pi_id}.html" '
                        f'style="display:inline-block;background:#fff;color:{color};'
                        f'border:1.5px solid {color};padding:3px 8px;border-radius:14px;'
                        f'font-size:11px;font-weight:600;text-decoration:none;'
                        f'margin:2px 4px 2px 0;" title="Open {pi_id} detail page">'
                        f'📄 詳細頁</a>'
                    )
                chips.append(
                    f'<a href="pi-evidence-scorecard.html#{plat}-{pi_id}" '
                    f'style="display:inline-block;background:{color};color:#fff;'
                    f'padding:4px 10px;border-radius:14px;font-size:11.5px;'
                    f'font-weight:600;text-decoration:none;margin:2px 4px 2px 0;'
                    f'line-height:1.4;" title="{plat} {pi_id}: {pi_title}">'
                    f'{plat} {pi_id}</a>{detail_link}'
                )
            pi_chip_html = (
                f'<div style="margin:12px 0 0;padding-top:10px;border-top:1px dashed #DDD8CD;">'
                f'<span style="font-size:11.5px;color:#8A8A8A;font-weight:600;letter-spacing:0.04em;">'
                f'🔗 對應 PI 條目(點擊看評分與行動清單):</span><br>'
                f'<div style="margin-top:6px;">{"".join(chips)}</div>'
                f'</div>'
            )

        sec_html.append(
            f'<section style="background:#fff;padding:24px 28px;border-radius:10px;margin-bottom:24px;box-shadow:0 1px 6px rgba(0,0,0,0.06);">'
            f'<div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;margin-bottom:14px;">'
            f'<h2 style="font-family:Noto Serif TC,serif;font-size:20px;margin:0;color:#1F1F1F;">'
            f'<span style="font-size:24px;margin-right:8px;">{s["icon"]}</span>{s["label"]}</h2>'
            f'<span style="background:{gap_color};color:#fff;padding:4px 12px;border-radius:14px;font-size:11.5px;font-weight:700;">{gap_label}</span>'
            f'</div>'
            f'<p style="font-size:13.5px;color:#5C5C5C;line-height:1.7;margin:0 0 16px;">{s["context"]}</p>'
            f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;">{plat_html}</div>'
            f'{pi_chip_html}'
            f'</section>'
        )

    html_doc = f"""<!doctype html><html lang="zh-TW"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>三公約交織議題 — 跨公約倡議切入點</title>
<meta name="description" content="身障女性 / LGBTQI 兒少 / 身障兒少 / 原住民女性 / 新住民女性 / 身障原住民 等交織議題在三公約政府文件的覆蓋對比 — 單一公約都不重視的領域,正是聯合倡議的切入點。">
<style>
body {{ font-family: "Noto Sans TC", -apple-system, sans-serif; background: #FAFAF7; color: #1F1F1F; line-height: 1.6; margin: 0; }}
header {{ background: linear-gradient(135deg, #4B2480 0%, #B5371F 50%, #2D7059 100%); color: #fff; padding: 32px 24px; text-align: center; }}
header h1 {{ font-family: "Noto Serif TC", serif; font-size: 28px; margin: 0 0 8px; }}
header p {{ font-size: 14.5px; max-width: 800px; margin: 8px auto 0; line-height: 1.7; opacity: 0.95; }}
nav {{ background: #fff; padding: 12px 24px; border-bottom: 1px solid #E8E3D6; }}
nav a {{ color: #4B2480; text-decoration: none; font-size: 13.5px; font-weight: 600; margin-right: 16px; }}
main {{ max-width: 1100px; margin: 24px auto; padding: 0 24px; }}
.intro {{ background: #ECE0F2; padding: 22px 26px; border-left: 4px solid #4B2480; border-radius: 0 8px 8px 0; margin-bottom: 28px; }}
.intro h2 {{ font-family: "Noto Serif TC", serif; margin: 0 0 10px; font-size: 19px; color: #4B2480; }}
.intro p {{ margin: 6px 0; font-size: 14px; line-height: 1.75; }}
footer {{ background: #0E2238; color: #fff; padding: 20px; text-align: center; font-size: 12px; margin-top: 48px; }}
</style></head><body>
<header>
<h1>三公約交織議題 — 跨公約倡議切入點</h1>
<p>身障女性 / LGBTQI 兒少 / 身障兒少 / 原住民女性 / 新住民女性 / 身障原住民<br>
單一公約都不重視 → 三公約共構平台首次能識別並交叉驗證的領域</p>
</header>
<nav>
<a href="cross-platform.html">◂ 統合儀表板</a>
<a href="cross-platform-keywords.html">📊 共通關鍵字</a>
<a href="crpd-coverage-diagnosis.html">🔬 CRPD 覆蓋診斷</a>
<a href="intersectional-topics-en.html" style="float:right;background:#4B2480;color:#fff;padding:4px 10px;border-radius:4px;text-decoration:none;font-weight:600;">🌐 English</a>
</nav>
<main>
<div class="intro">
<h2>📌 為什麼這個分析重要</h2>
<p>單一公約 NGO 多聚焦於該公約核心議題,容易忽視交織議題:</p>
<ul style="font-size:13.5px;line-height:1.85;margin:8px 0;">
<li><strong>CEDAW NGO</strong>:重視性別歧視,但身障女性的特殊需求常被忽略</li>
<li><strong>CRC NGO</strong>:聚焦兒童權益,LGBTQI 兒少議題敏感、身障兒少分屬不同部會</li>
<li><strong>CRPD NGO</strong>:身障權益主軸,女性化、兒少化、原民化的身障處境往往不被獨立分析</li>
</ul>
<p style="margin-top:12px;color:#5C2A7E;font-weight:600;">本平台共構價值:讓三公約的政府文件互相對照,
找出所有公約都忽視的交織議題,作為跨公約聯合倡議切入點。</p>
</div>

{''.join(sec_html)}

<div style="background:#FAE0EA;padding:20px 24px;border-left:4px solid #C2185B;border-radius:0 8px 8px 0;margin-top:32px;">
<h2 style="font-family:Noto Serif TC,serif;color:#8E0E40;margin:0 0 10px;font-size:18px;">🎯 倡議建議</h2>
<ol style="font-size:14px;line-height:1.85;margin:8px 0 0;padding-left:22px;">
<li>三公約 NGO 平台聯合工作會議,以本表交織議題為主題</li>
<li>影子報告同期提交時,有意識相互引用對方公約的相關段落</li>
<li>共同倡議「sex/age/disability/ethnicity disaggregated data」資料公開</li>
<li>合辦交織議題公聽會(例如:身障女性家暴、LGBTQI 兒少醫療等)</li>
<li>共用 evidence_pipeline 自動偵測新政府文件中的交織議題段落</li>
</ol>
</div>

</main>
<footer>Generated 2026-05-05 · Wave 106.2 · build_intersectional_topics.py</footer>
</body></html>"""

    OUT.write_text(html_doc)
    print(f'✓ {OUT}: {OUT.stat().st_size:,} bytes')
    print('\n=== 6 個交織議題覆蓋率 ===')
    for s in sections:
        presence = sum(1 for k in ['cedaw','crc','crpd'] if s[k]['count'] > 0)
        print(f'  {s["label"][:32]:32s}  CEDAW {s["cedaw"]["count"]:>4} / CRC {s["crc"]["count"]:>4} / CRPD {s["crpd"]["count"]:>4}  → {presence}/3')
    return 0


if __name__ == '__main__':
    sys.exit(main())
