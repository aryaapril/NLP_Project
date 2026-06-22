# Tesla — AI Strategic Intelligence Agent

An AI-powered "CEO advisor" for Tesla. It automatically collects live public
information from 9 sources, indexes it with semantic embeddings for RAG-based
retrieval, and uses a local open-source LLM (Qwen3-8B) to produce
evidence-backed opportunities, risks, trends, strategic recommendations and
an executive CEO briefing — all presented in an interactive Streamlit dashboard.

> **No paid APIs.** The entire pipeline runs locally on open-source models.

---

## Quick start

```bash
pip install -r requirements.txt

# Full pipeline: collect data from 9 sources, then clean + index + analyze
python run_pipeline.py

# Or skip collection if data already exists:
python run_pipeline.py --skip-collect

# Launch the dashboard
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      DATA COLLECTION                        │
│  collectors/collect.py   (9 independent sources)            │
│                                                             │
│  SEC EDGAR ─┐                                               │
│  GDELT news ─┤                                              │
│  Google News─┤  save_doc()                                  │
│  arXiv ──────┼──────────────► data/tesla_intel.db           │
│  IR PDFs ────┤  (raw, full,   (SQLite, ~434 docs)           │
│  Yahoo Fin. ─┤   unchunked)                                 │
│  NHTSA ──────┤                                              │
│  StockTwits ─┤                                              │
│  Wikipedia ──┘                                              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   INFORMATION PROCESSING                    │
│  process.py                                                 │
│                                                             │
│  • Normalize whitespace                                     │
│  • Drop near-empty docs (< 40 chars)                        │
│  • SHA1 exact dedup                                         │
│  • Title-similarity near-dup dedup for news                 │
│  • Rebalance NHTSA complaints (cap at 30)                   │
│  • Normalize dates to ISO yyyy-mm-dd                        │
│                                                             │
│                      ► data/tesla_clean.db  (268 docs)      │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│               KNOWLEDGE REPOSITORY  (Task 2)                │
│  build_index.py                                             │
│                                                             │
│  documents_clean                                            │
│      │                                                      │
│      │  chunk_text()  900 char / 150 overlap                │
│      ▼                                                      │
│  4,199 chunks                                               │
│      │                                                      │
│      │  BAAI/bge-small-en-v1.5  (384-dim encoder)           │
│      ▼                                                      │
│  L2-normalized embeddings                                   │
│      │                                                      │
│      ├──► data/faiss.index   (IndexFlatIP, exact cosine)    │
│      └──► chunks table       (text + metadata, row-aligned) │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│             STRATEGIC INTELLIGENCE ENGINE  (Task 4)         │
│  engine.py                                                  │
│                                                             │
│  For each theme (opportunities / risks / trends):           │
│                                                             │
│    query ──► search.py ──► FAISS top-K ──► chunks           │
│                                │                            │
│                    numbered evidence block                  │
│                                │                            │
│                    Qwen3-8B (chat_json)                     │
│                                │                            │
│                    structured items + evidence_ids          │
│                                │                            │
│                    resolve ids → real sources               │
│                                │                            │
│                         ► data/intelligence.json            │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│               AI CEO AGENT  (Tasks 5 & 6)                   │
│  advisor.py                                                 │
│                                                             │
│  intelligence.json (O1..O5, R1..R5, T1..T5)                 │
│      │                                                      │
│      │  Qwen3-8B  → prioritized recommendations             │
│      │              each citing finding IDs                 │
│      │              evidence chain pulled through           │
│      ▼                                                      │
│  data/recommendations.json                                  │
│      │                                                      │
│      │  Qwen3-8B  → CEO briefing (what/why/next)            │
│      ▼                                                      │
│  data/briefing.json                                         │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│          SENTIMENT ANALYSIS  (Section 5 pre-compute)        │
│  sentiment.py                                               │
│                                                             │
│  StockTwits metadata → public sentiment counts              │
│  News headlines → ProsusAI/FinBERT → label + daily trend    │
│                         ► data/sentiment.json               │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│          EXECUTIVE INTELLIGENCE DASHBOARD  (Deliverable 2)  │
│  app.py  (Streamlit, pure display — reads JSON only)        │
│                                                             │
│  Section 1 · Company Overview     (metrics + Wiki blurb)    │
│  Section 2 · Market Intelligence  (news + competitors +     │
│                                    trend cards)             │
│  Section 3 · Opportunity Monitor  (cards + evidence)        │
│  Section 4 · Risk Monitor         (cards + evidence)        │
│  Section 5 · Sentiment Analysis   (charts + price)          │
│  Section 6 · Strategic Recs       (cards + evidence chain)  │
│  Section 7 · CEO Briefing         (what/why/next)           │
└─────────────────────────────────────────────────────────────┘
```

