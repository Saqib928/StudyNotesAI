# StudyNote AI — Adaptive Study Studio

An AI-powered exam preparation platform turning YouTube lectures, PDFs, and transcripts into human-style handwritten study notes, strictly grounded Q&A with timestamp/page citations, and SM-2 spaced-repetition flashcards—protected by Redis atomic daily quotas and multi-layer caching.

## Architecture Overview

```text
React + TypeScript (Vite / Tailwind / Zustand / TanStack Query)
        │  X-User-Key + Cookie + Bearer JWT
        ▼
FastAPI (/api/v1) ──▶ Services (Auth, Quota, Ingest, Notes, RAG, Flashcards, Backup)
        │                      │
        │                      ├──▶ CrewAI 2-Agent YouTube Crew + Gemini SDK (JSON repair + retry)
        │                      ├──▶ ChromaDB (Scoped Vector Retrieval)
        ▼                      └──▶ SQLAlchemy 2.0 (SQLite Dev / Postgres Prod)
Redis (Atomic 40/day UTC Quota + RPM Burst Guard + User Cache + Response Cache + Locks)
```

## Key Engineering Highlights
- **Atomic Redis Quota & Real-Time Progress Bar:** Enforces 40 AI requests/day UTC (`INCR` + rollback `DECR` + `EXPIREAT 00:00 UTC`), per-minute RPM burst protection, anti-reset IP guard for guests, and live `meta.quota` synchronization across browser tabs.
- **Zero-Quota Cache Hits & SHA-256 Deduplication:** Normalized content hashing avoids redundant Gemini embeddings, notes generation, and repeat doubt-solver calls.
- **Frictionless Guest Persistence:** Auto-generated `guest_id` persists via `localStorage` + `HttpOnly` 30-day cookie + Redis user cache; optional username/password upgrade (`bcrypt` + JWT) seamlessly preserves study sources and daily quota.
- **CrewAI YouTube Pipeline + Fallback:** 2-agent sequential crew (`TranscriptRetrieverAgent` + `TranscriptStructurerAgent`) with deterministic fallback and `422` 1-click transcript paste UI when captions are blocked.
- **Grounded RAG Guardrail:** Filters ChromaDB strictly by `source_id`, enforces cosine relevance thresholds, cites `[MM:SS]` / `[Page N]`, and blocks hallucinations with `"This isn't covered in your uploaded lecture/notes."`
- **Deterministic SM-2 & Portable Backups:** Pure Python SM-2 scheduling plus 1-click JSON workspace export/import to protect data on ephemeral free-tier hosts.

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

## Running Tests & Quality Checks
```powershell
# Backend
cd backend
pytest -v
ruff check .

# Frontend
cd frontend
npm run lint
npm test
npm run build
```
