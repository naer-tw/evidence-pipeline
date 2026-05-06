#!/usr/bin/env python3
"""evidence_pipeline.py — 共用 evidence 管線(CEDAW / CRC / CRPD 三平台共用)

Wave 100 / 2026-05-04
從 CEDAW 平台 Wave 93-99 的 8 隻腳本抽出核心邏輯,
讓兒少權與 CRPD 平台可直接重用。

平台差異化只透過 PipelineConfig 傳入:
  - SITES        : 要抓的官網 + seed paths
  - DOM_SELECTORS: BS4 main content / inner noise selectors
  - ISSUER_MAP   : site name → issuing org name
  - PI_KEYWORDS  : 議題 → 關鍵詞 dict
  - FREQUENCY_KEYWORDS: 詞頻分析追蹤的 keyword group dict
  - DB_PATH / OFFICIAL_DIR / ISSUES_HTML_DIR / TRACE_HTML_DIR

使用範例(各平台 scripts/ 下寫 thin wrapper):
  from evidence_pipeline import PipelineConfig, run_pipeline
  cfg = PipelineConfig(...)
  run_pipeline(cfg, steps=['fetch','extract','import','link','inject','analyze'])
"""
from __future__ import annotations
import dataclasses, hashlib, html, json, re, shutil, sqlite3, subprocess, sys, time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin, urlparse

PDFTOTEXT = shutil.which('pdftotext') or '/usr/local/bin/pdftotext'
HAS_PDFTOTEXT = Path(PDFTOTEXT).exists()

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120 Safari/537.36 EvidencePipeline/1.0')

# --------------- BeautifulSoup imports ---------------
try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False


# ============================================================
# Config dataclass
# ============================================================
@dataclasses.dataclass
class SiteSpec:
    name: str                     # short id like 'cedaw_org' or 'crc_sfaa'
    org_name: str                 # human-readable issuer
    base: str                     # https://... (no trailing /)
    seeds: list[str]              # paths to BFS-seed
    keep_keywords: list[str] = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class PipelineConfig:
    platform_id: str              # 'cedaw' / 'crc' / 'crpd'
    db_path: Path
    official_dir: Path            # data/<platform>_official/
    issues_html_dir: Path | None  # _public/issues/ (HTML 注入目標)
    trace_html_dir: Path | None   # _public/trace/ (注入目標)
    sites: list[SiteSpec]
    dom_main_selectors: list[str] # BS4 selectors for article body
    dom_noise_selectors: list[str]
    dom_inner_noise_ids: list[str]
    issuer_map: dict[str, str]    # site name → display org name
    pi_keywords: dict[str, list[str]]   # PI-XX → [keyword,...]
    frequency_keywords: dict[str, str]  # group label → regex pattern
    title_blacklist_re: str = r'^(?:友善列印|字級|加到我的最愛|跳到主要內容)'


# ============================================================
# 1. Fetcher (curl wrapper, BFS crawl)
# ============================================================
class Fetcher:
    def __init__(self, cfg: PipelineConfig):
        self.cfg = cfg

    def curl(self, url: str, cookie_file: Path | None = None) -> str:
        cmd = ['curl', '-sL', '--max-time', '20', '-k', '-A', UA,
               '-H', 'Accept-Language: zh-TW,zh;q=0.9']
        if cookie_file:
            cookie_file.parent.mkdir(parents=True, exist_ok=True)
            cmd.extend(['-b', str(cookie_file), '-c', str(cookie_file)])
        cmd.append(url)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=25)
            return r.stdout or ''
        except Exception:
            return ''

    def curl_binary(self, url: str, out_path: Path, cookie_file: Path | None = None) -> bool:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = ['curl', '-sL', '--max-time', '90', '-k', '-A', UA,
               '-o', str(out_path)]
        if cookie_file:
            cmd.extend(['-b', str(cookie_file), '-c', str(cookie_file)])
        cmd.append(url)
        try:
            r = subprocess.run(cmd, timeout=100)
            return (r.returncode == 0 and out_path.exists()
                    and out_path.stat().st_size > 1000)
        except Exception:
            return False

    def find_pdfs(self, html_text: str, base: str) -> list[tuple[str, str]]:
        out = []
        for m in re.finditer(
            r'<a[^>]+href="([^"]+\.pdf[^"]*)"[^>]*>(.*?)</a>',
            html_text, re.I | re.S
        ):
            href = m.group(1).strip()
            title = re.sub(r'<[^>]+>', '', m.group(2)).strip()[:160]
            out.append((urljoin(base, href), title or 'untitled'))
        return out

    def find_internal_links(self, html_text: str, base: str, max_n: int = 80) -> list[str]:
        host = urlparse(base).netloc
        out = set()
        for m in re.finditer(r'href="([^"]+)"', html_text):
            href = m.group(1).strip()
            if href.startswith('#') or href.startswith('javascript:'):
                continue
            url = urljoin(base, href)
            if urlparse(url).netloc != host:
                continue
            if url.endswith(('.jpg', '.png', '.gif', '.css', '.js',
                            '.svg', '.ico', '.woff', '.woff2', '.ttf',
                            '.zip', '.mp4', '.webm')):
                continue
            out.add(url.split('#')[0])
            if len(out) >= max_n:
                break
        return list(out)

    def find_file_endpoints(self, html_text: str, base: str) -> list[str]:
        """find /File/HASH or /Download/HASH endpoints (often serve PDF directly)"""
        out = set()
        for m in re.finditer(r'href="(/(?:File|Download|file|download)/[A-Z0-9a-z\-/._]+)"', html_text):
            out.add(urljoin(base, m.group(1)))
        return list(out)

    def detect_pdf_in_binary(self, path: Path) -> bool:
        try:
            with open(path, 'rb') as f:
                return f.read(4) == b'%PDF'
        except Exception:
            return False


