# BreatheWise AI — Backend

Python 3.12 + FastAPI + SQLAlchemy 2.0 (async) + Alembic + Celery

## Stack
- **Framework:** FastAPI (async)
- **ORM:** SQLAlchemy 2.0 async + asyncpg
- **Migrations:** Alembic
- **Task Queue:** Celery + Redis
- **Database:** PostgreSQL 16 + pgvector + PostGIS (Supabase)
- **Auth:** JWT RS256 + Argon2id

## Setup (local development)

```bash
# 1. Create virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy environment file
cp ../.env.example ../.env
# Fill in your values in .env

# 4. Start local services (requires Docker)
docker compose up db redis -d

# 5. Run database migrations
alembic upgrade head

# 6. Seed initial data
python -m app.db.seed

# 7. Start the backend
uvicorn app.main:app --reload --port 8000
```

## Running with Supabase

When using Supabase:
1. Enable pgvector extension in Supabase SQL Editor: `CREATE EXTENSION IF NOT EXISTS vector;`
2. Enable PostGIS: `CREATE EXTENSION IF NOT EXISTS postgis;`  
3. Use the **Session pooling** connection string for `DATABASE_URL_SYNC` (Alembic)
4. Use the **Transaction pooling** connection string for `DATABASE_URL` (async app)
5. Run: `alembic upgrade head`

## Project Structure

```
backend/
├── app/
│   ├── main.py                    # FastAPI application entry point
│   ├── config/settings.py         # Pydantic BaseSettings
│   ├── db/
│   │   ├── base.py                # Async engine + session factory
│   │   └── seed.py                # Initial data seeding
│   ├── api/v1/                    # Route handlers
│   ├── models/                    # SQLAlchemy ORM models
│   ├── schemas/                   # Pydantic request/response schemas
│   ├── repositories/              # Database query layer
│   ├── services/                  # Business logic
│   ├── impact_engine/             # Deterministic Impact Engine
│   ├── data_ingestion/            # Live data connectors + workers
│   ├── guidance_knowledge/        # RAG ingestion pipeline
│   ├── ai/                        # LLM provider interface + prompts
│   └── security/                  # Auth + JWT + rate limiting
├── workers/                       # Celery app + Beat schedule
├── migrations/                    # Alembic revisions
└── tests/                         # pytest test suite
```

