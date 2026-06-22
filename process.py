"""
Task 3 - Information Processing: clean, deduplicate, rebalance, normalize.

Reads the raw corpus (config.RAW_DB) and writes a cleaned corpus
(config.CLEAN_DB -> table documents_clean). No chunking here; that's Task 2.

Pipeline:
  1. Normalize whitespace; drop near-empty docs.
  2. Exact dedup via SHA1 of normalized content.
  3. Near-duplicate dedup for NEWS (syndicated stories) by title similarity,
     keeping the longest version.
  4. Rebalance NHTSA complaints: keep the most safety-relevant, capped, so they
     stop being ~38% of the corpus.
  5. Normalize published_at to ISO yyyy-mm-dd (handles NHTSA MM/DD/YYYY, epochs).

Run:  python process.py
"""

import re, json, sqlite3, hashlib
from datetime import datetime, timezone
from difflib import SequenceMatcher

import config

# --------------------------------------------------------------------------- #
def norm_ws(t):
    return re.sub(r"\s+", " ", (t or "")).strip()

def content_hash(t):
    return hashlib.sha1(norm_ws(t).lower().encode("utf-8")).hexdigest()

def title_sig(t):
    return re.sub(r"[^a-z0-9 ]", "", norm_ws(t).lower())

def norm_date(s):
    s = (s or "").strip()
    if not s:
        return ""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)            # already ISO
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)        # NHTSA MM/DD/YYYY
    if m:
        return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    if s.isdigit() and len(s) >= 12:                       # epoch millis
        try:
            return datetime.fromtimestamp(int(s) / 1000, timezone.utc).date().isoformat()
        except Exception:
            pass
    return s

# --------------------------------------------------------------------------- #
def dedup_news(docs, thresh=config.NEWS_DUP_THRESHOLD):
    """Collapse syndicated news: same story under different URLs/domains."""
    kept = []
    for d in sorted(docs, key=lambda x: -len(x["content"])):   # keep the fullest copy
        sig = title_sig(d["title"])
        if any(SequenceMatcher(None, sig, title_sig(k["title"])).ratio() >= thresh for k in kept):
            continue
        kept.append(d)
    return kept

def rebalance_complaints(docs, cap=config.MAX_COMPLAINTS):
    """Keep the most safety-relevant complaints; drop the long tail of minor gripes."""
    def score(d):
        md = json.loads(d["metadata"] or "{}")
        sev = 0
        if md.get("crash") in (True, "true", "Yes", 1): sev += 2
        if md.get("fire")  in (True, "true", "Yes", 1): sev += 2
        if md.get("injuries"): sev += 1
        if md.get("deaths"):   sev += 3
        kw = d["content"].lower()
        if any(w in kw for w in ["fsd", "full self", "autopilot", "brake",
                                 "fire", "crash", "steering", "acceleration", "phantom"]):
            sev += 1
        return (sev, len(d["content"]))
    return sorted(docs, key=score, reverse=True)[:cap]

# --------------------------------------------------------------------------- #
def write_clean(rows):
    db = sqlite3.connect(config.CLEAN_DB)
    db.execute("DROP TABLE IF EXISTS documents_clean")
    db.execute("""
        CREATE TABLE documents_clean (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT, source_type TEXT, doc_id TEXT, title TEXT, url TEXT,
            author TEXT, published_at TEXT, content TEXT, metadata TEXT,
            content_hash TEXT, collected_at TEXT)""")
    db.executemany("""
        INSERT INTO documents_clean
        (source, source_type, doc_id, title, url, author, published_at,
         content, metadata, content_hash, collected_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        [(d["source"], d["source_type"], d["doc_id"], d["title"], d["url"],
          d["author"], d["published_at"], d["content"], d["metadata"], d["hash"],
          d["collected_at"])
         for d in rows])
    db.commit(); db.close()

def run():
    raw = sqlite3.connect(config.RAW_DB)
    rows = raw.execute("""SELECT source, source_type, doc_id, title, url, author,
                                 published_at, content, metadata, collected_at FROM documents""").fetchall()
    raw.close()
    n_raw = len(rows)

    # 1 + 2: clean, drop empties, exact dedup
    seen, cleaned = set(), []
    drop_empty = drop_exact = 0
    for (source, stype, doc_id, title, url, author, pub, content, md, cat) in rows:
        # preserve CSV line breaks for market data; normalize everything else
        content = content.strip() if stype == "market" else norm_ws(content)
        if len(content) < config.MIN_CONTENT_CHARS:
            drop_empty += 1; continue
        h = content_hash(content)
        if h in seen:
            drop_exact += 1; continue
        seen.add(h)
        cleaned.append(dict(source=source, source_type=stype, doc_id=doc_id,
                            title=title or "", url=url, author=author,
                            published_at=norm_date(pub), content=content,
                            metadata=md, hash=h, collected_at=cat or ""))

    # 3: near-dup news ; 4: rebalance complaints
    news        = [d for d in cleaned if d["source_type"] == "news"]
    complaints  = [d for d in cleaned if d["source"] == "nhtsa_complaint"]
    rest        = [d for d in cleaned if d["source_type"] != "news" and d["source"] != "nhtsa_complaint"]

    kept_news       = dedup_news(news)
    kept_complaints = rebalance_complaints(complaints)
    final = kept_news + kept_complaints + rest

    write_clean(final)

    # ---- report ----
    print(f"Raw documents          : {n_raw}")
    print(f"  dropped (near-empty) : {drop_empty}")
    print(f"  dropped (exact dup)  : {drop_exact}")
    print(f"  news: {len(news)} -> {len(kept_news)} (removed {len(news)-len(kept_news)} syndicated dups)")
    print(f"  complaints: {len(complaints)} -> {len(kept_complaints)} (capped at {config.MAX_COMPLAINTS})")
    print(f"Clean documents        : {len(final)}\n")
    db = sqlite3.connect(config.CLEAN_DB)
    print("Clean corpus by source:")
    for s, c in db.execute("SELECT source, COUNT(*) FROM documents_clean GROUP BY source ORDER BY 2 DESC"):
        print(f"  {s:15s}: {c}")
    db.close()

if __name__ == "__main__":
    run()
