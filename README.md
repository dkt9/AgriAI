# AgriAI — Grounded Agricultural Knowledge Assistant

<p align="center">
  <strong>Bilingual (Arabic RTL / English LTR) Agricultural RAG Assistant</strong><br />
  Grounded answers with verifiable source citations, OCR ingestion, hybrid search, and agricultural safety safeguards.
</p>

<p align="center">
  <img alt="Backend" src="https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.14-009688?style=flat-square" />
  <img alt="Frontend" src="https://img.shields.io/badge/Frontend-React%2019%20%7C%20Vite-61DAFB?style=flat-square" />
  <img alt="Databases" src="https://img.shields.io/badge/Data-PostgreSQL%2017%20%7C%20Qdrant-336791?style=flat-square" />
  <img alt="Languages" src="https://img.shields.io/badge/Languages-Arabic%20RTL%20%26%20English%20LTR-1E5638?style=flat-square" />
</p>

---

## Overview

**AgriAI** is a full-stack Retrieval-Augmented Generation (RAG) platform built for farmers, agricultural students, and researchers. Instead of answering like an unconstrained chatbot, AgriAI retrieves passages from a curated agricultural knowledge base, reranks candidates, validates citations, and clearly admits insufficient evidence rather than fabricating diagnoses or chemical instructions.

### Key Capabilities

- **Multi-Format Ingestion & Per-Page OCR (`up to 100 MB`)**
  - Supports `.pdf`, `.docx`, `.txt`, and `.md` with streaming size bounds, MIME/magic-byte verification, filename sanitization, and SHA-256 deduplication.
  - Per-page PDF extraction (`pypdf`) with automatic fallback to **Tesseract OCR (`ara+eng`)** for scanned or Arabic-encoded pages, preserving `ocr_used` provenance.
  - Preserves DOCX headings and tables, strips repeated multi-page headers/footers, and chunks along structural boundaries without merging unrelated crop/disease sections.
- **Hybrid Retrieval & Reranking**
  - Combines **Qdrant** semantic vector similarity with bilingual Arabic/English **BM25** lexical search (with diacritics stripping, Arabic character normalization, and stopword filtering) via **Reciprocal Rank Fusion (RRF)**.
  - Strictly filters results against active `indexed` documents in PostgreSQL and reorders candidates via configurable reranking (`lexical` or `fastembed` cross-encoder).
- **Grounded RAG & Agricultural Safety**
  - Verifies inline `[S1]`/`[S2]` citations strictly against retrieved chunks and drops any ungrounded references.
  - Detects insufficient evidence, asks practical clarifying questions (crop, growth stage, affected plant parts, soil/region), and attaches safety notices for plant diseases and chemical/fertilizer use.
- **Bilingual React Interface (`RTL` / `LTR`)**
  - Dedicated **Ask AgriAI** chat workspace with conversation history, crop/topic/language/verified-source filters, expandable source cards, and helpful/not-helpful feedback.
  - **Knowledge Base** screen with upload progress, quick parse preview, live background status polling, chunk viewer, re-indexing, deletion confirmation, and a **Hybrid Retrieval Inspector**.
  - **System & Settings** view with instant Arabic (`RTL`) / English (`LTR`) switching, session `X-Admin-Key` support, and live dependency readiness diagnostics.

---

## Architecture

```text
  React + Vite UI (localhost:5173)
         │
         │ HTTP / JSON (/api proxy)
         ▼
  FastAPI Backend (127.0.0.1:8000)
   ├── Document Pipeline: Security Check -> Parser / OCR -> Cleaner -> Chunker -> Embeddings
   ├── Retrieval Engine : Qdrant Semantic + Bilingual BM25 -> RRF Fusion -> Reranker
   └── RAG & Chat       : Evidence Check -> Grounded LLM / Extractive -> Citation Validator
         │
         ├──────────────────────────┬───────────────────────────┐
         ▼                          ▼                           ▼
  PostgreSQL 17 (:5433)      Qdrant (:6333)          Configurable AI Providers
  (Documents, Chunks,        (agriai_chunks          (Gemini / Ollama /
   Conversations, Feedback)   vectors & payloads)     OpenAI-compatible / FastEmbed)
```

---

## Project Structure

