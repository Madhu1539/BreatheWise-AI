"""
BreatheWise AI — FastAPI Application Entry Point
Spec: Section 48
"""
from __future__ import annotations

import re
import time
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config.settings import get_settings
from app.db.base import engine
from app.api.v1 import router as api_v1_router
from app.security.rate_limiter import limiter

logger = structlog.get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    logger.info("BreatheWise AI starting up", environment=settings.environment)
    yield
    logger.info("BreatheWise AI shutting down")
    await engine.dispose()


app = FastAPI(
    title="BreatheWise AI",
    description="Grounded Urban Air Quality & Low-Exposure Living Assistant",
    version="1.1.0",
    lifespan=lifespan,
    # Disable docs in production
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

# ------------------------------------------------------------------ #
# Rate limiter (slowapi)
# ------------------------------------------------------------------ #
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# ------------------------------------------------------------------ #
# Request logging & Security Headers middleware
# ------------------------------------------------------------------ #
@app.middleware("http")
async def process_request(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=round(duration_ms, 2),
    )
    return response

# ------------------------------------------------------------------ #
# CORS Middleware (added last so it wraps all responses & errors)
# ------------------------------------------------------------------ #
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def _cors_headers_for_request(request: Request) -> dict[str, str]:
    origin = request.headers.get("origin")
    if not origin:
        return {}
    allowed = origin in settings.cors_origins
    if not allowed and settings.cors_origin_regex:
        allowed = bool(re.fullmatch(settings.cors_origin_regex, origin))
    if not allowed:
        return {}
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
        "Vary": "Origin",
    }


# ------------------------------------------------------------------ #
# Global exception handler — never leak stack traces (spec Section 58)
# ------------------------------------------------------------------ #
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error("unhandled_exception", path=request.url.path, exc=str(exc), exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred.", "code": "INTERNAL_ERROR"},
        headers=_cors_headers_for_request(request),
    )


# ------------------------------------------------------------------ #
# Root & Health check (spec Section 70)
# ------------------------------------------------------------------ #
@app.get("/", tags=["System"])
async def root():
    """Public root endpoint for service discovery and uptime probes."""
    return {
        "service": "BreatheWise AI",
        "status": "ok",
        "version": "1.1.0",
        "health": "/health",
    }


@app.get("/health", tags=["System"])
async def health_check():
    """
    Public health check endpoint.
    Returns 200 when healthy, 503 when degraded.
    Does NOT expose secrets or infrastructure details.
    """
    from sqlalchemy import text
    import redis.asyncio as aioredis

    health = {
        "status": "ok",
        "version": "1.1.0",
        "db": "unknown",
        "redis": "unknown",
    }
    http_status = 200

    # Check database
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        health["db"] = "ok"
    except Exception as e:
        logger.error("health_check_db_failed", error=str(e))
        health["db"] = "error"
        health["status"] = "degraded"
        http_status = 503

    # Check Redis (falls back gracefully to memory)
    try:
        r = aioredis.from_url(settings.redis_url, socket_connect_timeout=1)
        await r.ping()
        await r.aclose()
        health["redis"] = "ok"
    except Exception:
        health["redis"] = "fallback_memory"

    return JSONResponse(content=health, status_code=http_status)


# ------------------------------------------------------------------ #
# API Routes (all prefixed with /api/v1/)
# ------------------------------------------------------------------ #
app.include_router(api_v1_router, prefix="/api/v1")

