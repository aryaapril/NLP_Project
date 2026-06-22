"""
Task 4 - Strategic Intelligence Engine.

Turns retrieved evidence into structured Opportunities, Risks and Trends for the
dashboard. For each theme it:
  1. retrieves evidence with search.py (RAG),
  2. asks the local LLM to extract structured items grounded ONLY in that evidence,
  3. resolves each item's cited evidence_ids back to real sources (provenance).

Output: data/intelligence.json   (consumed by the Streamlit dashboard).

Run:  python engine.py        (LLM must be importable; see llm.py)
"""

import json
import config
from search import search
from llm import chat_json

# --- each theme is answered from its own targeted retrieval queries ---------- #
THEMES = {
    "opportunities": [
        "Tesla new markets and international expansion",
        "Tesla robotaxi and full self-driving opportunity",
        "Tesla energy storage Megapack growth",
        "Tesla Optimus humanoid robot and AI",
        "Tesla new products, models and partnerships",
    ],
    "risks": [
        "Tesla regulatory, legal and compliance risk",
        "Tesla safety recalls and federal investigations",
        "Tesla competition and loss of market share",
        "Tesla declining deliveries and weakening demand",
        "Tesla production, supply chain and margin pressure",
    ],
    "trends": [
        "electric vehicle market and adoption trend",
        "autonomous driving and self-driving technology trend",
        "AI, robotics and compute industry trend",
        "Tesla pricing, incentives and demand shift",
        "energy transition and battery storage trend",
    ],
}

# --- per-theme output schema (fields match the dashboard panels) ------------- #
SCHEMAS = {
    "opportunities": ('{"opportunities": [{"title": str, '
        '"impact": "High"|"Medium"|"Low", '
        '"description": str (80-120 words explaining the opportunity with specific facts and figures from evidence), '
        '"evidence_ids": [int], "confidence": float between 0 and 1}]}'),
    "risks": ('{"risks": [{"title": str, '
        '"category": "Regulatory"|"Competitive"|"Demand"|"Operational"|"Financial"|"Safety", '
        '"severity": "High"|"Medium"|"Low", '
        '"description": str (80-120 words explaining the risk with specific facts and figures from evidence), '
        '"evidence_ids": [int], "confidence": float between 0 and 1}]}'),
    "trends": ('{"trends": [{"title": str, '
        '"direction": "Rising"|"Falling"|"Emerging", '
        '"description": str (80-120 words explaining the trend with specific facts and figures from evidence), '
        '"evidence_ids": [int], "confidence": float between 0 and 1}]}'),
}

N_ITEMS      = 5     # items to extract per theme
PER_QUERY_K  = 5     # chunks retrieved per query
MAX_EVIDENCE = 14    # evidence chunks shown to the LLM per theme

# --------------------------------------------------------------------------- #
def gather_evidence(queries):
    """Run each query, merge results, keep the best-scoring unique chunks."""
    pool = {}
    for q in queries:
        for h in search(q, k=PER_QUERY_K):
            key = h["text"][:120]
            if key not in pool or h["score"] > pool[key]["score"]:
                pool[key] = h
    return sorted(pool.values(), key=lambda x: -x["score"])[:MAX_EVIDENCE]

def evidence_block(hits):
    lines = []
    for i, h in enumerate(hits, 1):
        lines.append(f"[{i}] ({h['source']}, {h.get('published_at') or 'n/a'}) "
                     f"{h['title']}\n{h['text']}")
    return "\n\n".join(lines)

def analyze_theme(theme):
    hits = gather_evidence(THEMES[theme])
    system = ("You are a strategic intelligence analyst for Tesla. "
              "Use ONLY the numbered evidence provided; do not invent facts. "
              "Every item MUST cite the evidence ids that support it.")
    user = (f"Evidence:\n\n{evidence_block(hits)}\n\n"
            f"From the evidence above, identify the {N_ITEMS} most important "
            f"{theme} for Tesla. Respond ONLY with JSON of the form {SCHEMAS[theme]}. "
            f"Base confidence on how many independent evidence items support the point "
            f"and how consistent they are.")
    result = chat_json(system, user, max_tokens=1800)
    items = result.get(theme, result if isinstance(result, list) else [])

    # resolve cited evidence_ids -> real provenance
    for it in items:
        ev = []
        for eid in it.get("evidence_ids", []):
            try:
                idx = int(eid)
            except (ValueError, TypeError):
                continue
            if 1 <= idx <= len(hits):
                h = hits[idx - 1]
                ev.append({"source": h["source"], "title": h["title"],
                           "url": h["url"], "date": h["published_at"]})
        it["evidence"] = ev
        it["evidence_count"] = len(ev)
    return items, hits

def run():
    out = {}
    for theme in THEMES:
        print(f"Analyzing {theme} ...")
        items, hits = analyze_theme(theme)
        out[theme] = items
        print(f"  -> {len(items)} {theme} from {len(hits)} evidence chunks")

    with open("data/intelligence.json", "w") as f:
        json.dump(out, f, indent=2)
    print("\nSaved data/intelligence.json\n")

    for theme, items in out.items():
        print(f"=== {theme.upper()} ===")
        for it in items:
            level = it.get("impact") or it.get("severity") or it.get("direction") or ""
            conf = it.get("confidence", "?")
            print(f"  [{conf}] {str(level):8s} {it.get('title','')}  "
                  f"({it.get('evidence_count', 0)} cites)")
        print()

if __name__ == "__main__":
    run()
