"""
Task 1 - Live Data Collection  (Tesla, single unified collector).

Merges collect_tesla.py + collect_extra.py into one script with one run order.

Sources:
  1. SEC EDGAR     company filings 10-K / 10-Q / 8-K + Exhibit 99.x decks
  2. GDELT          news, multi-theme, full text via trafilatura
  3. Google News    second independent news feed
  4. arXiv          EV / autonomy research (industry-trend context)
  5. IR PDFs        quarterly shareholder decks (full text + tables)
  6. Yahoo Finance  daily OHLCV stock prices
  7. NHTSA          safety recalls + consumer complaints
  8. StockTwits     retail investor sentiment stream
  9. Wikipedia      company profile for dashboard overview

All content stored FULL and UNCHUNKED in data/tesla_intel.db.

Run:  python collectors/collect.py
      (from the project root, so data/ resolves correctly)
"""

import io, json, os, re, sqlite3, time, urllib.parse, warnings
from datetime import datetime, timezone

import feedparser
import pdfplumber
import requests
import trafilatura
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

# ============================================================ configuration ==
COMPANY    = "Tesla"
CIK        = "0001318605"
TICKER     = "TSLA"
START_DATE = "2025-01-01"
END_DATE   = "2026-06-22"
DB_PATH    = "data/tesla_intel.db"

NEWS_QUERIES = ['"Tesla"', '"Tesla" robotaxi', '"Tesla" Optimus',
                '"Tesla" "Full Self-Driving"', '"Tesla" deliveries',
                '"Tesla" earnings', '"Tesla" Megapack']

ARXIV_QUERY = ('all:Tesla AND (all:autonomous OR all:"self-driving" '
               'OR all:"electric vehicle" OR all:battery)')

PDF_URLS = ["https://assets-ir.tesla.com/tesla-contents/IR/TSLA-Q4-2025-Update.pdf"]
IR_PAGES = ["https://ir.tesla.com/"]

NHTSA_MODELS = ["Model 3", "Model Y", "Model S", "Model X", "Cybertruck"]
NHTSA_YEARS  = [2024, 2025, 2026]

# NOTE: replace with your real email — SEC blocks requests without it.
SEC_HEADERS  = {"User-Agent": "SRH Heidelberg NLP Project - AryaDeepak.Shinde@stud.srh-university.de"}
WEB_HEADERS  = {"User-Agent": "Mozilla/5.0 (compatible; SRH-NLP-Project/0.1)"}
WIKI_HEADERS = {"User-Agent": "SRH-NLP-Project/0.1 (student project; contact: AryaDeepak.Shinde@stud.srh-university.de)"}

# ================================================================ database ==
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    source        TEXT NOT NULL,
    source_type   TEXT NOT NULL,
    doc_id        TEXT NOT NULL UNIQUE,
    title         TEXT,
    url           TEXT,
    author        TEXT,
    published_at  TEXT,
    content       TEXT,
    metadata      TEXT,
    collected_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_source    ON documents(source);
CREATE INDEX IF NOT EXISTS idx_published ON documents(published_at);
"""

def get_conn():
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn

def save_doc(conn, *, source, source_type, doc_id, title, url,
             author, published_at, content, metadata=None):
    if not content or not content.strip():
        return 0
    cur = conn.execute(
        """INSERT OR IGNORE INTO documents
           (source, source_type, doc_id, title, url, author,
            published_at, content, metadata, collected_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (source, source_type, doc_id, title, url, author, published_at,
         content, json.dumps(metadata or {}),
         datetime.now(timezone.utc).isoformat()))
    conn.commit()
    return cur.rowcount

# ================================================================= helpers ==
def html_to_text(html):
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    return " ".join(soup.get_text(" ").split())

def extract_article(url):
    try:
        dl = trafilatura.fetch_url(url)
        return trafilatura.extract(dl, include_comments=False, include_tables=False) if dl else None
    except Exception:
        return None

def pdf_bytes_to_text(data):
    parts = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)