# ============================================================
# 2. Extractor (HTML → clean MD via BS4)
# ============================================================
class MarkdownExtractor:
    def __init__(self, cfg: PipelineConfig):
        self.cfg = cfg
        if not HAS_BS4:
            raise RuntimeError('Install beautifulsoup4: pip install beautifulsoup4 lxml')

    def remove_noise(self, soup):
        for sel in self.cfg.dom_noise_selectors:
            try:
                for el in soup.select(sel):
                    el.decompose()
            except Exception:
                continue
        for nid in self.cfg.dom_inner_noise_ids:
            try:
                for el in soup.select(f'#{nid}'):
                    el.decompose()
            except Exception:
                continue
        return soup

    def find_main(self, soup):
        for sel in self.cfg.dom_main_selectors:
            try:
                el = soup.select_one(sel)
                if el and len(el.get_text(strip=True)) > 200:
                    return el
            except Exception:
                continue
        body = soup.body
        if not body:
            return soup
        # fallback:選 text 量最大的非容器 div
        best = None; best_len = 0
        for div in body.find_all(['div', 'section'], recursive=True):
            nested = div.find_all(['div', 'section'], recursive=False)
            if len(nested) > 5:
                continue
            t = div.get_text(separator='\n', strip=True)
            if 500 < len(t) < 60000 and len(t) > best_len:
                best = div; best_len = len(t)
        return best or body

    def to_markdown(self, html_text: str) -> str:
        if not html_text or len(html_text) < 200:
            return ''
        try:
            soup = BeautifulSoup(html_text, 'lxml')
        except Exception:
            soup = BeautifulSoup(html_text, 'html.parser')
        soup = self.remove_noise(soup)
        main = self.find_main(soup)
        if main is None:
            return ''
        for br in main.find_all('br'):
            br.replace_with('\n')
        for h in main.find_all(['h1','h2','h3','h4','h5']):
            level = int(h.name[1])
            h.string = f'\n{"#"*level} {h.get_text(strip=True)}\n'
        for p in main.find_all(['p','div','li']):
            if p.get_text(strip=True):
                p.append('\n')
        text = main.get_text(separator=' ', strip=False)
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' \n', '\n', text)
        return text.strip()

    def extract_title(self, html_text: str, fallback: str) -> str:
        try:
            soup = BeautifulSoup(html_text, 'lxml')
        except Exception:
            return fallback
        title_tag = soup.title
        if title_tag and title_tag.string:
            t = title_tag.string.strip()
            for sep in [' - ', ' | ', ' — ', '|']:
                if sep in t:
                    t = max(t.split(sep), key=len).strip()
                    break
            if 8 < len(t) < 240:
                return t
        h1 = soup.find('h1')
        if h1:
            t = h1.get_text(strip=True)
            if 8 < len(t) < 240:
                return t
        return fallback