---

## Data Flow Diagram

```
Public internet
      │
      ├── SEC EDGAR API ──────────────────────────────────────────┐
      ├── GDELT DOC 2.0 API ─────────────────────────────────────┤
      ├── Google News RSS ──────────────────────────────────────── ▼
      ├── arXiv API ─────────────────────────────────── collect.py ──► tesla_intel.db
      ├── Tesla IR PDFs ──────────────────────────────────────────┤
      ├── Yahoo Finance API ────────────────────────────────────── │
      ├── NHTSA Safety API ─────────────────────────────────────── │
      ├── StockTwits API ───────────────────────────────────────── │
      └── Wikipedia API ───────────────────────────────────────────┘
                                         │
                              process.py │ clean / dedup / rebalance
                                         ▼
                                  tesla_clean.db  ─────────────────────┐
                                         │                             │
                              build_index.py                           │  direct SQL queries
                              chunk + bge embed                        │  (news, prices, wiki)
                                         │                             │
                                  faiss.index                          │
                                  chunks table                         │
                                         │                             │
                      search.py ◄────────┘                             │
                    (semantic retrieval)                               │
                           │                                           │
                      engine.py ──► Qwen3-8B ──► intelligence.json     │
                           │                                           │
                     advisor.py ──► Qwen3-8B ──► recommendations.json  │
                                            └──► briefing.json         │
                                                                       │
                    sentiment.py ──► FinBERT ──► sentiment.json        │
                                                                       │
                    app.py ◄──── all JSON files ◄────────────────────┘
                (Streamlit dashboard)
```

---

## Technology Stack

| Layer | Technology | Role |
|---|---|---|
| **Language** | Python 3.12 | entire pipeline |
| **Data storage** | SQLite (via stdlib) | raw + clean corpus + chunks |
| **Vector index** | FAISS `IndexFlatIP` | exact cosine-similarity (dense) |
| **Keyword index** | BM25 (rank_bm25) | sparse keyword search |
| **Embedding model** | `BAAI/bge-small-en-v1.5` (384-dim) | semantic chunk embeddings |
| **Retrieval** | Hybrid RAG (RRF fusion) | dense + sparse combined |
| **Reasoning LLM** | `Qwen/Qwen3-8B` (decoder-only) | analysis, recommendations, briefing |
| **LLM inference** | HuggingFace `transformers` + SDPA | local GPU, no paid API |
| **Sentiment** | `ProsusAI/finbert` (encoder-only) | finance-tuned news classification |
| **Dashboard** | Streamlit | 7-section executive UI |
| **Collection** | requests, feedparser, trafilatura, pdfplumber | multi-source scraping |

---

## AI Pipeline

```
Question / theme
      │
      │  embed with bge-small (+ query instruction prefix)
      ▼
query vector  ──► FAISS.search(top-K)
                        │
                  chunk ids ──► SQLite lookup ──► text + metadata
                                                        │
                  numbered evidence block [1]...[14]    │
                                                        ▼
                        Qwen3-8B (local, bfloat16, SDPA)
                        system: "use ONLY the evidence provided"
                        user:   evidence block + schema
                                        │
                                  JSON output
                                        │
                              resolve evidence_ids → sources
                                        │
                              intelligence.json
```

