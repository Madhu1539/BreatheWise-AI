"""Impact parameter loader — NEVER hardcode. Spec Section 16.2."""

from __future__ import annotations

import json

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.plan import ImpactParameter

logger = structlog.get_logger(__name__)
_cache: dict = {}
_cv: str | None = None
CURRENT_VERSION = "1.0"


async def load_parameters(db: AsyncSession, version: str = CURRENT_VERSION) -> dict:
    global _cache, _cv
    if _cv == version and _cache:
        return _cache
    r = await db.execute(select(ImpactParameter).where(ImpactParameter.version == version))
    params = r.scalars().all()
    if not params:
        raise ValueError(f"No impact parameters for version {version!r}. Run seed.")
    _cache = {
        p.parameter_key: (p.value if isinstance(p.value, dict) else json.loads(p.value))
        for p in params
    }
    _cv = version
    logger.info("params_loaded", version=version, count=len(_cache))
    return _cache


def get_param(params: dict, key: str, subkey: str | None = None) -> float:
    if key not in params:
        raise KeyError(f"Missing impact parameter: {key!r}")
    v = params[key]
    if subkey:
        return float(v[subkey])
    return float(next(iter(v.values()))) if isinstance(v, dict) else float(v)
