"""
Hybrid Retrieval API: dense (FAISS) + sparse (BM25), combined via RRF.

Reciprocal Rank Fusion (RRF) merges the two ranked lists without needing
score normalization: RRF(d) = 1/(k+rank_dense) + 1/(k+rank_sparse).
This gives documents that appear high in BOTH lists a boost, while still
surfacing documents that only one method finds.

    from search import search
    hits = search("What are Tesla's biggest risks?", k=8)
    hits = search("recall 25V123", k=5)        # BM25 excels at exact terms

CLI:  python search.py "regulatory and safety risks"
"""

import pickle
import sqlite3

import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

import config

_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
RRF_K = 60          # standard RRF constant

_model = None
_faiss_index = None
_bm25 = None

def _load():
    global _model, _faiss_index, _bm25
    if _model is None:
        _model = SentenceTransformer(config.EMBED_MODEL)
        _faiss_index = faiss.read_index(config.FAISS_INDEX)
        with open(config.BM25_INDEX, "rb") as f:
            _bm25 = pickle.load(f)
    return _model, _faiss_index, _bm25

def search(query, k=8, source_type=None):
    model, fi, bm25 = _load()
    fetch_n = k * 5 if source_type else k * 3

    # --- dense retrieval (FAISS) ---
    q = (_QUERY_PREFIX + query) if "bge" in config.EMBED_MODEL.lower() else query
    qe = model.encode([q], normalize_embeddings=True).astype("float32")
    d_scores, d_ids = fi.search(qe, fetch_n)

    # --- sparse retrieval (BM25) ---
    tokens = query.lower().split()
    bm25_scores = bm25.get_scores(tokens)
    bm25_top = np.argsort(bm25_scores)[::-1][:fetch_n]

    # --- Reciprocal Rank Fusion ---
    rrf = {}
    for rank, fid in enumerate(d_ids[0]):
        if fid >= 0:
            rrf[int(fid)] = rrf.get(int(fid), 0) + 1.0 / (RRF_K + rank + 1)
    for rank, fid in enumerate(bm25_top):
        if bm25_scores[fid] > 0:
            rrf[int(fid)] = rrf.get(int(fid), 0) + 1.0 / (RRF_K + rank + 1)

    ranked = sorted(rrf.items(), key=lambda x: -x[1])

    # --- look up chunk text + metadata ---
    db = sqlite3.connect(config.CLEAN_DB)
    out = []
    for fid, score in ranked:
        row = db.execute("""SELECT source, source_type, title, url, published_at, text
                            FROM chunks WHERE faiss_id=?""", (fid,)).fetchone()
        if not row:
            continue
        if source_type and row[1] != source_type:
            continue
        out.append({"score": float(score), "source": row[0], "source_type": row[1],
                    "title": row[2], "url": row[3], "published_at": row[4], "text": row[5]})
        if len(out) >= k:
            break
    db.close()
    return out

if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "What are the biggest risks facing Tesla?"
    print(f"Query: {q}\n")
    for r in search(q, k=5):
        print(f"[{r['score']:.4f}] {r['source']:13s} {r['published_at']}  {r['title'][:65]}")
        print("    ", r["text"][:170].replace("\n", " "), "\n")
