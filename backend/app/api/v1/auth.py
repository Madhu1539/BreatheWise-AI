"""
Auth endpoints — spec Section 49.1.
POST /auth/register, /login, /logout, /refresh, GET /me
"""

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.db.base import get_db
from app.repositories.household_repository import HouseholdRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.security.auth import (
    create_access_token,
    create_refresh_token,
    get_current_user_id,
    hash_password,
    oauth2_scheme,
    revoke_access_token,
    revoke_refresh_token,
    store_refresh_token,
    validate_and_consume_refresh_token,
    verify_password,
)
from app.security.rate_limiter import RATE_LIMITS, limiter

router = APIRouter()
logger = structlog.get_logger(__name__)
settings = get_settings()


def _token_resp(user, access_token, refresh_token):
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


@router.post("/register", status_code=201, response_model=TokenResponse)
@limiter.limit(RATE_LIMITS["register"])
async def register(request: Request, body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    if await repo.get_by_email(body.email):
        raise HTTPException(409, "Account already exists with this email.")
    pw_hash = hash_password(body.password)
    user = await repo.create(body.email, body.name, pw_hash, "email", body.preferred_language)
    await HouseholdRepository(db).create(user.id)
    await db.commit()
    await db.refresh(user)
    at, _ = create_access_token(user.id)
    rt, exp = create_refresh_token(user.id)
    await store_refresh_token(user.id, rt, exp)
    logger.info("user_registered", user_id=str(user.id))
    return _token_resp(user, at, rt)


@router.post("/login", response_model=TokenResponse)
@limiter.limit(RATE_LIMITS["login"])
async def login(request: Request, body: LoginRequest, db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    user = await repo.get_by_email(body.email)
    dummy = "$argon2id$v=19$m=65536,t=2,p=2$dummydummydummy$dummydummydummydummydummydummy"
    stored = user.password_hash if user else dummy
    if not verify_password(body.password, stored) or user is None:
        raise HTTPException(401, "Invalid email or password.")
    if user.auth_provider != "email":
        raise HTTPException(400, f"Use {user.auth_provider} login.")
    at, _ = create_access_token(user.id)
    rt, exp = create_refresh_token(user.id)
    await store_refresh_token(user.id, rt, exp)
    logger.info("user_logged_in", user_id=str(user.id))
    return _token_resp(user, at, rt)


@router.post("/logout")
async def logout(
    body: LogoutRequest,
    token: str = Depends(oauth2_scheme),
    _uid: UUID = Depends(get_current_user_id),
):
    await revoke_refresh_token(body.refresh_token)
    await revoke_access_token(token)
    return {"message": "Logged out."}


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit(RATE_LIMITS["refresh"])
async def refresh(request: Request, body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    uid = await validate_and_consume_refresh_token(body.refresh_token)
    if not uid:
        raise HTTPException(401, "Invalid or expired refresh token.")
    await revoke_refresh_token(body.refresh_token)
    user = await UserRepository(db).get_by_id(uid)
    if not user:
        raise HTTPException(401, "User not found.")
    at, _ = create_access_token(user.id)
    rt, exp = create_refresh_token(user.id)
    await store_refresh_token(user.id, rt, exp)
    return _token_resp(user, at, rt)


class UserUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    preferred_language: str | None = Field(default=None, pattern="^(en|hi)$")


@router.get("/me", response_model=UserResponse)
async def get_me(uid: UUID = Depends(get_current_user_id), db: AsyncSession = Depends(get_db)):
    user = await UserRepository(db).get_by_id(uid)
    if not user:
        raise HTTPException(404, "User not found.")
    return UserResponse.model_validate(user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    body: UserUpdateRequest,
    uid: UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    repo = UserRepository(db)
    user = await repo.get_by_id(uid)
    if not user:
        raise HTTPException(404, "User not found.")
    if body.name is not None:
        user.name = body.name.strip()
    if body.preferred_language is not None:
        user.preferred_language = body.preferred_language
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.get("/oauth/google")
async def google_start():
    if not getattr(settings, "google_client_id", ""):
        raise HTTPException(501, "Google OAuth not configured. Set GOOGLE_CLIENT_ID.")
    raise HTTPException(501, "Coming soon.")


@router.get("/oauth/google/callback")
async def google_callback(code: str):
    raise HTTPException(501, "Coming soon.")
