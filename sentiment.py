"""
Sentiment analysis (precomputed by the pipeline).

  * Public sentiment: StockTwits Bullish/Bearish/Neutral labels.
  * News sentiment: FinBERT over news headlines AND first 300 chars of content,
    averaged for a more robust signal than headlines alone.
  * Daily trend + overall score.

Writes data/sentiment.json.
"""

import json
import sqlite3
from collections import Counter, defaultdict

import config

def _finbert():
    import torch
    from transformers import pipeline
    device = 0 if torch.cuda.is_available() else -1
    return pipeline("sentiment-analysis", model="ProsusAI/finbert",
                    truncation=True, device=device)

def run():
    db = sqlite3.connect(config.CLEAN_DB)

    # --- public sentiment (StockTwits) ---
    st_counts = Counter({"Bullish": 0, "Bearish": 0, "Neutral": 0})
    for (md,) in db.execute("SELECT metadata FROM documents_clean WHERE source='stocktwits'"):
        st_counts[json.loads(md).get("sentiment") or "Neutral"] += 1

    # --- news sentiment (FinBERT on headline + lead paragraph) ---
    news = db.execute("""SELECT title, content, published_at FROM documents_clean
                         WHERE source_type='news' AND title!='' ORDER BY published_at""").fetchall()
    db.close()

    clf = _finbert()
    val = {"positive": 1, "neutral": 0, "negative": -1}
    label_counts, by_day = Counter(), defaultdict(list)
    details = []

    for title, content, date in news:
        # score headline + lead paragraph for more robust signal
        texts = [title[:300]]
        if content and len(content) > 50:
            texts.append(content[:300])
        results = clf(texts)
        # average the scores
        avg_val = sum(val.get(r["label"].lower(), 0) for r in results) / len(results)
        label = "positive" if avg_val > 0.3 else ("negative" if avg_val < -0.3 else "neutral")
        label_counts[label.capitalize()] += 1
        if date:
            by_day[date[:10]].append(avg_val)
        details.append({"title": title[:80], "label": label, "date": date[:10] if date else ""})

    trend = [{"date": d, "score": round(sum(v)/len(v), 3)}
             for d, v in sorted(by_day.items())]

    # overall summary score
    total_val = sum(val.get(d["label"], 0) for d in details)
    overall = "Positive" if total_val > len(details)*0.1 else \
              "Negative" if total_val < -len(details)*0.1 else "Mixed"

    out = {
        "stocktwits": dict(st_counts),
        "news_counts": dict(label_counts),
        "news_trend": trend,
        "overall": overall,
        "total_articles": len(details),
    }
    with open("data/sentiment.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"Sentiment -> data/sentiment.json "
          f"({sum(st_counts.values())} StockTwits, {len(details)} articles, overall={overall})")

if __name__ == "__main__":
    run()
