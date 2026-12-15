# StudyNote AI — Adaptive Study Studio

An AI-powered exam preparation platform turning YouTube lectures, PDFs, and transcripts into human-style handwritten study notes, hybrid-RAG grounded Q&A with timestamp/page citations, cross-lecture semantic search, and SM-2 spaced-repetition flashcards—protected by Redis atomic daily quotas and multi-layer caching.

## Architecture Overview

```text
React + TypeScript (Vite / Tailwind / Zustand / TanStack Query)
        │  X-User-Key + HttpOnly Cookie + Bearer JWT
        ▼
FastAPI (/api/v1) ──▶ Services (Auth, Quota, Ingest, Notes, Hybrid RAG, Flashcards, Backup)
        │                      │
        │                      ├──▶ StudyRepository / UserRepository / QuotaRepository
        │                      ├──▶ CrewAI 2-Agent YouTube Crew + Gemini SDK (system isolation + JSON repair)
        │                      ├──▶ ChromaVectorStore (Protocol Port, lifespan singleton, thread-offloaded)
        │                      └──▶ Hybrid Search (Dense Embeddings + Okapi BM25 + Reciprocal Rank Fusion)
        ▼
Redis (Atomic 40/day UTC Quota + RPM Guard + User Cache + Response Cache + Singleflight Locks)
```

## Key Engineering Highlights
- **Hybrid Semantic Search (Dense + BM25 + RRF):** Combines ChromaDB cosine vector search with pure-Python Okapi BM25 lexical scoring (stopword-filtered) via Reciprocal Rank Fusion (`RRF`), powering both Doubt Solver retrieval and cross-lecture Library search (`GET /api/v1/sources/search`).
- **Atomic Redis Quota & Automatic Refund:** Enforces 40 AI requests/day UTC (`INCR` + rollback `DECR` + `EXPIREAT 00:00 UTC`), RPM burst protection, anti-reset IP guard, automatic quota refunds on upstream `502`/`503` failures, and live cross-tab progress bar sync.
- **Security & Production Hardening:** Bounded streaming PDF uploads with `%PDF-` magic-byte verification, Gemini `system_instruction` + XML delimiter isolation against prompt injection, fail-fast production JWT secret checks, HTTP security headers (`nosniff`, `DENY`), and strictly typed JSON backup restore with automatic chunk reconstruction.
- **Zero-Quota Cache Hits & SHA-256 Deduplication:** Normalized content hashing avoids redundant Gemini embeddings, notes generation, and repeat doubt-solver calls.
- **Automated Quality & Evals:** GitHub Actions CI ([ci.yml](.github/workflows/ci.yml)) runs `ruff`, `mypy`, `pytest`, `evals.run_rag_eval`, `tsc --noEmit`, `vitest`, and `vite build`.

## Local Setup (Without Docker)

### 1. Backend (FastAPI)
```powershell
cd backend
cp .env.example .env   # Add your GEMINI_API_KEY
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)
```powershell
cd frontend
cp .env.example .env
npm install
npm run dev
```

### 3. Docker Compose (Includes Redis)
```powershell
cp .env.example .env
docker compose up --build
```

> **Free-Tier Hosting Note:** Ephemeral free containers reset local SQLite `.db` and ChromaDB folders on redeploy. Use **Export JSON Backup** in the Library view to save your lectures, notes, and SM-2 review progress, or set `DATABASE_URL` to a hosted Postgres instance.

## Running Tests, Evals & Quality Checks
```powershell
# Backend
cd backend
pytest -v
ruff check .
mypy app
python -m evals.run_rag_eval

# Frontend
cd frontend
npm run lint
npm test
npm run build
```
