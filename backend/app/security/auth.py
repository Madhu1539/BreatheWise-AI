"""JWT RS256/HS256 auth + Argon2id password hashing + JTI revocation. Spec Section 46."""

from __future__ import annotations

import base64
import hashlib
import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from uuid import UUID

import redis.asyncio as aioredis
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.db.base import get_db
from app.models.user import User

settings = get_settings()
logger = logging.getLogger(__name__)
_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def hash_password(plain: str) -> str:
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _alg() -> str:
    if not settings.jwt_private_key or settings.jwt_algorithm == "HS256":
        return "HS256"
    return settings.jwt_algorithm


def _priv() -> str:
    if _alg() == "HS256":
        return getattr(settings, "jwt_secret_key", None) or settings.secret_key
    return base64.b64decode(settings.jwt_private_key).decode()


def _pub() -> str:
    if _alg() == "HS256":
        return getattr(settings, "jwt_secret_key", None) or settings.secret_key
    return base64.b64decode(settings.jwt_public_key).decode()


def create_access_token(user_id: UUID) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=settings.access_token_expire_minutes)
    jti = str(uuid.uuid4())
    token = jwt.encode(
        {"sub": str(user_id), "type": "access", "jti": jti, "iat": now, "exp": exp},
        _priv(),
        algorithm=_alg(),
    )
    return token, exp


def create_refresh_token(user_id: UUID) -> tuple[str, datetime]:
    raw = secrets.token_urlsafe(64)
    exp = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)
    return raw, exp


def _hash_rt(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


_MAX_MEM_TOKENS = 2000
_mem_refresh_tokens: dict[str, tuple[str, datetime]] = {}
_mem_revoked_jtis: dict[str, float] = {}


def _prune_mem_refresh_tokens(now: datetime | None = None) -> None:
    """Remove expired entries and enforce bounded capacity on the in-memory refresh store."""
    current = now or datetime.now(UTC)
    for k, (_uid, exp_dt) in list(_mem_refresh_tokens.items()):
        if exp_dt <= current:
            _mem_refresh_tokens.pop(k, None)
    while len(_mem_refresh_tokens) >= _MAX_MEM_TOKENS:
        _mem_refresh_tokens.pop(next(iter(_mem_refresh_tokens)), None)


def _prune_mem_revoked_jtis(now_ts: float | None = None) -> None:
    """Remove expired entries and enforce bounded capacity on the in-memory JTI revocation list."""
    current_ts = now_ts if now_ts is not None else datetime.now(UTC).timestamp()
    for k, exp_ts in list(_mem_revoked_jtis.items()):
        if exp_ts < current_ts:
            _mem_revoked_jtis.pop(k, None)
    while len(_mem_revoked_jtis) >= _MAX_MEM_TOKENS:
        _mem_revoked_jtis.pop(next(iter(_mem_revoked_jtis)), None)


async def _redis():
    return aioredis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1)


async def store_refresh_token(user_id: UUID, raw: str, exp: datetime):
    hashed = _hash_rt(raw)
    try:
        r = await _redis()
        ttl = max(1, int((exp - datetime.now(UTC)).total_seconds()))
        await r.set(f"refresh:{hashed}", str(user_id), ex=ttl)
        await r.aclose()
    except Exception as exc:
        logger.debug("Redis unavailable storing refresh token, using bounded memory store: %s", exc)
        _prune_mem_refresh_tokens()
        _mem_refresh_tokens[hashed] = (str(user_id), exp)


async def validate_and_consume_refresh_token(raw: str) -> UUID | None:
    hashed = _hash_rt(raw)
    try:
        r = await _redis()
        uid = await r.get(f"refresh:{hashed}")
        if uid:
            await r.delete(f"refresh:{hashed}")
        await r.aclose()
        if uid:
            return UUID(uid)
    except Exception as exc:
        logger.debug(
            "Redis unavailable during refresh token validation, using memory store: %s", exc
        )
    if hashed in _mem_refresh_tokens:
        uid_str, exp = _mem_refresh_tokens.pop(hashed)
        if exp > datetime.now(UTC):
            return UUID(uid_str)
    return None


async def revoke_refresh_token(raw: str):
    hashed = _hash_rt(raw)
    try:
        r = await _redis()
        await r.delete(f"refresh:{hashed}")
        await r.aclose()
    except Exception as exc:
        logger.debug("Redis unavailable during refresh token revocation: %s", exc)
    _mem_refresh_tokens.pop(hashed, None)


async def revoke_access_token(token: str):
    """Revoke an access token by JTI until its expiry."""
    try:
        payload = jwt.decode(token, _pub(), algorithms=[_alg()])
    except JWTError:
        return
    jti = payload.get("jti")
    exp_ts = float(payload.get("exp") or 0)
    if not jti:
        return
    ttl = max(1, int(exp_ts - datetime.now(UTC).timestamp()))
    try:
        r = await _redis()
        await r.set(f"revoked_jti:{jti}", "1", ex=ttl)
        await r.aclose()
    except Exception as exc:
        logger.debug("Redis unavailable revoking JTI, using bounded memory store: %s", exc)
        _prune_mem_revoked_jtis()
        _mem_revoked_jtis[jti] = exp_ts


async def _is_jti_revoked(jti: str | None) -> bool:
    if not jti:
        return False
    _prune_mem_revoked_jtis()
    if jti in _mem_revoked_jtis:
        return True
    try:
        r = await _redis()
        res = await r.get(f"revoked_jti:{jti}")
        await r.aclose()
        return res is not None
    except Exception:
        return False


def verify_access_token(token: str):
    try:
        payload = jwt.decode(token, _pub(), algorithms=[_alg()])
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=401,
                detail="Invalid token type",
                headers={"WWW-Authenticate": "Bearer"},
            )
        sub = payload.get("sub")
        if not isinstance(sub, str):
            raise HTTPException(
                status_code=401,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            UUID(sub)
        except ValueError as exc:
            raise HTTPException(
                status_code=401,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        jti = payload.get("jti")
        if (
            jti
            and jti in _mem_revoked_jtis
            and _mem_revoked_jtis[jti] >= datetime.now(UTC).timestamp()
        ):
            raise HTTPException(
                status_code=401,
                detail="Token has been revoked",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return payload
    except JWTError as e:
        raise HTTPException(
            status_code=401,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e


async def get_current_user_id(token: str = Depends(oauth2_scheme)) -> UUID:
    payload = verify_access_token(token)
    if await _is_jti_revoked(payload.get("jti")):
        raise HTTPException(
            status_code=401,
            detail="Token has been revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return UUID(payload["sub"])


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
):
    uid = await get_current_user_id(token)
    result = await db.execute(select(User).where(User.id == uid))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
