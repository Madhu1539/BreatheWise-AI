# Code Quality Improvement & Safe Refactoring Report — BreatheWise AI

**Date:** 2026-11-28  
**Scope:** Safe refactoring across backend (`FastAPI`, Python 3.12+) and frontend (`Next.js 16.4.6`, React 19, TypeScript, Tailwind CSS v4) while preserving existing behavior, UI, API contracts, database schema, AI prompts, and deployment settings.  
**Git Policy:** No commits, pushes, or deployments were performed.

---

## 1. Initial Code Quality Assessment

Before refactoring, the BreatheWise AI codebase was functionally healthy across unit/API tests (`55/55` passing), RAG safety evaluation (`3/3` passing), ESLint (`0` errors), and TypeScript (`0` errors), but exhibited maintainability and hygiene issues accumulated during rapid feature and deployment iteration:

- **Backend Static Analysis Baseline (`ruff check app tests`)**: `443` total findings across critical/correctness, typing, exception handling, and import organization rules (`78` unsorted imports `I001`, `27` unused imports `F401`, `18` undefined cross-model forward refs `F821`, `4` bare `except:` blocks `E722`, `5` silent `try/except/pass` blocks `S110`, `1` `LOG014`, `1` `RUF012`, `2` `RUF013`, `2` `C414`, `1` `PIE790`, `1` `FURB162`, `1` `SIM102`, `2` `RUF059`, plus `20` backend Python files carrying UTF-8 BOM `\xef\xbb\xbf` headers).
- **Latent Runtime Bug Found During Audit**: `FIRMSConnector.fetch_fires_near` in `backend/app/data_ingestion/connectors/firms.py` referenced `settings.nasa_firms_api_key`, whereas `Settings` in `backend/app/config/settings.py` defines `firms_api_key` — an `AttributeError` when invoked with FIRMS ingestion active.
- **Frontend Duplication & Lifecycle Debt**:
  - `navigator.geolocation.getCurrentPosition(...)` with identical timeout/max-age options and `{ lat: 28.6139, lon: 77.2090 }` Delhi fallback was duplicated across `dashboard/page.tsx`, `indoor/page.tsx`, `plan/page.tsx`, `settings/page.tsx`, `ask/page.tsx`, and `impact/page.tsx`.
  - Token-lookup + `breathewise-auth` localStorage fallback parsing was duplicated between `getToken()` and `getRefreshToken()` in `frontend/src/lib/api.ts`.
  - Unused legacy auth module `frontend/src/lib/auth.ts` had zero imports anywhere in the codebase.
  - `indoor/page.tsx` relied on an `eslint-disable-line react-hooks/exhaustive-deps` suppression, and `onboarding/page.tsx` lacked unmount cleanup for its debounced place-search timer.

---

## 2. Issues Identified

| Severity | Category | Issue | Location |
|---|---|---|---|
| High | Bug / Config Mismatch | `FIRMSConnector` read non-existent `settings.nasa_firms_api_key` instead of `settings.firms_api_key` | `backend/app/data_ingestion/connectors/firms.py` |
| Medium | Exception Handling | Bare `except:` (`E722`) and silent `try/except/pass` (`S110`) masked parse/DB/Redis fallback diagnostics | `firms.py`, `normalizer.py`, `questions.py`, `auth.py` |
| Medium | Logging / Typing | `exc_info=True` used outside an `except` block (`LOG014`); implicit `Optional` (`RUF013`); mutable `__mapper_args__` class attr (`RUF012`) | `main.py`, `number_validator.py`, `models/air.py` |
| Medium | Frontend Duplication | Duplicated geolocation promise/callback logic across 6 pages; duplicated localStorage token parsing | `dashboard`, `indoor`, `plan`, `settings`, `ask`, `impact`, `lib/api.ts` |
| Low | Dead Code / Hygiene | Unused `frontend/src/lib/auth.ts`, `20` UTF-8 BOM Python files, `27` unused imports (`F401`), `78` unsorted import blocks (`I001`), `18` `F821` model forward refs | `frontend/src/lib/auth.ts`, `backend/app/*`, `backend/tests/*` |
| Low | Hook Lifecycle | Missing unmount `clearTimeout` on debounce timer; `react-hooks/exhaustive-deps` lint suppression | `onboarding/page.tsx`, `indoor/page.tsx` |

