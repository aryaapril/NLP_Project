# Tesla — AI Strategic Intelligence Agent

An AI-powered "CEO advisor" for Tesla. Automatically collects live public information from 9 sources, indexes it with semantic embeddings for hybrid RAG retrieval, and uses a local open-source LLM (Qwen3-8B) to produce evidence-backed strategic recommendations — all displayed in an interactive Streamlit dashboard.

---

## System Architecture

```mermaid
graph LR
    SRC["9 Data Sources"] --> COL["collect.py"]
    COL --> RAW[(tesla_intel.db)]
    RAW --> PROC["process.py"]
    PROC --> CLEAN[(tesla_clean.db)]
    CLEAN --> IDX["build_index.py"]
    CLEAN --> SENT["sentiment.py"]
    IDX --> FAISS[(faiss.index)]
    IDX --> BM25[(bm25.pkl)]
    SENT --> SJ[(sentiment.json)]
    BGE["bge-small"] -.-> IDX
    FB["FinBERT"] -.-> SENT
    FAISS --> SEARCH["search.py\nHybrid RAG"]
    BM25 --> SEARCH
    SEARCH --> ENG["engine.py"]
    QWEN["Qwen3-8B"] -.-> ENG
    QWEN -.-> ADV["advisor.py"]
    ENG --> IJ[(intelligence.json)]
    IJ --> ADV
    ADV --> OJ[(recommendations.json\nbriefing.json)]
    IJ --> DASH["app.py\nDashboard"]
    OJ --> DASH
    SJ --> DASH
    CLEAN --> DASH
```

---

## Data Flow

```mermaid
flowchart TD
    A["COLLECT\n9 public APIs\ncollect.py"] --> B
    B[(tesla_intel.db)] --> C
    C["CLEAN\nNormalize · SHA1 dedup\nNear-dedup news · Rebalance NHTSA\nprocess.py"] --> D
    D[(tesla_clean.db)] --> E
    D --> G
    E["INDEX\nChunk 900c / 150 overlap\nbge-small embed → FAISS\nBM25 keyword\nbuild_index.py"] --> F
    F[(faiss.index\nbm25.pkl)] --> I
    G["SENTIMENT\nFinBERT on headlines\nStockTwits labels\nsentiment.py"] --> H
    H[(sentiment.json)] --> M
    I["INTELLIGENCE\nHybrid RAG — RRF fusion\nQwen3-8B extraction\nengine.py"] --> J
    J[(intelligence.json)] --> K
    J --> M
    K["RECOMMEND\nQwen3-8B synthesis\nRecommendations + CEO Briefing\nadvisor.py"] --> L
    L[(recommendations.json\nbriefing.json)] --> M
    D --> M
    M["DASHBOARD\nStreamlit · 8 sections\napp.py"]
```

---

## Quick Start