# ============================================================
# 3. Crawler (combine fetcher + extractor)
# ============================================================
class SiteCrawler:
    def __init__(self, cfg: PipelineConfig, site: SiteSpec):
        self.cfg = cfg
        self.site = site
        self.fetcher = Fetcher(cfg)
        self.extractor = MarkdownExtractor(cfg) if HAS_BS4 else None
        self.dir = cfg.official_dir / site.name
        self.cookie = self.dir / '.cookie'

    def slugify(self, s: str, n: int = 80) -> str:
        s = re.sub(r'[\\/:*?"<>|]', '_', s)
        s = re.sub(r'\s+', '_', s).strip('_')
        return s[:n] or 'untitled'

    def pdf_to_md(self, pdf: Path, md: Path) -> bool:
        if not HAS_PDFTOTEXT:
            return False
        try:
            md.parent.mkdir(parents=True, exist_ok=True)
            tmp = md.with_suffix('.tmp')
            r = subprocess.run([PDFTOTEXT, '-layout', str(pdf), str(tmp)],
                              capture_output=True, timeout=120)
            if r.returncode != 0 or not tmp.exists():
                return False
            text = tmp.read_text(errors='replace')
            text = re.sub(r'\n{3,}', '\n\n', text)
            title = pdf.stem
            for line in text.split('\n'):
                line = line.strip()
                if 8 < len(line) < 200 and not line.startswith('%'):
                    title = line; break
            md.write_text(f'# {title}\n\n> 來源 PDF:{pdf.name}\n\n---\n\n{text}\n')
            tmp.unlink(missing_ok=True)
            return True
        except Exception:
            return False

    def save_html_md(self, url: str, title: str, html_text: str) -> str | None:
        path_part = urlparse(url).path or 'home'
        query = urlparse(url).query
        # Wave 101: URL hash 入 slug,避免不同 URL 在同一 path 但有 query string
        # 時被 slug 碰撞覆蓋(兒少權 / CRPD 用 ASP.NET BulletinCtrl 列表頁時必要)
        url_hash = hashlib.md5(url.encode('utf-8')).hexdigest()[:8]
        base_slug = f'{path_part.replace("/", "_").strip("_")}'
        if query:
            base_slug += f'_q{url_hash}'
        elif (self.dir / 'html' / f'{self.slugify(base_slug + "_" + title[:40], 90)}.html').exists():
            # 偵測碰撞時加 hash
            base_slug += f'_{url_hash}'
        slug = self.slugify(f'{base_slug}_{title[:40]}', 90)
        (self.dir / 'html').mkdir(parents=True, exist_ok=True)
        (self.dir / 'md').mkdir(parents=True, exist_ok=True)
        (self.dir / 'html' / f'{slug}.html').write_text(html_text)

        body_text = self.extractor.to_markdown(html_text) if self.extractor else ''
        if not body_text:
            # fallback to regex strip
            body_text = re.sub(r'<[^>]+>', '', html_text)
            body_text = re.sub(r'\s+', ' ', body_text).strip()[:50000]

        md_content = (
            f"# {title}\n\n> 來源:{url}\n> 抽取:evidence_pipeline (BS4)\n"
            f"> 字元:{len(body_text)}\n\n---\n\n{body_text}\n"
        )
        (self.dir / 'md' / f'{slug}.md').write_text(md_content)
        return slug

    def save_pdf(self, url: str, title: str) -> dict | None:
        slug = self.slugify(title or Path(urlparse(url).path).stem, 60)
        pdf_path = self.dir / 'pdf' / f'{slug}.pdf'
        if pdf_path.exists() and pdf_path.stat().st_size > 1000:
            return {'pdf_path': str(pdf_path), 'cached': True}
        if self.fetcher.curl_binary(url, pdf_path, self.cookie):
            if not self.fetcher.detect_pdf_in_binary(pdf_path):
                pdf_path.unlink(missing_ok=True)
                return None
            md_path = self.dir / 'md' / f'{slug}.md'
            if not md_path.exists():
                self.pdf_to_md(pdf_path, md_path)
            return {'pdf_path': str(pdf_path), 'md_path': str(md_path),
                    'size': pdf_path.stat().st_size}
        return None

    def crawl(self, max_layer2: int = 80) -> dict:
        print(f'\n=== {self.site.org_name} ({self.site.base}) ===')
        seen_urls = set()
        seen_pdfs = set()
        layer2_queue = []
        pdfs_found = []
        pages_count = 0

        # Layer 1
        for path in self.site.seeds:
            url = urljoin(self.site.base, path)
            if url in seen_urls: continue
            seen_urls.add(url)
            html_text = self.fetcher.curl(url, self.cookie)
            if not html_text or len(html_text) < 500:
                continue
            title = (self.extractor.extract_title(html_text, path)
                     if self.extractor else path)
            self.save_html_md(url, title, html_text)
            pages_count += 1
            for pu, pt in self.fetcher.find_pdfs(html_text, self.site.base):
                if pu not in seen_pdfs:
                    seen_pdfs.add(pu); pdfs_found.append((pu, pt))
            for fu in self.fetcher.find_file_endpoints(html_text, self.site.base):
                if fu not in seen_pdfs:
                    seen_pdfs.add(fu); pdfs_found.append((fu, fu.rsplit('/',1)[-1]))
            for link in self.fetcher.find_internal_links(html_text, self.site.base, 50):
                if link not in seen_urls:
                    layer2_queue.append(link)
            time.sleep(0.4)
        print(f'  Layer 1 done: {pages_count} pages, {len(pdfs_found)} pdfs queued')

        # Layer 2 (limit)
        for url in list(set(layer2_queue))[:max_layer2]:
            if url in seen_urls: continue
            seen_urls.add(url)
            html_text = self.fetcher.curl(url, self.cookie)
            if not html_text or len(html_text) < 500: continue
            title = (self.extractor.extract_title(html_text, urlparse(url).path)
                     if self.extractor else url)
            self.save_html_md(url, title, html_text)
            pages_count += 1
            for pu, pt in self.fetcher.find_pdfs(html_text, self.site.base):
                if pu not in seen_pdfs:
                    seen_pdfs.add(pu); pdfs_found.append((pu, pt))
            for fu in self.fetcher.find_file_endpoints(html_text, self.site.base):
                if fu not in seen_pdfs:
                    seen_pdfs.add(fu); pdfs_found.append((fu, fu.rsplit('/',1)[-1]))
            time.sleep(0.3)
        print(f'  Layer 2 done: {pages_count} total pages, {len(pdfs_found)} pdfs')

        # Layer 3: download PDFs
        saved = []
        for url, title in pdfs_found:
            r = self.save_pdf(url, title)
            if r and not r.get('cached'):
                saved.append(r)
                size_str = f'{r.get("size", 0):,}'
                print(f'    ✓ {title[:50]}  ({size_str} B)')
            time.sleep(0.25)

        idx = {
            'site': self.site.name, 'org_name': self.site.org_name,
            'base': self.site.base,
            'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'pages': pages_count, 'pdfs_saved': len(saved),
            'pdfs': saved,
        }
        (self.dir / 'index.json').write_text(json.dumps(idx, ensure_ascii=False, indent=2))
        print(f'  ✓ {self.site.name}: pages={pages_count} pdfs={len(saved)}')
        return idx


