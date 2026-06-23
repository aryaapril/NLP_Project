# Tesla — AI Strategic Intelligence Agent

An AI-powered "CEO advisor" for Tesla. Automatically collects live public information from 9 sources, indexes it with semantic embeddings for hybrid RAG retrieval, and uses a local open-source LLM (Qwen3-8B) to produce evidence-backed strategic recommendations — all displayed in an interactive Streamlit dashboard.

---

## System Architecture

```mermaid
graph TB
    subgraph Sources["DATA SOURCES"]
        SEC[SEC EDGAR<br/>10-K, 10-Q, 8-K]
        GDELT[GDELT News]
        GNEWS[Google News]
        ARXIV[arXiv Research]
        NHTSA[NHTSA Safety]
        ST[StockTwits]
        YF[Yahoo Finance]
        WIKI[Wikipedia]
        PDF[Tesla IR PDFs]
    end

    subgraph Collection["COLLECTION"]
        COL[collect.py<br/>Unified 9-source collector]
    end

    subgraph Storage["STORAGE"]
        RAW[(tesla_intel.db<br/>Raw documents)]
        CLEAN[(tesla_clean.db<br/>Clean docs + chunks)]
        FAISS[(faiss.index<br/>Dense vectors)]
        BM25[(bm25.pkl<br/>Sparse index)]
    end

    subgraph Processing["PROCESSING PIPELINE"]
        PROC[process.py<br/>Clean · Dedup · Rebalance]
        IDX[build_index.py<br/>Chunk · Embed · BM25]
        SENT[sentiment.py<br/>FinBERT + StockTwits]
    end

    subgraph Models["MODELS — Local, Open-Source"]
        BGE[bge-small-en-v1.5<br/>Encoder · 384-dim]
        QWEN[Qwen3-8B<br/>Decoder · 8B params]
        FB[FinBERT<br/>Sentiment classifier]
    end

    subgraph Intelligence["AI INTELLIGENCE ENGINE"]
        SEARCH[search.py<br/>Hybrid RAG — RRF]
        ENG[engine.py<br/>Opportunities · Risks · Trends]
        ADV[advisor.py<br/>Recommendations · Briefing]
    end

    subgraph Dashboard["STREAMLIT DASHBOARD — app.py"]
        D1[Company Overview]
        D2[Market Intelligence]
        D3[Opportunity Monitor]
        D4[Risk Monitor]
        D5[Trend Monitor]
        D6[Sentiment Analysis]
        D7[Recommendations]
        D8[CEO Briefing]
    end

    Sources --> COL
    COL --> RAW
    RAW --> PROC
    PROC --> CLEAN
    CLEAN --> IDX
    CLEAN --> SENT
    IDX --> FAISS
    IDX --> BM25
    BGE -.-> IDX
    FB -.-> SENT
    FAISS --> SEARCH
    BM25 --> SEARCH
    SEARCH --> ENG
    QWEN -.-> ENG
    QWEN -.-> ADV
    ENG --> ADV
    ENG --> Dashboard
    ADV --> Dashboard
    SENT --> Dashboard
    CLEAN --> Dashboard

    style Sources fill:#161b22,stroke:#1f6feb,color:#e6edf3
    style Collection fill:#161b22,stroke:#d29922,color:#e6edf3
    style Storage fill:#161b22,stroke:#3fb950,color:#e6edf3
    style Processing fill:#161b22,stroke:#d29922,color:#e6edf3
    style Models fill:#161b22,stroke:#6e40c9,color:#e6edf3
    style Intelligence fill:#161b22,stroke:#E82127,color:#e6edf3
    style Dashboard fill:#161b22,stroke:#E82127,color:#e6edf3
```

---

## Data Flow Diagram

