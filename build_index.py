"""
Task 2 - Knowledge Repository: chunk -> embed -> FAISS + BM25 (Hybrid RAG).

Reads clean docs, splits into overlapping chunks, builds:
  * FAISS cosine index  (dense semantic search)
  * BM25 index          (sparse keyword search)
Both are saved to disk and used by search.py for hybrid retrieval.

Run:  python build_index.py
"""

import os
import pickle
import sqlite3

import numpy as np
import faiss
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

import config

# --------------------------------------------------------------------------- #
def chunk_text(text, size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
    text = text.strip()
    if len(text) <= size:
        return [text] if text else []
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            dot = text.rfind(". ", start, end)
            brk = dot if dot > start + size // 2 else text.rfind(" ", start, end)
            if brk > start:
                end = brk + 1
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks

def _tokenize_for_bm25(text):
    """Simple whitespace + lowercase tokenizer for BM25."""
    return text.lower().split()

# --------------------------------------------------------------------------- #
def build():
    db = sqlite3.connect(config.CLEAN_DB)
    docs = db.execute("""SELECT id, source, source_type, doc_id, title, url,
                                published_at, content FROM documents_clean
                         WHERE source_type != 'market'""").fetchall()

    # 1) chunk every document
    chunks = []
    for (did, source, stype, _doc_id, title, url, pub, content) in docs:
        for i, ch in enumerate(chunk_text(content)):
            chunks.append((did, source, stype, title, url, pub, i, ch))
    if not chunks:
        print("No chunks produced — run process.py first."); return
    texts = [c[7] for c in chunks]
    print(f"{len(docs)} docs -> {len(chunks)} chunks.")

    # 2) dense embeddings -> FAISS
    print(f"Encoding with {config.EMBED_MODEL} ...")
    model = SentenceTransformer(config.EMBED_MODEL)
    emb = model.encode(texts, batch_size=64, show_progress_bar=True,
                       normalize_embeddings=True)
    emb = np.asarray(emb, dtype="float32")

    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(emb)
    os.makedirs("data", exist_ok=True)
    faiss.write_index(index, config.FAISS_INDEX)

    # 3) BM25 sparse index
    print("Building BM25 index ...")
    tokenized = [_tokenize_for_bm25(t) for t in texts]
    bm25 = BM25Okapi(tokenized)
    with open(config.BM25_INDEX, "wb") as f:
        pickle.dump(bm25, f)

    # 4) persist chunk metadata, row-aligned to FAISS/BM25 ids
    db.execute("DROP TABLE IF EXISTS chunks")
    db.execute("""CREATE TABLE chunks (
        faiss_id INTEGER PRIMARY KEY, doc_id INTEGER, source TEXT, source_type TEXT,
        title TEXT, url TEXT, published_at TEXT, chunk_index INTEGER, text TEXT)""")
    db.executemany("INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?,?)",
                   [(fid, *c) for fid, c in enumerate(chunks)])
    db.commit(); db.close()
    print(f"Built FAISS ({len(chunks)} vectors, dim={emb.shape[1]}) + BM25 index.")

if __name__ == "__main__":
    build()
