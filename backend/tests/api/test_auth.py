"""Auth API tests — Phase 2 verification."""

from __future__ import annotations

import socket
import uuid
from urllib.parse import urlparse

import pytest
from httpx import ASGITransport, AsyncClient

from app.config.settings import get_settings
from app.main import app


def _is_db_online() -> bool:
    try:
        url = get_settings().database_url
        clean = url.replace("postgresql+asyncpg://", "http://").replace("postgresql://", "http://")
        p = urlparse(clean)
        host = p.hostname or "localhost"
        port = p.port or 5432
        s = socket.create_connection((host, port), timeout=1.5)
        s.close()
        return True
    except OSError:
        return False


DB_ONLINE = _is_db_online()


@pytest.fixture(scope="session")
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def make_user():
    uid = uuid.uuid4().hex[:8]
    return {
        "name": f"User {uid}",
        "email": f"test_{uid}@example.com",
        "password": "SecurePass123!",
        "preferred_language": "en",
    }


@pytest.mark.skipif(not DB_ONLINE, reason="PostgreSQL not reachable")
@pytest.mark.asyncio
async def test_register_success(client: AsyncClient):
    user = make_user()
    res = await client.post("/api/v1/auth/register", json=user)
    assert res.status_code in (201, 409)
    if res.status_code == 201:
        data = res.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"


@pytest.mark.skipif(not DB_ONLINE, reason="PostgreSQL not reachable")
@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient):
    user = make_user()
    r1 = await client.post("/api/v1/auth/register", json=user)
    assert r1.status_code == 201
    r2 = await client.post("/api/v1/auth/register", json=user)
    assert r2.status_code == 409
    assert "already exists" in r2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_register_weak_password(client: AsyncClient):
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Weak User",
            "email": f"weak_{uuid.uuid4().hex[:6]}@example.com",
            "password": "weak",
        },
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_register_invalid_email(client: AsyncClient):
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Invalid Email",
            "email": "not-an-email",
            "password": "ValidPassword123!",
        },
    )
    assert res.status_code == 422


@pytest.mark.skipif(not DB_ONLINE, reason="PostgreSQL not reachable")
@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    user = make_user()
    await client.post("/api/v1/auth/register", json=user)
    res = await client.post(
        "/api/v1/auth/login",
        json={
            "email": user["email"],
            "password": user["password"],
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert "refresh_token" in data


@pytest.mark.skipif(not DB_ONLINE, reason="PostgreSQL not reachable")
@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    user = make_user()
    await client.post("/api/v1/auth/register", json=user)
    res = await client.post(
        "/api/v1/auth/login",
        json={
            "email": user["email"],
            "password": "WrongPassword999!",
        },
    )
    assert res.status_code == 401


@pytest.mark.skipif(not DB_ONLINE, reason="PostgreSQL not reachable")
@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    res = await client.post(
        "/api/v1/auth/login",
        json={
            "email": f"nonexistent_{uuid.uuid4().hex[:8]}@example.com",
            "password": "SomePassword123!",
        },
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_me_without_auth(client: AsyncClient):
    res = await client.get("/api/v1/auth/me")
    assert res.status_code in (401, 403)


@pytest.mark.skipif(not DB_ONLINE, reason="PostgreSQL not reachable")
@pytest.mark.asyncio
async def test_me_with_valid_token(client: AsyncClient):
    user = make_user()
    reg = await client.post("/api/v1/auth/register", json=user)
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    res = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["email"] == user["email"]


@pytest.mark.asyncio
async def test_me_with_invalid_token(client: AsyncClient):
    res = await client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer invalid.fake.token"}
    )
    assert res.status_code == 401


@pytest.mark.skipif(not DB_ONLINE, reason="PostgreSQL not reachable")
@pytest.mark.asyncio
async def test_refresh_token(client: AsyncClient):
    user = make_user()
    reg = await client.post("/api/v1/auth/register", json=user)
    assert reg.status_code == 201
    rt = reg.json()["refresh_token"]
    res = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert res.status_code == 200
    assert "access_token" in res.json()