**RAG variant used:** Hybrid RAG (dense embeddings + BM25 keyword search,
combined via Reciprocal Rank Fusion). Dense search handles synonyms and
paraphrasing; BM25 handles exact terms (recall numbers, ticker symbols,
model names) that embeddings handle poorly.

---

## Design Decisions

**SQLite over ChromaDB / PostgreSQL**
SQLite requires no server, no configuration, and is built into Python. At ~4,200
chunks the performance difference is negligible. The index and chunk text are kept
in the same database file, aligned by `faiss_id` row number.

**`bge-small` over `bge-base` / `all-MiniLM`**
`bge-small` (384-dim, 33M params) matches the brief's recommendation, is fast
enough to embed 4,200 chunks in ~90 seconds on CPU, and scores well on MTEB
retrieval benchmarks. The asymmetric query prefix ("Represent this sentence for
searching relevant passages:") is applied at retrieval time in `search.py`;
passages are embedded without it at index time, as the model requires.

**`IndexFlatIP` over IVF / HNSW**
Flat = exact, exhaustive search. At 4,200 vectors this is effectively instant.
Approximate indexes (HNSW, IVF) trade accuracy for speed and are only worth the
complexity above ~100k vectors.

**Qwen3-8B via HuggingFace `transformers` + SDPA**
vLLM was attempted but failed due to a flash-attn ABI mismatch in the cloud
image. `transformers` with PyTorch's native SDPA attention bypasses flash-attn
entirely, is already installed in the image, and produces identical outputs.
`enable_thinking=False` disables Qwen3's reasoning scratchpad for direct,
clean JSON responses.

**`temperature=0.2`**
Low temperature keeps the LLM's outputs grounded and consistent — critical for
evidence-based reasoning where creative variation is a bug, not a feature.

**Chunking: 900 chars / 150 overlap**
~200 tokens per chunk: large enough to hold one coherent idea, small enough for
precise retrieval. The 150-char overlap prevents ideas from being split across
chunk boundaries and lost.

**Sentiment: precomputed, not inline**
FinBERT runs in `sentiment.py` as part of the pipeline and writes
`data/sentiment.json`. The dashboard reads this file; no heavy model is loaded
at display time. This keeps the dashboard snappy and the pipeline stages clean.

**NHTSA complaints capped at 30**
Raw collection produced 164 complaints — 38% of the corpus. Individual complaints
are short, repetitive, and low information-density. The 30 most safety-relevant
(scored by crashes, fires, injuries, deaths, and keyword proximity to FSD/Autopilot)
are kept. The dashboard can cite them as hard regulatory evidence while the LLM is
not overwhelmed by near-identical text.

---

## Project Structure

```
NLP_Project/
├── collectors/
│   └── collect.py          # Task 1: unified 9-source collector
├── data/
│   ├── tesla_intel.db      # raw documents (434 docs)
│   ├── tesla_clean.db      # clean docs + chunks table
│   ├── faiss.index         # FAISS vector index (4,199 vectors)
│   └── bm25.pkl            # BM25 keyword index
├── config.py               # all paths, model names, hyperparameters
├── process.py              # Task 3: clean / dedup / rebalance
├── build_index.py          # Task 2: chunk → embed → FAISS
├── search.py               # semantic retrieval API
├── llm.py                  # local Qwen3-8B client
├── engine.py               # Task 4: intelligence extraction (RAG + LLM)
├── advisor.py              # Tasks 5-6: recommendations + CEO briefing
├── sentiment.py            # Section 5: FinBERT sentiment pre-compute
├── run_pipeline.py         # one-command orchestrator (steps 2-6)
├── app.py                  # Deliverable 2: Streamlit dashboard
└── requirements.txt
```