# ============================================================
# 4. Importer (MD → SQLite document)
# ============================================================
class DocumentImporter:
    def __init__(self, cfg: PipelineConfig):
        self.cfg = cfg

    def infer_doc_type(self, title: str) -> str:
        t = title.lower()
        if any(k in title for k in ['結論性意見', '結論', 'concluding observation']): return 'CO'
        if '國家報告' in title or 'national report' in t: return '國家報告'
        if any(k in title for k in ['影子報告','替代報告','平行報告','shadow']): return '影子報告'
        if any(k in title for k in ['一般性建議','general comment','general recommendation']): return '一般性建議'
        if any(k in title for k in ['法規檢視','不符合','法規清冊']): return '法律文件'
        if any(k in title for k in ['NAP','行動計畫','政策綱領','人權行動計畫']): return '國家人權行動計畫'
        if '問題清單' in title or 'LOIs' in title.upper(): return '問題清單 LOIs'
        if any(k in title for k in ['回應','回覆']): return '政府回應'
        if any(k in title for k in ['年報','統計','民意調查']): return '研究報告'
        if any(k in title for k in ['培訓','工作坊','讀書會','教材']): return '教育宣導'
        if '研究' in title: return '研究報告'
        if '法規' in title or '施行法' in title: return '法律文件'
        if any(k in title for k in ['指引','手冊','案例']): return '政府回應'
        return '政策文件'

    def infer_year(self, *texts: str) -> int | None:
        for text in texts:
            if not text: continue
            for m in re.finditer(r'(20[0-2]\d)', text):
                y = int(m.group(1))
                if 2007 <= y <= 2026: return y
            for m in re.finditer(r'(?:民國|中華民國)\s*(\d{2,3})', text):
                y = int(m.group(1)) + 1911
                if 2007 <= y <= 2026: return y
            for m in re.finditer(r'\b(9[6-9]|10\d|11[0-4])\s*(?:年|性別)', text):
                y = int(m.group(1)) + 1911
                if 2007 <= y <= 2026: return y
        return None

    def is_useful_md(self, md: Path) -> bool:
        name = md.name.lower()
        if 'index_' in name and 'detail' not in name:
            return False
        if name.startswith('page_') and 'subpage' not in name and 'file_' not in name:
            if not any(k in md.stem for k in ['detail','subpage','File_']):
                return False
        return True

    def extract_real_title(self, md: Path) -> tuple[str, str]:
        bl_re = re.compile(self.cfg.title_blacklist_re, re.I)
        try:
            text = md.read_text(errors='replace')[:8000]
        except Exception:
            return md.stem, ''
        url = ''
        for m in re.finditer(r'^>\s*來源[:]?\s*(http[^\s]+)', text, re.M):
            url = m.group(1).strip(); break
        in_body = False
        for line in text.split('\n')[:200]:
            s = line.strip()
            if s == '---': in_body = True; continue
            if not in_body or not s: continue
            if s.startswith('#') or s.startswith('>') or s.startswith('http'): continue
            if s.startswith('<!--'): continue
            if bl_re.match(s): continue
            s_clean = re.sub(r'^[\W_]+', '', s)
            if 12 <= len(s_clean) <= 250:
                return s_clean[:240], url
        for line in text.split('\n')[:5]:
            if line.startswith('# '):
                return line[2:].strip()[:240], url
        return md.stem, url

    def run(self, prefix: str = 'DOC-PIPE') -> dict:
        if not self.cfg.db_path.exists():
            print(f'❌ DB {self.cfg.db_path} missing')
            return {}
        if not self.cfg.official_dir.exists():
            print(f'❌ {self.cfg.official_dir} missing')
            return {}

        con = sqlite3.connect(self.cfg.db_path)
        cur = con.cursor()
        cur.execute(f"DELETE FROM document WHERE doc_id LIKE '{prefix}-%'")
        deleted = cur.rowcount
        con.commit()
        print(f'  Cleaned {deleted} prior {prefix} imports')

        inserted = 0
        seen_urls = set()
        by_type = defaultdict(int)
        by_site = defaultdict(int)

        for site_dir in sorted(self.cfg.official_dir.iterdir()):
            if not site_dir.is_dir() or site_dir.name.startswith('.'): continue
            site_name = site_dir.name
            issuing_org = self.cfg.issuer_map.get(site_name, site_name)
            pdf_dir = site_dir / 'pdf'
            md_dir = site_dir / 'md'

            # PDFs
            if pdf_dir.exists():
                for pdf in sorted(pdf_dir.glob('*.pdf')):
                    md_companion = md_dir / f'{pdf.stem}.md'
                    title, url = '', ''
                    content = ''
                    if md_companion.exists():
                        title, url = self.extract_real_title(md_companion)
                        content = md_companion.read_text(errors='replace')[:3000]
                    title = title or pdf.stem
                    key = url or f'pdf://{pdf.name}'
                    if key in seen_urls: continue
                    seen_urls.add(key)
                    doc_id = f"{prefix}-{site_name}-pdf-{abs(hash(str(pdf))) % 10000000}"
                    doc_type = self.infer_doc_type(title)
                    year = self.infer_year(title, content)
                    try:
                        cur.execute("""INSERT OR IGNORE INTO document
                            (doc_id, title, doc_type, issuing_org, year, language, license, public_status, source_url)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (doc_id, title[:300], doc_type, issuing_org, year, 'zh-tw',
                             'gov-public', 'public', url or pdf.name))
                        if cur.rowcount > 0:
                            inserted += 1
                            by_type[doc_type] += 1
                            by_site[site_name] += 1
                    except Exception as e:
                        print(f'  ⚠ {pdf.name}: {e}', file=sys.stderr)

            # Detail pages
            if md_dir.exists():
                for md in sorted(md_dir.glob('*.md')):
                    if (pdf_dir / f'{md.stem}.pdf').exists(): continue
                    if not self.is_useful_md(md): continue
                    title, url = self.extract_real_title(md)
                    if not title or len(title) < 12: continue
                    key = url or f'md://{md.name}'
                    if key in seen_urls: continue
                    seen_urls.add(key)
                    content = md.read_text(errors='replace')[:5000]
                    doc_id = f"{prefix}-{site_name}-page-{abs(hash(str(md))) % 10000000}"
                    doc_type = self.infer_doc_type(title)
                    year = self.infer_year(title, content)
                    try:
                        cur.execute("""INSERT OR IGNORE INTO document
                            (doc_id, title, doc_type, issuing_org, year, language, license, public_status, source_url)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (doc_id, title[:300], doc_type, issuing_org, year, 'zh-tw',
                             'gov-public', 'public', url))
                        if cur.rowcount > 0:
                            inserted += 1
                            by_type[doc_type] += 1
                            by_site[site_name] += 1
                    except Exception as e:
                        print(f'  ⚠ {md.name}: {e}', file=sys.stderr)

        con.commit()
        total = cur.execute("SELECT COUNT(*) FROM document").fetchone()[0]
        print(f'  ✓ inserted: {inserted} (total docs: {total})')
        return {'inserted': inserted, 'total': total,
                'by_site': dict(by_site), 'by_type': dict(by_type)}


