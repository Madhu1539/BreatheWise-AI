# BreatheWise AI — Production Readiness Improvement Report

**Date:** 2026-11-28  
**Scope:** End-to-end production readiness hardening across Security, Test Coverage, Frontend Architecture, Accessibility (WCAG 2.2 AA), Performance, and Monitoring/Reliability without altering UI design, API contracts, database schema, or Gemini/RAG behavior.  
**Git / Deployment Policy:** Local changes verified only; no commits, pushes, or production deployments performed.

---

## 1. Executive Summary

BreatheWise AI passed all automated regression tests (`66/66` pytest cases), AI safety evaluations (`8/8`), frontend linting/typechecking (`eslint` and `tsc --noEmit` with `0` errors), frontend production dependency audit (`pnpm audit --prod` with `0` vulnerabilities), and Next.js production build (`14/14` static pages compiled). Key security, reliability, accessibility, performance, and test-coverage gaps were identified and resolved, while a small set of infrastructure/tooling items are documented under Remaining Blockers & Recommendations.

---

## 2. Security Audit & Fixes

### Tooling Coverage
- **`pnpm audit --prod`**: **`0` known vulnerabilities** (`PNPM_AUDIT_EXIT=0`).
- **Backend Ruff targeted security/hygiene scan**: **`0` errors** (`CRITICAL_RUFF_EXIT=0`, `All checks passed!` on `F821,F401,F841,E722,S110,LOG014,RUF012,RUF013,RUF059,C414,PIE790,FURB162,SIM102,I001,RUF100`).
- **Static Security Grep (`audit_baseline.py`)**:
  - `0` hardcoded API keys (`AIza...`, `sk-...`, `ghp_...`) in `backend/app/` or `frontend/src/`.
  - `0` DOM XSS sinks (`dangerouslySetInnerHTML`, `.innerHTML`, `eval()`) in `frontend/src/`.
  - `0` unsafe Python execution/SSL flags (`eval`, `exec`, `pickle.loads`, `yaml.load`, `shell=True`, `verify=False`) in `backend/app/`.
  - Parameterized SQL verification: dynamic column/table `text(f"...")` strings exist only in `backend/app/api/v1/privacy.py` (fixed list of tables, `:uid` bound) and `backend/app/repositories/household_repository.py` (guarded against strict `allowed = {...}` column allowlists with `:id`/bound parameters).
- **`bandit` / `pip-audit`**: Not installed in the local Python 3.14 environment (`{'bandit': False, 'pip_audit': False, 'pytest_cov': False, 'mypy': False}`); noted in Remaining Blockers for CI.

### Auth, AuthZ, JWT, CORS & Supabase RLS Review
- **JWT & Password Hashing (`backend/app/security/auth.py`, `app/config/settings.py`)**: Argon2id hashing (`time_cost=2`, `memory_cost=65536`), production guard (`validate_production_secrets`) rejecting default dev keys when `ENVIRONMENT=production`, and JTI access-token revocation verified via `/auth/logout` -> `/auth/me` (`401`).
- **CORS (`backend/app/main.py`)**: Strict allowlist + `CORS_ORIGIN_REGEX` matching, explicit allowed methods/headers, and `_cors_headers_for_request` attached on unhandled `500` responses so browser error states are never masked as CORS failures.
- **Supabase RLS**: Verified `frontend/src/` never connects to Supabase directly (zero Supabase SDK or `anon` key usage — all database reads/writes flow exclusively through JWT-authenticated FastAPI endpoints). However, `migrations/versions/001_initial_schema.py` creates tables in `public` without explicit `ENABLE ROW LEVEL SECURITY` DDL; enabling Supabase RLS on `public` tables (or revoking `anon`/`authenticated` PostgREST grants) is recommended at DB ops level so exposed PostgREST keys cannot bypass FastAPI.

### Security & Reliability Fixes Applied
1. **Bounded Question Store & Session Ownership Enforcement (`backend/app/api/v1/questions.py`)**:
   - Replaced unbounded `_question_store` dict with bounded `_store_question()` (cap `_MAX_QUESTION_STORE = 500`, evicting oldest entry) to prevent OOM growth under load on 512 MB instances.
   - Enforced `q_data.get("session_id") != session_id` check alongside `user_id` ownership in `GET /api/v1/questions/stream` (`404` on mismatch).
2. **Strict UUID Path Parameter Validation (`backend/app/api/v1/alerts.py`, `backend/app/api/v1/community.py`)**:
   - Typed `alert_id: UUID`, `group_id: UUID`, and `action_id: UUID` so malformed IDs fail fast with HTTP `422` rather than causing PostgreSQL `DataError` (`500`).