```text
AgriAI/
├── backend/
│   ├── app/
│   │   ├── api/                 # Legacy routes & /api modular routers
│   │   ├── core/                # Config, secret-redacting logging, security & upload checks
│   │   ├── db/                  # PostgreSQL session/engine & Qdrant client
│   │   ├── models/              # SQLAlchemy ORM models (documents, chunks, chat, feedback)
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   └── services/            # Parser, cleaner, chunker, embeddings, retrieval, reranker, RAG, eval
│   ├── eval/                    # Bilingual agricultural retrieval evaluation dataset
│   ├── migrations/              # Alembic database migrations
│   ├── tests/                   # Backend pytest suite
│   ├── .env.example             # Environment variable template (placeholders only)
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # Centralized HTTP & upload client layer
│   │   ├── components/          # Chat, Documents, Common (BdiText, Skeleton, Modal), Layout
│   │   ├── context/             # Language/RTL & live system readiness context
│   │   ├── pages/               # ChatPage, DocumentsPage, SettingsPage
│   │   ├── styles/              # Responsive RTL/LTR styles
│   │   ├── tests/               # Vitest + React Testing Library specs
│   │   └── utils/               # i18n dictionary & mixed-script formatters
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
├── docker-compose.yml           # Local PostgreSQL 17 & Qdrant services
├── start_dev.sh                 # Unified dev launcher (migrations + FastAPI + Vite)
├── AgriAI_Project_Blueprint.md  # Architectural blueprint & engineering specification
└── AgriAI_Project_Guide.pdf     # Arabic technical & operational guide (6 pages)
```

---

## Quick Start

### Prerequisites

- **Python** `3.14` (virtual environment in `backend/.venv`)
- **Node.js** & **npm**
- **Docker & Docker Compose** (for PostgreSQL 17 and Qdrant)
- **Tesseract OCR** (`ara` + `eng` language packs) and **Poppler** (`pdftoppm`) for scanned/Arabic PDFs

### 1. Start Databases

```bash
docker compose up -d
```

### 2. Configure Environment

Copy the example environment file and set your database URL and preferred model provider:

```bash
cp backend/.env.example backend/.env
```

Model providers are configurable in `backend/.env` without code changes:

| Setting | Supported Providers | Notes |
| --- | --- | --- |
| `EMBEDDING_PROVIDER` | `fastembed`, `ollama`, `openai_compatible`, `gemini` | `fastembed` runs locally via ONNX (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, 384-dim); `gemini` supports `gemini-embedding-001` (3072-dim). |
| `LLM_PROVIDER` | `extractive`, `ollama`, `openai_compatible`, `gemini` | `extractive` returns verified retrieved passages with zero external API cost; `gemini` includes automatic fallback across Flash Lite models on transient `503`/timeouts. |
| `RERANKER_PROVIDER` | `lexical`, `fastembed`, `none` | `lexical` performs zero-dependency bilingual phrase/heading reranking. |

> Never commit `backend/.env`, `frontend/.env`, or uploaded documents (`backend/data/`) to version control—all are excluded in `.gitignore`.

### 3. Run the Application

**Option A — Unified launcher:**

```bash
./start_dev.sh
```

**Option B — Run backend and frontend separately:**

```bash
# Terminal 1: Backend (applies missing Alembic migrations automatically on startup)
cd backend
.venv/bin/python -m alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2: Frontend
cd frontend
npm install
npm run dev
```

Once running:
- **Web App:** `http://127.0.0.1:5173`
- **API Docs (Swagger):** `http://127.0.0.1:8000/docs`
- **Readiness Check:** `http://127.0.0.1:8000/api/health/ready`

---

## API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Application liveness status |
| `GET` | `/api/health/ready` | Live PostgreSQL, Qdrant, embedding, and LLM readiness |
| `GET` | `/api/config/metadata` | Supported formats, `100 MB` upload cap, agricultural taxonomy, active providers |
| `POST` | `/api/documents` | Upload & asynchronously index document with agricultural metadata |
| `GET` | `/api/documents` | List & filter documents (`query`, `status`, `language`, `crop`, `topic`, `verified_only`) |
| `GET` | `/api/documents/{id}` | Inspect document metadata and processing status |
| `GET` | `/api/documents/{id}/chunks` | Inspect extracted chunks and provenance |
| `POST` | `/api/documents/{id}/reindex` | Re-clean, re-chunk, and replace vectors in Qdrant |
| `DELETE` | `/api/documents/{id}` | Delete document from PostgreSQL, Qdrant, and disk |
| `POST` | `/api/search` | Hybrid retrieval & reranking diagnostic inspector |
| `POST` | `/api/chat` | Ask a question and receive a citation-validated agricultural answer |
| `GET` / `DELETE` | `/api/conversations` | List, open, and delete saved conversations |
| `POST` | `/api/feedback` | Submit helpful / not-helpful feedback on assistant answers |
| `GET` / `POST` | `/health`, `/health/databases`, `/documents/parse` | Preserved legacy health and quick-parse preview endpoints |

---

## Testing & Verification

```bash
# Backend unit, API, security, and bilingual retrieval evaluation tests
cd backend && .venv/bin/pytest -v

# Frontend unit tests and production bundle build
cd frontend && npm test && npm run build
```

---

## Additional Documentation

- [AgriAI_Project_Guide.pdf](AgriAI_Project_Guide.pdf) — Full Arabic guide covering architecture, setup, and internal workflows.
- [AgriAI_Project_Blueprint.md](AgriAI_Project_Blueprint.md) — Project blueprint, safety guidelines, and implementation principles.