```mermaid
flowchart TD
    A["① COLLECT<br/>9 public APIs"] -->|"434 raw docs"| B[(tesla_intel.db)]
    B -->|"read raw"| C["② CLEAN<br/>Normalize · SHA1 dedup · Near-dedup news<br/>Rebalance NHTSA · Normalize dates"]
    C -->|"419 clean docs"| D[(tesla_clean.db)]
    D -->|"read clean"| E["③ INDEX<br/>Chunk 900c/150 overlap → bge-small embed<br/>→ FAISS cosine + BM25 keyword"]
    E -->|"5,025 chunks"| F[(faiss.index + bm25.pkl)]
    D -->|"read headlines + content"| G["④ SENTIMENT<br/>FinBERT on news · StockTwits labels"]
    G --> H[(sentiment.json)]
    F -->|"hybrid retrieve"| I["⑤ INTELLIGENCE<br/>search.py RRF → evidence → Qwen3-8B<br/>→ structured opportunities, risks, trends"]
    I --> J[(intelligence.json)]
    J -->|"findings"| K["⑥ RECOMMEND<br/>Qwen3-8B → prioritized recommendations<br/>+ CEO briefing paragraphs"]
    K --> L[(recommendations.json<br/>briefing.json)]
    H --> M["⑦ DASHBOARD<br/>Streamlit · 8 sections"]
    J --> M
    L --> M
    D -->|"news, prices, wiki"| M

    style A fill:#1f6feb,stroke:#1f6feb,color:#fff
    style C fill:#d29922,stroke:#d29922,color:#fff
    style E fill:#d29922,stroke:#d29922,color:#fff
    style G fill:#6e40c9,stroke:#6e40c9,color:#fff
    style I fill:#E82127,stroke:#E82127,color:#fff
    style K fill:#E82127,stroke:#E82127,color:#fff
    style M fill:#E82127,stroke:#E82127,color:#fff
    style B fill:#3fb950,stroke:#3fb950,color:#000
    style D fill:#3fb950,stroke:#3fb950,color:#000
    style F fill:#3fb950,stroke:#3fb950,color:#000
    style H fill:#3fb950,stroke:#3fb950,color:#000
    style J fill:#3fb950,stroke:#3fb950,color:#000
    style L fill:#3fb950,stroke:#3fb950,color:#000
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
| LLM inference | HuggingFace `transformers` + PyTorch SDPA | Local GPU, no paid API |
| Dashboard | Streamlit | 8-section executive UI |
| Data collection | `requests`, `feedparser`, `trafilatura`, `pdfplumber` | Multi-source scraping + PDF extraction |

---

## Design Decisions

**SQLite over ChromaDB/PostgreSQL** — No server, no config, built into Python. At ~5,000 chunks the performance difference is negligible. FAISS stores vectors, SQLite stores chunk text, linked by row ID — explicit and transparent.

**bge-small-en-v1.5** — Brief-recommended, 384-dim, 33M params, fast on GPU. Asymmetric query prefix applied at retrieval time in search.py. L2-normalized vectors so inner product = cosine similarity.

**Hybrid RAG (FAISS + BM25)** — Dense embeddings handle synonyms ("regulatory risk" finds "compliance exposure"). BM25 handles exact terms ("recall 25V123", "$TSLA"). Reciprocal Rank Fusion combines both without score normalization.

**IndexFlatIP over HNSW** — Exact exhaustive search. At 5,025 vectors this is instant. Approximate indexes only needed at 100K+ vectors.

**Qwen3-8B via transformers + SDPA** — vLLM failed (flash-attn ABI mismatch). Transformers with PyTorch SDPA attention bypasses flash-attn, needs no server, produces identical output.

**temperature=0.2** — Low temperature = grounded, deterministic outputs. Critical for evidence-based reasoning.

**900-char chunks, 150 overlap** — ~200 tokens per chunk. Large enough for one idea, small enough for precise retrieval. Overlap prevents boundary-split ideas from being lost.

**FinBERT over generic sentiment** — Financial language is specialized. "Missed on deliveries" is negative in finance, neutral in plain English.

**NHTSA complaints capped at 30** — 164 raw complaints were 38% of corpus. Kept top 30 by severity (crashes, fires, deaths, FSD keywords) to prevent retrieval flooding.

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