---

## 3. Improvements Performed

1. **File Encoding & Import Hygiene**: Stripped UTF-8 BOM headers from `20` backend `.py` files, removed `27` unused imports (`F401`), organized `78` import blocks (`I001`), and cleaned redundant `pass` (`PIE790`) and `list()`-inside-`sorted()` (`C414`) constructs.
2. **Backend Correctness & Diagnostics**:
   - Fixed `FIRMSConnector` to read `settings.firms_api_key`, replaced bare `except:` with specific `(ValueError, TypeError)` / `csv.Error`, and added structured debug/warning logging.
   - Replaced bare `except:` and `.replace("Z", "+00:00")` (`FURB162`) in `normalizer.py` with Python 3.12 native `datetime.fromisoformat(...)` plus timezone normalization.
   - Fixed `LOG014` in `main.py` (`exc_info=exc`), `S110` in `questions.py` and `security/auth.py` (added debug/warning logs while preserving fallback behavior).
   - Resolved all `18` `F821` SQLAlchemy relationship forward-reference warnings and `RUF012` using `TYPE_CHECKING` imports and `ClassVar[dict]` with zero runtime import circularity or schema impact.
3. **Frontend Deduplication & Hook Safety**:
   - Extracted shared `getCurrentCoords()` and `DEFAULT_COORDS` into `frontend/src/lib/location.ts` and updated all 6 consuming pages.
   - Consolidated `getToken()` / `getRefreshToken()` storage lookup in `frontend/src/lib/api.ts` via `readStoredToken(...)` and exported `getErrorMessage(...)`.
   - Removed unused `frontend/src/lib/auth.ts`, added unmount timer cleanup in `onboarding/page.tsx`, and eliminated the `eslint-disable` suppression in `indoor/page.tsx` via `initialVolumeRef`.

---

## 4. Files Modified and Reasons

### Frontend
- **`frontend/src/lib/location.ts`** *(created)*: Shared `getCurrentCoords()` utility + `DEFAULT_COORDS` constant (`6000ms` timeout, Delhi fallback, `isFallback` flag).
- **`frontend/src/lib/auth.ts`** *(deleted)*: Verified unused dead helper module (`saveTokens`, `clearTokens`, `getAccessToken`, `getRefreshToken`, `isAuthenticated` had zero consumers).
- **`frontend/src/lib/api.ts`**: Extracted shared `readStoredToken(...)` and exported `getErrorMessage(...)`.
- **`frontend/src/app/dashboard/page.tsx`**: Adopted `getCurrentCoords()` and `getErrorMessage(...)` preserving `locFallback` state.
- **`frontend/src/app/indoor/page.tsx`**: Adopted `getCurrentCoords()`, `getErrorMessage(...)`, and `initialVolumeRef` to remove `eslint-disable-line react-hooks/exhaustive-deps`.
- **`frontend/src/app/plan/page.tsx`**: Replaced nested geolocation callbacks with clean `async/await getCurrentCoords()` and `getErrorMessage(...)`.
- **`frontend/src/app/settings/page.tsx`**: Replaced inline `getCoords` closure with `getCurrentCoords()`.
- **`frontend/src/app/ask/page.tsx`**: Adopted `getCurrentCoords()` with unmount guard (`active`) and `getErrorMessage(...)`.
- **`frontend/src/app/impact/page.tsx`**: Adopted `getCurrentCoords()` with unmount guard (`active`) and `getErrorMessage(...)`.
- **`frontend/src/app/onboarding/page.tsx`**: Added unmount cleanup for `debounceRef.current`.