# ============================================================
# 5. Passage Ingester (MD → passage / FTS)
# ============================================================
class PassageIngester:
    def __init__(self, cfg: PipelineConfig):
        self.cfg = cfg

    def slug_hash(self, s: str, n: int = 12) -> str:
        return hashlib.md5(s.encode('utf-8', errors='replace')).hexdigest()[:n]

    def split_paragraphs(self, text: str, par_min: int = 30, par_max: int = 600) -> list[str]:
        text = re.sub(r'\n{2,}', '\n\n', text)
        out = []
        for p in text.split('\n\n'):
            p = p.strip()
            if len(p) < par_min: continue
            if all(len(line.strip()) < 8 for line in p.split('\n')[:5] if line.strip()):
                continue
            if len(p) > par_max:
                buf = ''
                for c in re.split(r'(?<=[。!?;。!?])', p):
                    if len(buf) + len(c) > par_max and buf:
                        out.append(buf.strip()); buf = c
                    else:
                        buf += c
                if buf.strip(): out.append(buf.strip())
            else:
                out.append(p)
        return out

    def run(self, doc_prefix: str = 'DOC-PIPE',
            version_prefix: str = 'V-PIPE', passage_prefix: str = 'P-PIPE') -> dict:
        if not self.cfg.db_path.exists():
            print('❌ DB missing'); return {}
        con = sqlite3.connect(self.cfg.db_path)
        cur = con.cursor()
        # ensure passage / passage_fts tables exist
        try:
            cur.execute("SELECT 1 FROM passage LIMIT 1")
        except sqlite3.OperationalError:
            print('  ⚠ passage table missing — skip ingest')
            return {}

        # Pre-clean
        cur.execute(f"""DELETE FROM passage WHERE version_id IN
                       (SELECT version_id FROM document_version WHERE version_id LIKE '{version_prefix}-%')""")
        cur.execute(f"DELETE FROM document_version WHERE version_id LIKE '{version_prefix}-%'")
        con.commit()

        docs = cur.execute(
            f"SELECT doc_id, title, source_url FROM document WHERE doc_id LIKE '{doc_prefix}-%'"
        ).fetchall()
        added_pass = 0; added_v = 0

        for doc_id, title, source_url in docs:
            m = re.match(rf'{doc_prefix}-([^-]+)-(pdf|page)-(\d+)', doc_id)
            if not m: continue
            site, _kind, _ = m.groups()
            md_dir = self.cfg.official_dir / site / 'md'
            if not md_dir.exists(): continue

            # 找對應 .md
            target_md = None
            if source_url:
                for md in md_dir.glob('*.md'):
                    head = md.read_text(errors='replace')[:1500]
                    if source_url in head:
                        target_md = md; break
            if not target_md and title:
                for md in md_dir.glob('*.md'):
                    first = md.read_text(errors='replace')[:300]
                    if title[:30] in first:
                        target_md = md; break
            if not target_md: continue

            text = target_md.read_text(errors='replace')
            body_match = re.search(r'\n---\n+(.*)$', text, re.S)
            body = body_match.group(1) if body_match else text
            if len(body.strip()) < 100: continue

            v_id = f'{version_prefix}-{self.slug_hash(doc_id, 16)}'
            try:
                cur.execute("""INSERT OR IGNORE INTO document_version
                    (version_id, doc_id, version_label, release_date, file_path, is_current)
                    VALUES (?, ?, ?, ?, ?, ?)""",
                    (v_id, doc_id, 'v1 (pipeline)', '2026-05-04',
                     str(target_md), 1))
                if cur.rowcount > 0: added_v += 1
            except Exception:
                continue

            for i, p in enumerate(self.split_paragraphs(body)):
                pid = f'{passage_prefix}-{self.slug_hash(v_id+str(i), 14)}'
                try:
                    cur.execute("""INSERT OR IGNORE INTO passage
                        (passage_id, version_id, paragraph_no, raw_text, clean_text,
                         privacy_level, review_status)
                        VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (pid, v_id, str(i+1), p[:5000], p[:5000], '公開', 'AI初稿'))
                    if cur.rowcount > 0: added_pass += 1
                except Exception:
                    continue

        con.commit()
        total_p = cur.execute("SELECT COUNT(*) FROM passage").fetchone()[0]
        print(f'  ✓ versions: +{added_v}, passages: +{added_pass} (total: {total_p})')
        return {'versions': added_v, 'passages': added_pass, 'total_passages': total_p}


# ============================================================
# 6. Linker (PI ↔ passage)
# ============================================================
class EvidenceLinker:
    def __init__(self, cfg: PipelineConfig):
        self.cfg = cfg

    def run(self) -> dict:
        if not self.cfg.db_path.exists():
            return {}
        con = sqlite3.connect(self.cfg.db_path)
        cur = con.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS rel_issue_passage (
            issue_id TEXT, passage_id TEXT,
            keyword TEXT, score INTEGER,
            PRIMARY KEY (issue_id, passage_id)
        )""")
        cur.execute("DELETE FROM rel_issue_passage")
        total = 0; by_pi = {}
        for pi, kws in self.cfg.pi_keywords.items():
            seen = set()
            for kw in kws:
                try:
                    rows = cur.execute(
                        "SELECT passage_id FROM passage_fts WHERE passage_fts MATCH ? LIMIT 50",
                        (f'"{kw}"',)
                    ).fetchall()
                except Exception:
                    rows = cur.execute(
                        "SELECT passage_id FROM passage WHERE raw_text LIKE ? LIMIT 50",
                        (f'%{kw}%',)
                    ).fetchall()
                for (pid,) in rows:
                    if pid in seen: continue
                    seen.add(pid)
                    cur.execute("""INSERT OR IGNORE INTO rel_issue_passage
                        VALUES (?, ?, ?, ?)""", (pi, pid, kw, len(kw)))
                    if cur.rowcount > 0:
                        total += 1
                        by_pi[pi] = by_pi.get(pi, 0) + 1
            print(f'  {pi}: {by_pi.get(pi, 0)} 段')
        con.commit()
        print(f'  ✓ total: {total}')
        return {'total': total, 'by_pi': by_pi}


