"""
Full pipeline: collect -> clean -> index -> sentiment -> intelligence -> advice.

    python run_pipeline.py              # full pipeline (collect + analyze)
    python run_pipeline.py --skip-collect   # skip collection (data already present)

Or import from the dashboard:
    from run_pipeline import run_analysis   # analysis only (steps 2-6)
    from run_pipeline import run_full       # everything
"""

import os, sys, time

def run_collection():
    """Step 1: collect live data from all 9 sources."""
    print(f"\n{'='*60}\n[1/6] Collecting live data (9 sources)\n{'='*60}")
    t = time.time()
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "collectors"))
    import importlib
    collect = importlib.import_module("collect")
    conn = collect.get_conn()
    for name, fn in [
        ("SEC EDGAR",    collect.collect_sec),
        ("GDELT news",   collect.collect_gdelt),
        ("Google News",  collect.collect_google_news),
        ("arXiv",        collect.collect_arxiv),
        ("IR PDFs",      collect.collect_pdfs),
        ("Stock prices", collect.collect_stock),
        ("NHTSA",        collect.collect_nhtsa),
        ("StockTwits",   collect.collect_stocktwits),
        ("Wikipedia",    collect.collect_wikipedia),
    ]:
        n = fn(conn)
        print(f"  {name:20s}: {n} new docs")
    total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    print(f"  Total in DB: {total}")
    conn.close()
    print(f"  [Collection done in {time.time()-t:.0f}s]")

def run_analysis():
    """Steps 2-6: clean -> index -> sentiment -> intelligence -> advice."""
    import process, build_index, sentiment, engine, advisor
    stages = [
        ("Clean & deduplicate",            process.run),
        ("Chunk, embed & index (Hybrid)",  build_index.build),
        ("Sentiment analysis",             sentiment.run),
        ("Strategic intelligence engine",  engine.run),
        ("Recommendations & CEO briefing", advisor.run),
    ]
    for i, (name, fn) in enumerate(stages, 2):  # numbering starts at 2
        print(f"\n{'='*60}\n[{i}/6] {name}\n{'='*60}")
        t = time.time()
        fn()
        print(f"  [{name} done in {time.time()-t:.0f}s]")
    print("\n✅ Pipeline complete.")

def run_full():
    """Full pipeline: collect then analyze."""
    run_collection()
    run_analysis()

if __name__ == "__main__":
    if "--skip-collect" in sys.argv:
        run_analysis()
    else:
        run_full()