# ========================================================= 1. SEC EDGAR ==
def collect_sec(conn):
    data = requests.get(f"https://data.sec.gov/submissions/CIK{CIK}.json",
                        headers=SEC_HEADERS, timeout=30).json()
    r = data["filings"]["recent"]
    saved = 0
    for form, acc, fdate, primdoc in zip(
            r["form"], r["accessionNumber"], r["filingDate"], r["primaryDocument"]):
        if form not in ("10-K", "10-Q", "8-K") or not (START_DATE <= fdate <= END_DATE):
            continue
        base = (f"https://www.sec.gov/Archives/edgar/data/"
                f"{int(CIK)}/{acc.replace('-', '')}")
        targets = [(primdoc, "primary")]
        if form == "8-K":
            try:
                idx = requests.get(f"{base}/index.json",
                                   headers=SEC_HEADERS, timeout=30).json()
                for it in idx["directory"]["item"]:
                    nm = it["name"]
                    if (nm != primdoc and nm.lower().endswith((".htm", ".html"))
                            and "99" in nm.lower()):
                        targets.append((nm, "exhibit_99"))
                time.sleep(0.3)
            except Exception as e:
                print(f"  [SEC index] {acc}: {e}")
        for nm, role in targets:
            url = f"{base}/{nm}"
            try:
                text = html_to_text(requests.get(url, headers=SEC_HEADERS, timeout=60).text)
            except Exception as e:
                print(f"  [SEC] {nm}: {e}"); continue
            label = "exhibit" if role == "exhibit_99" else form
            saved += save_doc(conn, source="sec_edgar", source_type="company",
                doc_id=url, title=f"{COMPANY} {label} ({fdate})", url=url,
                author="SEC EDGAR", published_at=fdate, content=text,
                metadata={"form": form, "role": role})
            time.sleep(0.4)
    return saved

# =========================================================== 2. GDELT news ==
def collect_gdelt(conn):
    saved = 0
    for qterm in NEWS_QUERIES:
        params = {"query": f"{qterm} sourcelang:english", "mode": "ArtList",
                  "format": "json", "maxrecords": 60,
                  "startdatetime": START_DATE.replace("-", "") + "000000",
                  "enddatetime": END_DATE.replace("-", "") + "235959", "sort": "DateDesc"}
        url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode(params)
        try:
            resp = requests.get(url, headers=WEB_HEADERS, timeout=60)
            if not resp.text.strip().startswith("{"):
                print(f"  [GDELT] rate-limited on {qterm!r}"); time.sleep(6); continue
            articles = resp.json().get("articles", [])
        except Exception as e:
            print(f"  [GDELT] {qterm!r}: {e}"); continue
        for a in articles:
            link = a.get("url")
            if not link:
                continue
            text = extract_article(link)
            if not text:
                continue
            pub = a.get("seendate", "")
            try:
                pub = datetime.strptime(pub, "%Y%m%dT%H%M%SZ").date().isoformat()
            except ValueError:
                pass
            saved += save_doc(conn, source="gdelt_news", source_type="news",
                doc_id=link, title=a.get("title"), url=link, author=a.get("domain"),
                published_at=pub, content=text,
                metadata={"domain": a.get("domain"), "query": qterm})
            time.sleep(0.25)
        time.sleep(6)   # GDELT free tier: 1 request per 5 seconds
    return saved

# ======================================================== 3. Google News ==
def collect_google_news(conn):
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(COMPANY) +
           "&hl=en-US&gl=US&ceid=US:en")
    feed = feedparser.parse(url)
    saved = 0
    for e in feed.entries[:100]:
        pub = ""
        if getattr(e, "published_parsed", None):
            pub = datetime(*e.published_parsed[:6]).date().isoformat()
        if pub and not (START_DATE <= pub <= END_DATE):
            continue
        text = extract_article(e.link) or e.title
        saved += save_doc(conn, source="google_news", source_type="news",
            doc_id=e.link, title=e.title, url=e.link,
            author=getattr(getattr(e, "source", None), "title", ""),
            published_at=pub, content=text, metadata={})
        time.sleep(0.2)
    return saved

# =============================================================== 4. arXiv ==
def collect_arxiv(conn):
    params = {"search_query": ARXIV_QUERY, "start": 0, "max_results": 50,
              "sortBy": "submittedDate", "sortOrder": "descending"}
    feed = feedparser.parse("http://export.arxiv.org/api/query?" +
                            urllib.parse.urlencode(params))
    saved = 0
    for e in feed.entries:
        pub = e.published[:10]
        if not (START_DATE <= pub <= END_DATE):
            continue
        authors = ", ".join(a.name for a in getattr(e, "authors", []))
        saved += save_doc(conn, source="arxiv", source_type="research",
            doc_id=e.id, title=e.title.strip(), url=e.link, author=authors,
            published_at=pub, content=e.summary.strip(),
            metadata={"categories": [t.term for t in getattr(e, "tags", [])]})
    return saved