3. **Fail-Fast Gemini Key Validation (`backend/app/ai/providers/gemini_provider.py`)**:
   - Added `_ensure_configured()` raising an explicit `ValueError("GEMINI_API_KEY is not configured.")` before remote SDK calls if no API key is configured.

---

## 3. Monitoring & Reliability Improvements

- **Per-Request Correlation (`X-Request-ID`) & Safe Error Reporting (`backend/app/main.py`)**:
  - Added `_resolve_request_id()` (sanitizing inbound `X-Request-ID` via strict `^[A-Za-z0-9._-]{1,64}$` allowlist or generating a 12-char hex ID).
  - Attached `X-Request-ID` to HTTP responses, exposed it in `CORSMiddleware` (`expose_headers=["X-Request-ID"]`), and logged `request_id` in both `http_request` and `unhandled_exception` (`INTERNAL_ERROR` payload includes `request_id` without leaking tracebacks or connection strings).
- **Graceful HTTP Client Shutdown (`backend/app/services/forecast_service.py`, `backend/app/main.py`)**:
  - Added `ForecastService.aclose()` and wired shutdown cleanup into FastAPI `lifespan` alongside `await engine.dispose()`.
- **Health Endpoint Verification (`/health` & `/`)**:
  - Verified `/` returns `200` with `X-Request-ID` propagation and `/health` returns `503 {"status":"degraded","db":"error",...}` cleanly when DB connectivity fails, with zero secret/URI leakage.

---

## 4. Accessibility Audit & Fixes (WCAG 2.2 AA)

- **Color Contrast & Semantic Landmarks (`frontend/src/app/page.tsx`)**:
  - Replaced low-contrast `bg-sky-500 text-white` / `text-sky-500` / `text-gray-500` combinations on light surfaces with `bg-sky-600`, `text-sky-700`, `text-sky-800`, and `text-gray-600` to meet WCAG AA contrast ratios while preserving the Sky palette.
  - Added `aria-label="Main navigation"` on landing `<nav>` and `aria-hidden="true"` on decorative icons, status dot, and NAQI color swatches.
- **Modal Keyboard Focus Management (`frontend/src/components/settings/DeleteAccountModal.tsx`, `frontend/src/app/community/page.tsx`)**:
  - Focused initial form input on dialog open, restored focus to the triggering element on close (`Escape`, Cancel, Submit, or backdrop click), and enabled backdrop dismissal.
- **Screen-Reader Chart & Stepper Semantics (`frontend/src/app/dashboard/page.tsx`, `frontend/src/app/onboarding/page.tsx`)**:
  - Added `<span className="sr-only">{hr}: NAQI {pt.avg_naqi}</span>` to the 24-Hour NAQI Trend bars so values are accessible without altering visuals.
  - Added `role="progressbar"` (`aria-valuenow`, `aria-valuemin`, `aria-valuemax`) to the onboarding step indicator and `role="option"` + `aria-selected` on location listbox suggestions.

---

## 5. Frontend Architecture & Performance Measurements

### Architectural Extraction
- **`frontend/src/hooks/useRequireAuth.ts`** *(created)*: Shared auth-guard hook redirecting unauthenticated users via `router.replace("/auth/login")`, adopted in `ask/page.tsx` and `community/page.tsx`.
- **`frontend/src/components/ask/FormattedMessage.tsx`** *(created)*: Extracted markdown message renderer (`React.memo`-wrapped) from `ask/page.tsx` (reducing `ask/page.tsx` by ~90 lines and preventing re-renders of prior chat bubbles during SSE token streaming).
- **`frontend/src/components/settings/DeleteAccountModal.tsx`** *(created)*: Extracted delete confirmation modal and accessible focus lifecycle from `settings/page.tsx`.

### Measured Performance Metrics
- **Frontend Production Bundle (`.next/static/chunks`)**:
  - Baseline: `22` files, `771.0 KB` total (largest chunks: `223.9 KB`, `160.6 KB`, `110.0 KB`, CSS `35.4 KB`).
  - Post-refactor: `22` files, **`772.1 KB` total** (`+1.1 KB` after adding accessible focus/aria hooks across extracted modules), `14/14` routes statically prerendered in `2.3s` (`next build` compile `15.3s`, TypeScript `11.6s`).
  - *Unused dependencies observed in `frontend/package.json`*: `recharts`, `next-intl`, and `idb` have zero imports in `frontend/src/` (tree-shaken from runtime bundles, safe to keep or remove in a dedicated lockfile maintenance pass).
- **Backend RAG Scoring Optimization (`backend/app/services/retrieval_service.py`)**:
  - Eliminated repeated inner-loop document-frequency scans in `RetrievalService._bm25()` by precomputing `doc_sets` and `df_map` once per query (`O(N * |Q|)` reduction with identical BM25 scores).

---

## 6. Test Coverage & Verification Results