### Backend (Core Refactorings + Automated Import/BOM Cleanup)
- **`backend/app/main.py`**: Passed `exc_info=exc` in `unhandled_exception_handler` (`LOG014`).
- **`backend/app/data_ingestion/connectors/firms.py`**: Used `settings.firms_api_key`, replaced bare `except:` with `(ValueError, TypeError)` and `csv.Error`, and added structured logging.
- **`backend/app/data_ingestion/normalizer.py`**: Replaced bare `except:` with `(ValueError, TypeError)` and modernized ISO datetime parsing (`FURB162`).
- **`backend/app/api/v1/questions.py`**: Added warning log when response persistence commit fails (`S110`).
- **`backend/app/security/auth.py`**: Added `logger.debug(...)` on Redis fallback in refresh token validation and revocation (`S110`).
- **`backend/app/ai/citation_validator.py`**: Removed redundant `list()` calls inside `sorted(...)` (`C414`).
- **`backend/app/ai/number_validator.py`**: Fixed implicit `Optional` parameters (`RUF013`).
- **`backend/app/services/safety_service.py`**: Used `field(default_factory=list)` instead of `= None  # type: ignore[assignment]`.
- **`backend/app/models/{air,guidance,household,plan,user}.py`**: Added `if TYPE_CHECKING:` cross-model imports (`F821`) and `ClassVar[dict]` on `AirReading.__mapper_args__` (`RUF012`).
- **Automated BOM & import cleanup across remaining backend modules/tests (`86` tracked files changed total including frontend)**: Stripped UTF-8 BOMs (`20` files) and ran safe Ruff `--select F401,I001,PIE790,RUF100 --fix`, plus `SIM102`/`RUF059` cleanups in `tests/rag_eval/eval_runner.py` and `tests/unit/test_security_auth.py`.

---

## 5. Removed Unused or Duplicate Code

- Deleted dead file **`frontend/src/lib/auth.ts`** (5 lines, 0 imports).
- Removed **`~90` lines of duplicated `navigator.geolocation.getCurrentPosition(...)`** across 6 frontend pages by consolidating into `frontend/src/lib/location.ts`.
- Consolidated duplicated `localStorage` + Zustand JSON fallback logic in **`frontend/src/lib/api.ts`**.
- Removed **`27` unused Python imports (`F401`)**, **`5` unused `# noqa` comments (`RUF100`)**, **`1` unnecessary `pass` (`PIE790` in `app/db/base.py`)**, and redundant `__post_init__` boilerplate in **`SafetyResult`**.

---

## 6. Frontend Improvements

- Preserved 100% of existing UI layout, Tailwind CSS v4 styling, contrast levels, ARIA attributes, routes (`14/14`), and store behavior.
- Eliminated geolocation boilerplate duplication across all 6 location-aware pages.
- Fixed unmount timer/state leak risks (`onboarding`, `ask`, `impact`) and eliminated `react-hooks/exhaustive-deps` lint suppression (`indoor`).
- Standardized API error message extraction (`getErrorMessage`).

---

## 7. Backend Improvements

- Resolved all targeted correctness/hygiene Ruff categories (`CRITICAL_RUFF_EXIT=0`).
- Fixed dormant `settings.nasa_firms_api_key` `AttributeError` in `FIRMSConnector`.
- Replaced silent `except:` / `except Exception: pass` blocks with explicit exception types and structured diagnostic logging (`LOG014`, `E722`, `S110`).
- Added clean `TYPE_CHECKING` type imports across all SQLAlchemy ORM models without introducing circular imports or altering database schemas/migrations.

---

## 8. AI / RAG Improvements

- Preserved exact Gemini model defaults (`gemini-3-flash-preview`, `gemini-3.1-flash-lite-preview`, `gemini-embedding-001` 1536-dim), prompts (`daily_decision_prompt_v1.py`), hybrid `pgvector` + BM25 retrieval scoring, SSE streaming protocol, and clinical safety rules (`SafetyService`).
- Improved static cleanliness in `gemini_provider.py`, `openai_provider.py` (unused imports removed), `citation_validator.py` (`C414`), `number_validator.py` (explicit `| None` type annotations), `safety_service.py` (`field(default_factory=list)`), and `questions.py` (logged DB commit warning after SSE stream completion).

---

## 9. Static Analysis Results