# ============================================================= 5. IR PDFs ==
def _discover_pdfs(page_url):
    try:
        html = requests.get(page_url, headers=WEB_HEADERS, timeout=30).text
        soup = BeautifulSoup(html, "lxml")
        return list(dict.fromkeys(
            urllib.parse.urljoin(page_url, a["href"])
            for a in soup.find_all("a", href=True) if ".pdf" in a["href"].lower()))
    except Exception as e:
        print(f"  [PDF discover] {page_url}: {e}"); return []

def collect_pdfs(conn):
    urls = list(PDF_URLS)
    for page in IR_PAGES:
        urls += _discover_pdfs(page)
    saved = 0
    for url in list(dict.fromkeys(urls)):
        try:
            resp = requests.get(url, headers=WEB_HEADERS, timeout=90)
            resp.raise_for_status()
            text = pdf_bytes_to_text(resp.content)
        except Exception as e:
            print(f"  [PDF] {url}: {e}"); continue
        saved += save_doc(conn, source="ir_pdf", source_type="company",
            doc_id=url, title=url.split("/")[-1], url=url,
            author=f"{COMPANY} IR", published_at="", content=text,
            metadata={"filetype": "pdf"})
        time.sleep(0.5)
    return saved

# =========================================================== 6. Stock prices ==
def collect_stock(conn):
    p1 = int(datetime.fromisoformat(START_DATE).replace(tzinfo=timezone.utc).timestamp())
    p2 = int(datetime.fromisoformat(END_DATE).replace(tzinfo=timezone.utc).timestamp()) + 86400
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{TICKER}"
           f"?period1={p1}&period2={p2}&interval=1d")
    try:
        res = requests.get(url, headers=WEB_HEADERS, timeout=30).json()["chart"]["result"][0]
        ts = res["timestamp"]; q = res["indicators"]["quote"][0]
        rows = ["Date,Open,High,Low,Close,Volume"]
        for i, t in enumerate(ts):
            d = datetime.fromtimestamp(t, timezone.utc).date().isoformat()
            rows.append(f"{d},{q['open'][i]},{q['high'][i]},"
                        f"{q['low'][i]},{q['close'][i]},{q['volume'][i]}")
        csv_text = "\n".join(rows)
    except Exception as e:
        print(f"  [STOCK] {e}"); return 0
    return save_doc(conn, source="yahoo_prices", source_type="market",
        doc_id=f"{TICKER}-{START_DATE}-{END_DATE}",
        title=f"{COMPANY} daily prices {START_DATE}..{END_DATE}", url=url,
        author="Yahoo Finance", published_at=END_DATE, content=csv_text,
        metadata={"symbol": TICKER, "rows": len(rows) - 1})

# ================================================================= 7. NHTSA ==
def collect_nhtsa(conn):
    saved = 0
    for model in NHTSA_MODELS:
        for year in NHTSA_YEARS:
            base = {"make": "TESLA", "model": model, "modelYear": year}
            # recalls
            try:
                for rec in requests.get(
                        "https://api.nhtsa.gov/recalls/recallsByVehicle",
                        params=base, headers=WEB_HEADERS, timeout=30
                ).json().get("results", []):
                    camp = rec.get("NHTSACampaignNumber"); 
                    if not camp: continue
                    content = "\n".join(filter(None, [
                        f"Component: {rec.get('Component','')}",
                        f"Summary: {rec.get('Summary','')}",
                        f"Consequence: {rec.get('Consequence','')}",
                        f"Remedy: {rec.get('Remedy','')}",
                        f"Notes: {rec.get('Notes','')}",
                    ]))
                    saved += save_doc(conn, source="nhtsa_recall",
                        source_type="regulatory",
                        doc_id=f"recall:{camp}",
                        title=f"Recall {camp}: {rec.get('Component','')[:60]}",
                        url=f"https://www.nhtsa.gov/recalls?nhtsaId={camp}",
                        author="NHTSA", published_at=rec.get("ReportReceivedDate",""),
                        content=content,
                        metadata={"model": model, "modelYear": year, "campaign": camp})
            except Exception as e:
                print(f"  [NHTSA recall] {model} {year}: {e}")
            # complaints (capped at 40 per model-year)
            try:
                for comp in requests.get(
                        "https://api.nhtsa.gov/complaints/complaintsByVehicle",
                        params=base, headers=WEB_HEADERS, timeout=30
                ).json().get("results", [])[:40]:
                    odi = comp.get("odiNumber"); 
                    if not odi: continue
                    saved += save_doc(conn, source="nhtsa_complaint",
                        source_type="regulatory",
                        doc_id=f"complaint:{odi}",
                        title=f"Complaint {odi} ({model} {year})",
                        url=f"https://www.nhtsa.gov/vehicle/{year}/TESLA",
                        author="NHTSA / consumer",
                        published_at=str(comp.get("dateComplaintFiled","")),
                        content=comp.get("summary",""),
                        metadata={"model": model, "modelYear": year,
                                  "crash": comp.get("crash"),
                                  "fire": comp.get("fire"),
                                  "injuries": comp.get("numberOfInjuries"),
                                  "deaths": comp.get("numberOfDeaths")})
            except Exception as e:
                print(f"  [NHTSA complaint] {model} {year}: {e}")
            time.sleep(0.3)
    return saved