# ============================================================
# 7. Frequency Analyzer
# ============================================================
class FrequencyAnalyzer:
    def __init__(self, cfg: PipelineConfig):
        self.cfg = cfg

    def run(self, version_prefix: str = 'V-PIPE',
            out_json: Path | None = None) -> dict:
        if not self.cfg.db_path.exists():
            return {}
        con = sqlite3.connect(self.cfg.db_path)
        cur = con.cursor()
        rows = cur.execute(f"""
            SELECT p.raw_text, d.year
            FROM passage p
            JOIN document_version dv ON p.version_id = dv.version_id
            JOIN document d ON dv.doc_id = d.doc_id
            WHERE p.version_id LIKE '{version_prefix}-%' AND d.year IS NOT NULL
        """).fetchall()
        yearly = defaultdict(lambda: defaultdict(int))
        yearly_chars = defaultdict(int)
        for text, year in rows:
            if not text: continue
            yearly_chars[year] += len(text)
            for label, pattern in self.cfg.frequency_keywords.items():
                yearly[year][label] += len(re.findall(pattern, text, re.I))
        years = sorted(yearly.keys())
        rate = {label: [] for label in self.cfg.frequency_keywords}
        absolute = {label: [] for label in self.cfg.frequency_keywords}
        for y in years:
            for label in self.cfg.frequency_keywords:
                cnt = yearly[y][label]
                absolute[label].append({'year': y, 'count': cnt})
                rate[label].append({
                    'year': y,
                    'rate': round(cnt / max(yearly_chars[y], 1) * 10000, 2)
                })
        result = {
            'years': years,
            'absolute_counts': absolute,
            'rate_per_10k_chars': rate,
            'total_chars_by_year': dict(yearly_chars),
            'keywords_definition': self.cfg.frequency_keywords,
        }
        if out_json:
            out_json.parent.mkdir(parents=True, exist_ok=True)
            out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2))
            print(f'  ✓ {out_json}: {len(years)} years × {len(self.cfg.frequency_keywords)} keywords')
        return result