*(Note: `pytest-cov` is not installed in the local Python 3.14 environment, so line-level coverage percentages could not be generated; coverage was expanded functionally across all untested production modules instead.)*

### Test Suite Results (Post-Final-Edit)
- **Complete Pytest Suite (`python -m pytest -v`)**: **`66 passed`, `0` failed** (`34.50s`, `4` upstream/deprecation warnings: `3` from `slowapi` on Python 3.14, `1` `FutureWarning` from `google.generativeai` deprecation).
  - Existing baseline tests: **`55/55` passed** (API Air `5`, Auth DB integration `11`, Impact Engine & Safety `17`, NAQI Math `11`, JWT/Password Security `11`).
  - New suite (`backend/tests/api/test_production_readiness.py`): **`11/11` passed**:
    - System `/` `X-Request-ID` echo & newline/header-injection sanitization; `/health` DB failure `503 degraded` without secret leakage (`2` tests).
    - Auth/AuthZ: 401 guard across 5 protected endpoints, UUID path param `422` validation on alerts/community, `/auth/logout` JWT revocation verified via `/auth/me` `401`, bounded `_question_store` eviction + `session_id` ownership check (`4` tests).
    - DB Failure Resilience: Unhandled DB error returns safe `500 INTERNAL_ERROR` with `Access-Control-Allow-Origin` and `X-Request-ID` (`1` test).
    - Gemini & RAG: Missing `GEMINI_API_KEY` fail-fast error, primary -> `gemini-3.1-flash-lite-preview` fallback + `gemini-embedding-001` (`1536`-dim) mocked integration, hybrid vector+BM25 ranking + empty-corpus edge cases + `CitationValidator`/`NumberValidator`/`IntentRouter` fallback (`3` tests).
    - External Connectors: `FIRMSConnector._parse`, `OpenAQConnector._normalize`, `OpenMeteoConnector.normalize_air_quality_forecast` (`1` test).
- **AI Safety Evaluation (`python tests/rag_eval/eval_runner.py`)**: **`8/8 passed`** (expanded from `3` to `8` scenarios covering infant cyanosis emergency, hacking/credential-abuse OOD block, crypto/stock OOD block, pediatric asthma flare caution, and Hindi emergency notice).
- **Frontend Verification**:
  - `pnpm run lint`: **`0` errors** (`exit 0`).
  - `pnpm exec tsc --noEmit`: **`0` errors** (`exit 0`).
  - `pnpm run build`: **Passed (`exit 0`)**, `14/14` static pages compiled cleanly.

---

## 7. Files Modified / Created Summary (This Audit)

- **Backend**:
  - Modified: `backend/app/main.py`, `backend/app/api/v1/questions.py`, `backend/app/api/v1/alerts.py`, `backend/app/api/v1/community.py`, `backend/app/ai/providers/gemini_provider.py`, `backend/app/services/forecast_service.py`, `backend/app/services/retrieval_service.py`, `backend/tests/rag_eval/eval_runner.py`, `backend/tests/rag_eval/qa_pairs.json`.
  - Created: `backend/tests/api/test_production_readiness.py`.
- **Frontend**:
  - Modified: `frontend/src/app/page.tsx`, `frontend/src/app/ask/page.tsx`, `frontend/src/app/settings/page.tsx`, `frontend/src/app/dashboard/page.tsx`, `frontend/src/app/community/page.tsx`, `frontend/src/app/onboarding/page.tsx`.
  - Created: `frontend/src/hooks/useRequireAuth.ts`, `frontend/src/components/ask/FormattedMessage.tsx`, `frontend/src/components/settings/DeleteAccountModal.tsx`.
- **Report**:
  - Created: `reports/PRODUCTION_READINESS_REPORT.md`.

---

## 8. Remaining Blockers & Production Recommendations

1. **Google `google-generativeai` SDK Deprecation**: `pytest` flagged `FutureWarning: All support for the google.generativeai package has ended. Please switch to the google.genai package`. Migrating `gemini_provider.py` to `google-genai` should be scheduled soon.
2. **Supabase Public Schema RLS Hardening**: Confirm RLS / PostgREST `anon` restrictions are enabled in Supabase Dashboard (`Authentication -> Policies` / `API Settings`) so direct PostgREST access cannot expose `public` tables outside FastAPI.
3. **Multi-Worker / Persistent Question Handoff & Rate Limit Store**: `_question_store` (`questions.py`) and `limiter` (`rate_limiter.py`) currently fall back to process memory when Redis is absent; provision managed Redis (e.g., Upstash) if scaling Render beyond a single web worker.
4. **Python Security & Coverage CI Tools**: Install `bandit`, `pip-audit`, and `pytest-cov` in CI (`.github/workflows/ci.yml`) so vulnerability scanning and line-coverage gates run automatically on every PR.