# ============================================================ 8. StockTwits ==
def collect_stocktwits(conn):
    url = f"https://api.stocktwits.com/api/2/streams/symbol/{TICKER}.json"
    try:
        resp = requests.get(url, headers=WEB_HEADERS, timeout=30)
        if resp.status_code != 200:
            print(f"  [StockTwits] HTTP {resp.status_code} - skipping"); return 0
        messages = resp.json().get("messages", [])
    except Exception as e:
        print(f"  [StockTwits] {e}"); return 0
    saved = 0
    for m in messages:
        sent = (m.get("entities") or {}).get("sentiment") or {}
        label = sent.get("basic") if isinstance(sent, dict) else None
        body = m.get("body", ""); mid = m.get("id")
        saved += save_doc(conn, source="stocktwits", source_type="community",
            doc_id=f"stocktwits:{mid}", title=body[:60] or f"msg {mid}",
            url=f"https://stocktwits.com/message/{mid}",
            author=(m.get("user") or {}).get("username",""),
            published_at=(m.get("created_at","") or "")[:10],
            content=body, metadata={"sentiment": label})
    return saved

# ============================================================= 9. Wikipedia ==
def collect_wikipedia(conn):
    params = {"action": "query", "prop": "extracts", "explaintext": 1,
              "redirects": 1, "titles": "Tesla, Inc.", "format": "json"}
    try:
        pages = requests.get("https://en.wikipedia.org/w/api.php",
                             params=params, headers=WIKI_HEADERS,
                             timeout=30).json()["query"]["pages"]
    except Exception as e:
        print(f"  [Wikipedia] {e}"); return 0
    saved = 0
    for _, page in pages.items():
        saved += save_doc(conn, source="wikipedia", source_type="reference",
            doc_id="wikipedia:Tesla_Inc", title=page.get("title","Tesla, Inc."),
            url="https://en.wikipedia.org/wiki/Tesla,_Inc.",
            author="Wikipedia",
            published_at=datetime.now(timezone.utc).date().isoformat(),
            content=page.get("extract",""), metadata={})
    return saved

# ================================================================== main ==
if __name__ == "__main__":
    conn = get_conn()
    print(f"Collecting data for {COMPANY}  ({START_DATE} -> {END_DATE})\n")
    steps = [
        ("SEC EDGAR (filings + exhibits)", collect_sec),
        ("GDELT news (multi-theme)",       collect_gdelt),
        ("Google News",                    collect_google_news),
        ("arXiv (research trends)",        collect_arxiv),
        ("IR PDFs (quarterly decks)",      collect_pdfs),
        ("Stock prices (Yahoo Finance)",   collect_stock),
        ("NHTSA (recalls + complaints)",   collect_nhtsa),
        ("StockTwits (sentiment)",         collect_stocktwits),
        ("Wikipedia (company profile)",    collect_wikipedia),
    ]
    for name, fn in steps:
        n = fn(conn)
        print(f"  {name:40s}: {n} new docs")

    total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    print(f"\nTotal in DB: {total}")
    for s, c in conn.execute("SELECT source, COUNT(*) FROM documents GROUP BY source ORDER BY 2 DESC"):
        print(f"  {s:20s}: {c}")
    conn.close()