# ============================================================
# 8. Evidence Injector (HTML → HTML with evidence section)
# ============================================================
class EvidenceInjector:
    MARKER_START = '<!-- EVIDENCE-PIPELINE-START -->'
    MARKER_END = '<!-- EVIDENCE-PIPELINE-END -->'

    def __init__(self, cfg: PipelineConfig):
        self.cfg = cfg

    def render(self, rows: list, issue_id: str, trace_link: str | None) -> str:
        if not rows:
            return ''
        parts = [
            self.MARKER_START,
            '<section id="gov-evidence" style="margin-top:32px;background:#FAFAF7;padding:20px 24px;border-radius:8px;border-left:4px solid #4B2480;">',
            f'<h2 style="font-family:Noto Serif TC,serif;font-size:20px;color:#4B2480;margin:0 0 6px;">📜 政府 / 官網文件原文證據(共 {len(rows)} 段)</h2>',
            '<p style="color:#666;font-size:13px;line-height:1.6;margin-bottom:14px;">由本平台從官網爬取(evidence_pipeline)+ FTS5 全文比對。每段標註關鍵詞、機構、年份、出處。</p>',
        ]
        if trace_link:
            parts.append(
                f'<p style="font-size:12.5px;color:#5C2A7E;margin-bottom:18px;">'
                f'<strong>軌跡可查 →</strong> <a href="{trace_link}" '
                f'style="color:#4B2480;font-weight:600;">{issue_id} 完整追溯鏈</a></p>'
            )
        for raw_text, doc_title, issuer, year, kw in rows:
            snippet = (raw_text or '')[:340]
            parts.append(
                '<div style="background:#fff;padding:12px 16px;margin-bottom:10px;'
                'border-left:3px solid #C2185B;border-radius:0 4px 4px 0;'
                'box-shadow:0 1px 2px rgba(0,0,0,0.04);">'
                f'<div style="font-family:Inter,monospace;font-size:11px;color:#8E0E40;'
                f'font-weight:700;margin-bottom:5px;">'
                f'🔍 {html.escape(kw or "")} · {html.escape(issuer or "—")} · {year or "—"}</div>'
                f'<div style="font-size:13.5px;line-height:1.6;">{html.escape(snippet)}'
                f'{"…" if len(raw_text or "") > 340 else ""}</div>'
                f'<div style="font-size:11.5px;color:#5C5C5C;margin-top:6px;">'
                f'出處:{html.escape((doc_title or "—")[:120])}</div>'
                '</div>'
            )
        parts.append('</section>')
        parts.append(self.MARKER_END)
        return '\n'.join(parts)

    def remove_old(self, html_text: str) -> str:
        pattern = re.compile(
            re.escape(self.MARKER_START) + r'.*?' + re.escape(self.MARKER_END),
            re.S
        )
        return pattern.sub('', html_text)

    def run(self) -> dict:
        if not self.cfg.db_path.exists():
            return {}
        if not self.cfg.issues_html_dir or not self.cfg.issues_html_dir.exists():
            print(f'  (no issues dir, skip injection)')
            return {}
        con = sqlite3.connect(self.cfg.db_path)
        cur = con.cursor()
        updated = 0; total_appended = 0
        for issue_html in sorted(self.cfg.issues_html_dir.glob('*.html')):
            issue_id = issue_html.stem
            rows = cur.execute("""
                SELECT p.raw_text, d.title, d.issuing_org, d.year, rip.keyword
                FROM rel_issue_passage rip
                JOIN passage p ON rip.passage_id = p.passage_id
                JOIN document_version dv ON p.version_id = dv.version_id
                JOIN document d ON dv.doc_id = d.doc_id
                WHERE rip.issue_id = ?
                ORDER BY rip.score DESC, d.year DESC
                LIMIT 25
            """, (issue_id,)).fetchall()
            text = issue_html.read_text()
            text = self.remove_old(text)
            if not rows:
                issue_html.write_text(text); continue
            trace_link = (f'../trace/{issue_id}.html'
                          if self.cfg.trace_html_dir else None)
            evidence = self.render(rows, issue_id, trace_link)
            new_text = (text.replace('</main>', evidence + '\n</main>', 1)
                        if '</main>' in text else text + '\n' + evidence)
            issue_html.write_text(new_text)
            updated += 1
            total_appended += len(rows)
        print(f'  ✓ updated: {updated}, appended: {total_appended}')
        return {'updated': updated, 'appended': total_appended}


