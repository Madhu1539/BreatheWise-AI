# BreatheWise AI

Grounded Urban Air Quality & Low-Exposure Living Assistant.

BreatheWise AI combines live Indian National Air Quality Index (NAQI) telemetry, hyperlocal weather, deterministic exposure physics, and citation-grounded RAG guidance to help households understand local air pollution and take practical low-exposure actions.

---

## Key Features

- **Live Air Quality & Forecasting (`/dashboard`)**: Real-time station readings, Indian NAQI category breakdown, pollutant metrics, and local weather insights.
- **Grounded AI Assistant (`/ask`)**: Hybrid semantic + full-text RAG pipeline backed by `pgvector` and clinical/environmental safety guardrails (`NORMAL`, `CAUTION`, `EMERGENCY`, `BLOCKED`) with structured citations.
- **Household Onboarding & Risk Profiling (`/onboarding`)**: Personalized vulnerability profiles (children, elderly, respiratory/cardiac sensitivity) and saved locations.
- **Daily Low-Exposure Planner (`/plan`)**: Personalized outdoor timing windows, mask recommendations, and daily protective guidance.
- **Indoor Air & Purifier Simulator (`/indoor`)**: Deterministic indoor PM2.5 infiltration model factoring ventilation, airtightness, and HEPA purification.
- **Impact Engine (`/impact`)**: Quantifies personal exposure reduction and emission savings across everyday clean-air actions.
- **Community Actions (`/community`)**: Track and participate in neighborhood clean-air initiatives.
- **Privacy & Account Controls (`/settings`, `/auth/login`, `/auth/register`)**: JWT authentication (`Argon2id` password hashing), alert preferences, and data privacy endpoints.

---

## Tech Stack

- **Frontend**: Next.js 16.4 (`App Router`), React 19, TypeScript 5, Tailwind CSS 4 (`@tailwindcss/postcss`), TanStack Query 5, Zustand 5, Recharts 3, `next-intl` 4, `lucide-react`, `pnpm`
- **Backend**: FastAPI (`0.115`), Python `3.12`, Pydantic v2 / `pydantic-settings`, SQLAlchemy `2.0` (async + `asyncpg`), Alembic, `slowapi`, `structlog`
- **Database**: PostgreSQL 16 + `pgvector` + `PostGIS` (Supabase compatible)
- **Cache & Background Jobs**: Redis (`redis[hiredis]`) with graceful in-memory fallback + Celery + Celery Beat
- **AI / RAG**: Google Gemini (`google-generativeai`), optional OpenAI / Anthropic adapters, hybrid `pgvector` + BM25 retrieval (optional local cross-encoder reranker in `backend/requirements-ml.txt`)

---

## Repository Structure

```text
breathewise-ai/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, security headers, /health
│   │   ├── config/settings.py      # Pydantic BaseSettings & production guards
│   │   ├── api/v1/                 # auth, air, household, places, plans, indoor, impact, questions, alerts, community, privacy
│   │   ├── ai/                     # LLM providers, prompts, response formatting
│   │   ├── guidance_knowledge/     # Chunking, embeddings, hybrid RAG retrieval
│   │   ├── impact_engine/          # Deterministic exposure & emission calculations
│   │   ├── data_ingestion/         # Air quality, weather, satellite connectors
│   │   ├── models/                 # SQLAlchemy ORM models
│   │   ├── schemas/                # Pydantic schemas
│   │   ├── repositories/           # Database access layer
│   │   ├── services/               # Domain & safety services
│   │   ├── security/               # JWT, Argon2id hashing, rate limiting
│   │   └── db/                     # Async engine, session factory, seeding
│   ├── migrations/                 # Alembic migrations & PostGIS/pgvector init SQL
│   ├── workers/                    # Celery app & scheduled tasks
│   ├── tests/                      # Unit, API, impact engine & RAG safety tests
│   ├── Dockerfile                  # Production container ($PORT aware)
│   ├── requirements.txt            # Core production dependencies
│   ├── requirements-ml.txt         # Optional torch / sentence-transformers reranker
│   ├── runtime.txt                 # Python 3.12.7 pin for Render
│   └── seed_all.py                 # Master seed script
├── frontend/
│   ├── src/app/                    # Next.js App Router pages
│   ├── src/components/             # UI components
│   ├── src/lib/                    # API client (NEXT_PUBLIC_API_URL normalization) & stores
│   ├── next.config.ts              # Next.js configuration
│   ├── postcss.config.mjs          # Tailwind CSS 4 PostCSS configuration
│   ├── pnpm-workspace.yaml         # Approved build dependencies for pnpm v12
│   ├── vercel.json                 # Vercel build & security headers configuration
│   └── .env.example                # Frontend environment variable template
├── .github/workflows/ci.yml        # Automated CI pipeline
├── docker-compose.yml              # Local Postgres/PostGIS, Redis, Backend, Worker, Beat, Frontend
├── render.yaml                     # Render Blueprint for backend web service
└── .env.example                    # Root environment variable template
```

