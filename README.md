# evidence_pipeline.py

> Civic-monitoring backbone for parallel UN treaty body civil society watchdogs in Taiwan
> 三公約(CEDAW × CRC × CRPD)監督平台共用基礎建設

---

## What it does

**A self-contained Python module that lets civil society NGOs systematically monitor government implementation of UN human rights treaties** by:

1. **Crawling** government websites (treaty body secretariats, ministries, NGO partners)
2. **Extracting clean text** from HTML (BeautifulSoup main-content selectors) and scanned PDFs (Tesseract OCR)
3. **Indexing** 100,000+ passages with SQLite FTS5 full-text search
4. **Linking policy issues to evidence** via keyword matching (per-platform configurable)
5. **Analyzing terminology frequency** over time (e.g., how often "SOGIESC" appears in government documents per year)
6. **Injecting evidence sections** into existing HTML issue pages

Used in production by 3 Taiwan civil society platforms monitoring CEDAW (women's rights), CRC (child rights), and CRPD (disability rights).

## Real-world impact

After deployment (Wave 100-112 in our internal versioning, May 2026):

| Metric | Total | Breakdown |
|---|---|---|
| Government documents crawled | **2,223** | 394 (CEDAW) + 485 (CRC) + 1,344 (CRPD) |
| Passages indexed (FTS5) | **102,632** | Full-text searchable |
| Policy issue × evidence links | **1,266** | Auto-generated via keyword matching |
| Cross-covenant findings discovered | **6+** | "Disabled women: 0 segments in CRPD docs vs 190 in CEDAW", etc. |

The cross-covenant discoveries were **invisible to single-issue NGOs** because no one organization reads all 3 covenants' government literature systematically. The shared module enabled this analysis.

## Architecture

```
┌─ Fetcher                Curl wrapper, BFS internal-link discovery
├─ MarkdownExtractor      BeautifulSoup main content selectors
├─ SiteCrawler            Combines above for multi-layer crawl
│
├─ DocumentImporter       Markdown files → SQLite document table
├─ PassageIngester        Splits MD into paragraphs → passage / FTS5
│
├─ EvidenceLinker         For each policy issue, find passages matching its keywords
├─ FrequencyAnalyzer      Time-series of keyword frequency per year
└─ EvidenceInjector       Inject evidence section into existing HTML pages
```

8 classes, ~900 lines total. No web framework dependency.

## Per-platform configuration

Each platform provides a `PipelineConfig` dataclass:

```python
from evidence_pipeline import PipelineConfig, SiteSpec, run_pipeline

config = PipelineConfig(
    platform_id='cedaw',                     # 'cedaw' / 'crc' / 'crpd' / your-id
    db_path=Path('data/cedaw.db'),
    official_dir=Path('data/cedaw_official'),
    issues_html_dir=Path('_public/issues'),
    trace_html_dir=Path('_public/trace'),
    sites=[
        SiteSpec(
            name='gec_ey',
            org_name='Taiwan Executive Yuan, Gender Equality Committee',
            base='https://gec.ey.gov.tw',
            seeds=['/Page/FA82C6392A3914ED', ...],
        ),
        # additional sources...
    ],
    dom_main_selectors=['main', 'article', '.html_area', ...],
    dom_noise_selectors=['nav', 'header', 'footer', '.menu', ...],
    issuer_map={'gec_ey': 'Gender Equality Committee'},
    pi_keywords={
        'PI-01': ['gender pay gap', 'GPG', 'wage equality'],
        'PI-21': ['SOGIESC', 'LGBTI', 'gender identity'],
        # ...
    },
    frequency_keywords={
        'SOGIESC frame': r'(?:SOGIESC|LGBTI|gender identity)',
        'Sex-based rights': r'(?:sex-based|biological sex)',
    },
)

# Run end-to-end
run_pipeline(config, steps=['fetch','import','ingest','link','analyze','inject'])

# Or run a single step
run_pipeline(config, steps=['link'])
```

## Dependencies

```
Python ≥ 3.10 (PEP 604 union types used)
beautifulsoup4 + lxml    (HTML parsing)
sqlite3 with FTS5        (built into modern Python)
curl                     (system-installed; bundled on macOS/Linux)
pdftotext                (poppler; brew install poppler)
tesseract + tesseract-lang  (optional, for OCR; brew install tesseract tesseract-lang)
```

No web framework. No external services. All work happens locally.

## Output formats

After `run_pipeline(...)`:

| Output | Location | Use |
|---|---|---|
| `data/<platform>.db` | SQLite DB with FTS5 | Direct SQL queries / FTS search |
| `data/<platform>_official/<site>/{html,md,pdf}/` | Raw + cleaned files | Audit trail / re-process |
| `_public/api/<platform>_frequency.json` | Time-series JSON | Chart in dashboard |
| `_public/issues/PI-XX.html` | HTML with `<!-- EVIDENCE-PIPELINE-START -->` block | Direct user view |

## Cross-covenant analysis (the unique value)

When 3+ platforms run this pipeline, you can answer questions invisible to any single platform:

- "Does the same concept (e.g., 'reasonable accommodation') appear with similar frequency in all covenants' government documents, or is it concentrated?"
- "Which intersectional populations (disabled women, LGBTI children, indigenous women, etc.) are systematically under-discussed across all covenants?"
- "How does terminology evolve over years and across covenants?"

We built 6 cross-covenant analytical pages on top of this:

1. Cross-platform dashboard (numerical overview)
2. Common keyword comparison (8 concepts × 3 platforms)
3. Coverage diagnosis (per-platform gap detection)
4. Intersectional topics (cross-covenant advocacy entry points)
5. Frequency time-series overlay (3-platform synchronized chart)
6. Unified search (across 3 platforms' indices)

## Open-source plan

Currently embedded in 3 sister platforms (single-codebase synchronized via MD5 hash check). Plans for `github.com/naer-tw/evidence-pipeline`:

- Standalone PyPI package with example configs
- Multi-language (extends beyond zh-TW + en to support more covenants)
- Tutorial: "Adapting evidence_pipeline to your country's treaty body monitoring"
- Inviting contributors from other UN treaty bodies (ICCPR, ICESCR, CAT, CERD, CMW, ICRMW, CED)

## License & attribution

- **MIT License** for code
- **CC BY 4.0** for derivative analyses

When citing, please reference:
> AABE Tri-Covenant Watch (2026). evidence_pipeline.py: Civic monitoring backbone for parallel UN treaty body civil society watchdogs. Wave 100-112 development. https://cedaw.taiwanmommies.org/cross-platform-en.html

## Origin

Developed by AABE Coalition (Taiwan) integrating:
- **CEDAW Watch**: Hosted by Taiwan Mommies Family & Children Coalition
- **CRC Watch**: Hosted by AABE Coalition for Education Action
- **CRPD Watch**: Hosted by Disability NGO coalition (in formation)

Started May 2026 (Wave 100). Built incrementally over ~12 development "waves" with close attention to per-platform structure (wage data fresh, evidence is inspectable, no AI hallucinations — passages are direct from government documents).

---

# 中文版

## 這是什麼

**讓公民社會 NGO 系統化監督政府落實 UN 人權公約的 Python 模組**,功能包括:

1. **爬取**政府網站(治理機構秘書處、各部會、NGO 夥伴)
2. **抽出乾淨文字**(HTML 用 BeautifulSoup,掃描 PDF 用 Tesseract OCR)
3. **索引** 100,000+ 段落於 SQLite FTS5 全文搜尋
4. **PI 連結證據** 透過關鍵詞自動比對(平台可自訂)
5. **詞頻時序分析**(例:政府文件中 SOGIESC 出現頻率歷年變化)
6. **注入證據段** 到既有 HTML 議題頁

實際在三個台灣公民社會平台運作中:CEDAW(婦女)、CRC(兒少)、CRPD(身障)。

## 為什麼三個平台共用同一模組?

跨公約議題(身障女性、原住民女性、LGBTI 兒少)的盲點 **單一議題 NGO 永遠看不到**。共用基礎建設是可行性前提。本模組讓每個平台保有自己的議題框架與立場,但底層資料處理一致,方便交叉驗證。

詳見 6 個跨公約分析頁(統合儀表板 / 關鍵字比對 / 覆蓋診斷 / 交織議題 / 詞頻時序 / 跨平台搜尋)。

## 開源計畫

目前在三個姊妹平台中內嵌(透過 MD5 hash 確認三份 module 一致)。
未來計畫推到 `github.com/naer-tw/evidence-pipeline` 獨立 repo:
- 標準 Python package
- 多語言支援(除 zh-TW + en 外擴到更多公約語言)
- 教學文檔「為你的國家治理機構監督平台改寫 evidence_pipeline」
- 邀請 ICCPR / ICESCR / CAT / CERD / CMW 等其他公約 NGO 加入
