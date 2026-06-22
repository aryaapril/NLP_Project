"""Central configuration for the Tesla Strategic Intelligence Agent."""

COMPANY     = "Tesla"
START_DATE  = "2025-01-01"
END_DATE    = "2026-06-22"

# --- data artifacts (all under data/) ---
RAW_DB      = "data/tesla_intel.db"     # Task 1 output (raw collected docs)
CLEAN_DB    = "data/tesla_clean.db"     # Task 3 output (clean docs) + Task 2 chunks
FAISS_INDEX = "data/faiss.index"        # Task 2 output (vector index)
BM25_INDEX  = "data/bm25.pkl"          # Task 2 output (keyword index)

# --- embedding / chunking (Task 2) ---
EMBED_MODEL   = "BAAI/bge-small-en-v1.5"   # from the brief; small + strong for retrieval
CHUNK_SIZE    = 900                        # characters per chunk
CHUNK_OVERLAP = 150                        # character overlap between chunks

# --- cleaning (Task 3) ---
MIN_CONTENT_CHARS = 40    # drop docs shorter than this (junk / empty)
NEWS_DUP_THRESHOLD = 0.90 # title-similarity above which two news items are "the same story"
MAX_COMPLAINTS = 30       # cap NHTSA complaints so they don't dominate the corpus

# --- local LLM (Tasks 5-7), loaded by llm.py via HuggingFace transformers ---
LLM_MODEL       = "Qwen/Qwen3-8B"   # open-source; runs locally on the GPU
LLM_MAX_TOKENS  = 1200
LLM_TEMPERATURE = 0.2               # low -> consistent, grounded reasoning