---

## Quick Start (Local Development)

### Option A: Docker Compose (Full Stack)

```bash
cp .env.example .env
# Fill in your database credentials and API keys in .env
docker compose up --build
```

Services started:
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- API Health Check: `http://localhost:8000/health`
- Interactive Docs (non-production): `http://localhost:8000/docs`

### Option B: Manual Local Setup

#### 1. Start PostgreSQL (PostGIS + pgvector) & Redis

```bash
docker compose up db redis -d
```

#### 2. Backend Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Configure backend/.env (or root .env) from .env.example
alembic upgrade head
python -m app.db.seed            # Or run: python seed_all.py

uvicorn app.main:app --reload --port 8000
```

> **Note:** On Supabase, ensure both extensions are enabled before running migrations:
> ```sql
> CREATE EXTENSION IF NOT EXISTS vector;
> CREATE EXTENSION IF NOT EXISTS postgis;
> ```
> Use the **Transaction pooling** URI (`port 6543`) for `DATABASE_URL` and the **Session pooling** URI (`port 5432`) for `DATABASE_URL_SYNC`.

#### 3. Frontend Setup

```bash
cd frontend
cp .env.example .env.local       # Set NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
pnpm install --frozen-lockfile
pnpm dev
```

Open `http://localhost:3000` in your browser.

---

## Testing & Verification

### Backend

```bash
cd backend
python -m pytest -v
python tests/rag_eval/eval_runner.py
```

### Frontend

```bash
cd frontend
pnpm run lint
pnpm exec tsc --noEmit
pnpm run build
```

---

## Production Deployment

### 1. Deploy Backend on Render

This repository includes a Render Blueprint in [render.yaml](render.yaml) targeting `rootDir: backend`.

1. Create a new **Blueprint** or **Web Service** on [Render](https://render.com) connected to your GitHub repository.
2. Verify service settings:
   - **Root Directory**: `backend` *(or `breathewise-ai/backend` depending on repo root)*
   - **Runtime**: `Python` (`3.12.7` via `runtime.txt`)
   - **Build Command**: `pip install --upgrade pip && pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/health`
3. Configure Environment Variables in Render:
   - `ENVIRONMENT=production`
   - `DATABASE_URL` — PostgreSQL/Supabase connection string (`postgresql://...` is automatically normalized to `postgresql+asyncpg://...`)
   - `DATABASE_URL_SYNC` — PostgreSQL/Supabase sync connection string for Alembic
   - `GEMINI_API_KEY` — Google Gemini API key
   - `SECRET_KEY` & `JWT_SECRET_KEY` — auto-generated by `render.yaml` or custom strong secrets (production startup rejects default dev secrets)
   - `CORS_ORIGINS` — comma-separated allowed origins (e.g. `https://your-app.vercel.app`)
   - `CORS_ORIGIN_REGEX` — `https://.*\.vercel\.app`

### 2. Deploy Frontend on Vercel

This repository includes [frontend/vercel.json](frontend/vercel.json).

1. Import the repository in [Vercel](https://vercel.com) and set **Root Directory** to `frontend` *(or `breathewise-ai/frontend` depending on repo root)*.
2. Add the environment variable:
   - `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com/api/v1`
3. Deploy — Vercel uses `pnpm install --frozen-lockfile` and `pnpm build`.
4. Copy your assigned Vercel production URL (e.g. `https://your-app.vercel.app`) into `CORS_ORIGINS` on Render so authenticated API requests succeed.

---

## API Overview

- **System**: `GET /health`
- **v1 Endpoints (`/api/v1/...`)**:
  - `/auth` — Registration, login, token refresh, profile
  - `/air` — Live stations, nearby stations, NAQI data, forecasts
  - `/questions` — Grounded RAG Q&A assistant & citations
  - `/household` — Household health/sensitivity profile
  - `/places` — Saved locations & geocoding
  - `/plans` — Daily low-exposure action plans
  - `/indoor` — Indoor PM2.5 infiltration & purifier simulations
  - `/impact` — Exposure & emission savings analytics
  - `/alerts` — Pollution alert subscriptions & thresholds
  - `/community` — Clean-air community initiatives
  - `/privacy` — Data export & deletion controls