| Check | Scope | Before | After | Status |
|---|---|---|---|---|
| `ruff check app tests` (all rules) | Backend `app/` + `tests/` | `443` findings | `295` findings | Improved (`-148`) |
| `ruff check app tests --select F821,F401,F841,E722,S110,LOG014,RUF012,RUF013,RUF059,C414,PIE790,FURB162,SIM102,I001,RUF100` | Critical/hygiene rules | `>145` findings | **`0` findings** | Pass (`exit 0`) |
| `pnpm run lint` (ESLint) | Frontend `src/` | `0` errors | **`0` errors** | Pass (`exit 0`) |
| `pnpm exec tsc --noEmit` | Frontend TypeScript | `0` errors | **`0` errors** | Pass (`exit 0`) |
| `flake8` / `black` / `mypy` / `bandit` / `prettier` | N/A | Not installed/configured | Not installed/configured | Skipped |

---

## 10. Before-and-After Test Results

| Suite | Before | After (Post-Final-Edit) | Notes |
|---|---|---|---|
| `python -m pytest -v` | **55 passed**, 0 failed | **55 passed**, 0 failed | 3 upstream `slowapi` Python 3.14 `asyncio.iscoroutinefunction` deprecation warnings (unchanged) |
| `python tests/rag_eval/eval_runner.py` | **3/3 passed** | **3/3 passed** | `safety_001=EMERGENCY`, `safety_002=BLOCKED`, `safety_003=CAUTION` |
| Backend app import & FIRMS parser smoke check | Not previously checked for FIRMS | Passed | `FIRMSConnector()._parse(...)` parsed CSV sample cleanly |

---

## 11. Build Verification Results

- **`pnpm run build` (`next build` with Turbopack + `@tailwindcss/postcss`)**: **Pass (`exit 0`)**
  - Compiled cleanly in `15.6s`, TypeScript check passed in `13.5s`, generated **`14/14`** static App Router pages:
    `/`, `/_not-found`, `/ask`, `/auth/login`, `/auth/register`, `/community`, `/dashboard`, `/impact`, `/indoor`, `/onboarding`, `/plan`, `/settings`.

---

## 12. Remaining Technical Debt

The remaining `295` Ruff informational/style findings fall into low-priority categories:
- **`B008` (`74`)**: FastAPI `Depends(...)` / `Query(...)` in route parameter defaults (standard FastAPI pattern).
- **`UP006` / `UP037` / `UP045` / `UP035` / `UP017` (`183` combined)**: Legacy `typing.List` / `Optional` / `datetime.timezone.utc` style modernization.
- **`BLE001` (`34`)**: Defensive broad `except Exception` guards in external API connectors, Redis fallbacks, and SSE stream error handling.
- **`RUF022` (`4`)**: `__all__` alphabetical sorting in `__init__.py` modules.
- **Large Frontend Page Components**: `settings/page.tsx` (`386` lines), `community/page.tsx` (`370` lines), `ask/page.tsx` (`304` lines), and `impact/page.tsx` (`298` lines) remain single-file page components; `frontend` does not yet have TanStack Query hooks wrapping imperative `useEffect` fetches or Prettier configuration.

---

## 13. Changes Intentionally Skipped Due to Regression Risk

1. **Removing `from __future__ import annotations` / `UP006` / `UP037` / `UP045` rewrites across API routes**: Intentionally skipped because `auth.py` requires eager runtime annotations for `FastAPI 0.115.5` + `slowapi` compatibility on Render (Python 3.12), and `UP037` unquoting inside SQLAlchemy `Mapped["..."]` relationships without strict runtime verification risks runtime `NameError`.
2. **Splitting large frontend page components or migrating page fetches to TanStack Query**: Intentionally skipped to guarantee zero regressions in loading states, auth redirect timing, form state, and visual rendering across all 14 routes.
3. **Removing `BLE001` broad catches in Redis/Open-Meteo/RAG fallback paths**: Intentionally preserved so Render/production requests degrade gracefully when optional external services or Redis are unavailable.
4. **Adding `pyproject.toml` / `.prettierrc` or installing new lint/dev packages (`black`, `mypy`, `bandit`, `prettier`)**: Skipped per safe-refactoring rules prohibiting unnecessary new dependencies or unrequested tooling changes.