```bash
pip install -r requirements.txt

# Full pipeline (collect + analyze):
python run_pipeline.py

# Skip collection (data already present):
python run_pipeline.py --skip-collect

# Launch dashboard:
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

---

## Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Language | Python 3.12 | Entire pipeline |
| Data storage | SQLite | Raw corpus, clean corpus, chunk metadata |
| Dense vector index | FAISS `IndexFlatIP` | Exact cosine similarity search |
| Sparse keyword index | BM25 (`rank_bm25`) | Keyword matching for exact terms |
| Retrieval | Hybrid RAG with RRF fusion | Combines dense + sparse retrieval |
| Embedding model | `BAAI/bge-small-en-v1.5` (encoder-only, 384-dim) | Semantic chunk embeddings |
| Reasoning LLM | `Qwen/Qwen3-8B` (decoder-only, 8B params) | Analysis, recommendations, briefing |
| Sentiment model | `ProsusAI/finbert` (encoder-only, fine-tuned BERT) | Finance-tuned news sentiment |
| LLM inference | HuggingFace `transformers` + PyTorch SDPA | Local GPU |
| Dashboard | Streamlit | 8-section executive UI |
| Data collection | `requests`, `feedparser`, `trafilatura`, `pdfplumber` | Multi-source scraping + PDF extraction |

---

## Design Decisions

**SQLite over ChromaDB/PostgreSQL** — No server, no config, built into Python. At ~5,000 chunks the performance difference is negligible. FAISS stores vectors, SQLite stores chunk text, linked by row ID — explicit and transparent.

**bge-small-en-v1.5** — Brief-recommended, 384-dim, 33M params, fast on GPU. Asymmetric query prefix applied at retrieval time in search.py. L2-normalized vectors so inner product = cosine similarity.

**Hybrid RAG (FAISS + BM25)** — Dense embeddings handle synonyms ("regulatory risk" finds "compliance exposure"). BM25 handles exact terms ("recall 25V123", "$TSLA"). Reciprocal Rank Fusion combines both without score normalization.

**IndexFlatIP over HNSW** — Exact exhaustive search. At 5,025 vectors this is instant. Approximate indexes only needed at 100K+ vectors.

**Qwen3-8B via transformers + SDPA** — An advanced decoder-only transformer. Loading the model via the transformers library, ensures seamless native Python integration within the RAG pipeline. Additionally enforcing PyTorch’s SDPA accelerates the attention mechanism and optimizes VRAM utilization, enabling highly efficient, production-ready inference..

**temperature=0.2** — Low temperature = grounded, deterministic outputs. Critical for evidence-based reasoning.

**900-char chunks, 150 overlap** — ~200 tokens per chunk. Large enough for one idea, small enough for precise retrieval. Overlap prevents boundary-split ideas from being lost.

**FinBERT over generic sentiment** — Financial language is specialized. "Missed on deliveries" is negative in finance, neutral in plain English.

**Precomputed intelligence** — Pipeline generates JSON once; dashboard reads instantly. Separates compute from display.

---

## AI Pipeline

```mermaid
flowchart LR
    Q[Query / Theme] -->|embed with bge| QV[Query Vector]
    QV --> FAISS[FAISS top-K]
    Q -->|tokenize| BM[BM25 scores]
    FAISS --> RRF[Reciprocal Rank Fusion]
    BM --> RRF
    RRF -->|top-14 chunks| EV["Numbered Evidence<br/>[1]...[14]"]
    EV --> LLM["Qwen3-8B<br/>system: use ONLY evidence<br/>user: evidence + JSON schema"]
    LLM --> JSON["Structured JSON<br/>with evidence_ids"]
    JSON -->|resolve ids| OUT["Final output<br/>with source provenance"]

    style Q fill:#1f6feb,color:#fff
    style LLM fill:#E82127,color:#fff
    style OUT fill:#3fb950,color:#000
```

**Evidence chain:** recommendation → finding IDs → evidence passage IDs → original document (source, URL, date). Fully auditable.

---

## Project Structure

```
NLP_Project/
├── .streamlit/config.toml       # Tesla theme
├── collectors/
│   └── collect.py               # Task 1: unified 9-source collector
├── data/
│   ├── tesla_intel.db           # Raw documents (700+)
│   ├── tesla_clean.db           # Clean docs (500+) + chunks (5000+)
│   ├── faiss.index              # FAISS dense vector index
│   ├── bm25.pkl                 # BM25 sparse keyword index
│   ├── intelligence.json        # 5 opportunities + 5 risks + 5 trends
│   ├── recommendations.json     # 5 prioritized strategic recommendations
│   ├── briefing.json            # CEO briefing paragraphs
│   └── sentiment.json           # Public + news sentiment + trend
├── config.py                    # Paths, model names, hyperparameters
├── process.py                   # Task 3: clean, dedup, rebalance
├── build_index.py               # Task 2: chunk → embed → FAISS + BM25
├── search.py                    # Hybrid retrieval (RRF fusion)
├── llm.py                       # Local Qwen3-8B client
├── engine.py                    # Task 4: RAG intelligence extraction
├── advisor.py                   # Tasks 5-6: recommendations + briefing
├── sentiment.py                 # FinBERT + StockTwits precompute
├── run_pipeline.py              # Pipeline orchestrator
├── app.py                       # Streamlit dashboard (8 sections)
└── requirements.txt
```
