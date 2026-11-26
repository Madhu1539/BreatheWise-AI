-- Run on database initialization (before Alembic migrations)
-- This file is auto-executed by Docker entrypoint

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