# ============================================================
# Top-level orchestrator
# ============================================================
def run_pipeline(cfg: PipelineConfig, steps: list[str]) -> dict:
    """one-shot entry point — step ∈ {fetch, import, ingest, link, analyze, inject}"""
    results = {}
    print(f'\n╔══ {cfg.platform_id.upper()} evidence pipeline ══╗')

    if 'fetch' in steps:
        print('\n▸ FETCH')
        for site in cfg.sites:
            results.setdefault('fetch', {})[site.name] = SiteCrawler(cfg, site).crawl()

    if 'import' in steps:
        print('\n▸ IMPORT')
        results['import'] = DocumentImporter(cfg).run(prefix=f'DOC-{cfg.platform_id.upper()}-PIPE')

    if 'ingest' in steps:
        print('\n▸ INGEST(passage / FTS)')
        results['ingest'] = PassageIngester(cfg).run(
            doc_prefix=f'DOC-{cfg.platform_id.upper()}-PIPE',
            version_prefix=f'V-{cfg.platform_id.upper()}-PIPE',
            passage_prefix=f'P-{cfg.platform_id.upper()}-PIPE'
        )

    if 'link' in steps:
        print('\n▸ LINK(PI ↔ passage)')
        results['link'] = EvidenceLinker(cfg).run()

    if 'analyze' in steps:
        print('\n▸ ANALYZE(frequency)')
        out_json = (cfg.official_dir.parent.parent / '_public' / 'api'
                    / f'{cfg.platform_id}_frequency.json')
        results['analyze'] = FrequencyAnalyzer(cfg).run(
            version_prefix=f'V-{cfg.platform_id.upper()}-PIPE',
            out_json=out_json
        )

    if 'inject' in steps:
        print('\n▸ INJECT(evidence → HTML)')
        results['inject'] = EvidenceInjector(cfg).run()

    print(f'\n╚══ {cfg.platform_id.upper()} pipeline done ══╝')
    return results
