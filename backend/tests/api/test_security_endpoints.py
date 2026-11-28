"""API security tests: headers, input validation, IDOR protection, and error handling."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.questions import _question_store, _store_question
from app.db.base import get_db
from app.main import app
from app.models.user import User
from app.security.auth import get_current_user, get_current_user_id


def _fake_user(email: str = "sec@breathewise.app") -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        name="Security Test User",
        auth_provider="email",
        preferred_language="en",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


@pytest.fixture
def auth_override():
    user = _fake_user()
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_current_user_id] = lambda: user.id
    yield user
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_current_user_id, None)


@pytest.fixture
def mock_db_override():
    db = AsyncMock()
    db.commit = AsyncMock()
    db.flush = AsyncMock()
    db.rollback = AsyncMock()

    async def _gen():
        yield db

    app.dependency_overrides[get_db] = _gen
    yield db
    app.dependency_overrides.pop(get_db, None)


class TestSecurityHeadersAndCors:
    @pytest.mark.asyncio
    async def test_security_headers_present_and_untrusted_cors_rejected(self):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.get("/", headers={"Origin": "https://evil-attacker.example.com"})
            assert res.status_code == 200
            assert res.headers.get("X-Content-Type-Options") == "nosniff"
            assert res.headers.get("X-Frame-Options") == "DENY"
            assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
            assert (
                res.headers.get("Permissions-Policy")
                == "geolocation=(self), camera=(), microphone=()"
            )
            assert res.headers.get("Access-Control-Allow-Origin") is None

    @pytest.mark.asyncio
    async def test_auth_routes_set_cache_control_no_store(self):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.post("/api/v1/auth/login", json={})
            assert res.status_code == 422
            assert res.headers.get("Cache-Control") == "no-store"

    @pytest.mark.asyncio
    async def test_hsts_header_emitted_in_production_mode(self):
        with patch("app.main.settings.environment", "production"):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                res = await client.get("/")
                assert res.status_code == 200
                assert (
                    res.headers.get("Strict-Transport-Security")
                    == "max-age=31536000; includeSubDomains"
                )


class TestStrictInputValidation:
    @pytest.mark.asyncio
    async def test_plans_generate_rejects_out_of_range_coords(self, auth_override):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            bad_lat = await client.post("/api/v1/plans/generate", json={"lat": 120.0, "lon": 77.2})
            bad_lon = await client.post("/api/v1/plans/generate", json={"lat": 28.6, "lon": -250.0})
            bad_type = await client.post(
                "/api/v1/plans/generate", json={"lat": 28.6, "lon": 77.2, "plan_type": "arbitrary"}
            )
            assert bad_lat.status_code == 422
            assert bad_lon.status_code == 422
            assert bad_type.status_code == 422

    @pytest.mark.asyncio
    async def test_bulk_members_rejects_invalid_and_oversized_payloads(self, auth_override):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            bad_role = await client.put(
                "/api/v1/household/members/bulk",
                json={"members": [{"age_group": "invalid_role"}]},
            )
            bad_cond = await client.put(
                "/api/v1/household/members/bulk",
                json={
                    "members": [
                        {"age_group": "adult", "sensitive_conditions": ["unknown_condition"]}
                    ]
                },
            )
            oversized = await client.put(
                "/api/v1/household/members/bulk",
                json={"members": [{"age_group": "adult"}] * 26},
            )
            assert bad_role.status_code == 422
            assert bad_cond.status_code == 422
            assert oversized.status_code == 422

    @pytest.mark.asyncio
    async def test_places_search_validates_query_and_countrycodes(self, auth_override):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            short_q = await client.get("/api/v1/places/search?q=a")
            bad_cc = await client.get("/api/v1/places/search?q=Delhi&countrycodes=in;drop")
            assert short_q.status_code == 422
            assert bad_cc.status_code == 422

    @pytest.mark.asyncio
    async def test_questions_rejects_unsupported_language_or_coords(self, auth_override):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            bad_lang = await client.post(
                "/api/v1/questions",
                json={"question": "What is today AQI?", "language": "fr"},
            )
            bad_coords = await client.post(
                "/api/v1/questions",
                json={"question": "What is today AQI?", "lat": 95.0, "lon": 77.0},
            )
            assert bad_lang.status_code == 422
            assert bad_coords.status_code == 422


class TestAuthorizationAndIdorIsolation:
    @pytest.mark.asyncio
    async def test_unauthenticated_mutations_and_lookups_fail_closed(self):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            endpoints = [
                ("POST", "/api/v1/plans/generate", {"lat": 28.61, "lon": 77.20}),
                ("PUT", "/api/v1/household/members/bulk", {"members": []}),
                ("GET", "/api/v1/places/search?q=Delhi", None),
                ("POST", "/api/v1/impact/compare", {}),
                ("DELETE", "/api/v1/privacy/account", None),
            ]
            for method, path, payload in endpoints:
                res = await client.request(method, path, json=payload)
                assert res.status_code == 401, f"{method} {path} returned {res.status_code}"

    @pytest.mark.asyncio
    async def test_question_stream_prevents_cross_user_access(self, mock_db_override):
        owner_id = str(uuid.uuid4())
        other_user = _fake_user("other@breathewise.app")
        qid = str(uuid.uuid4())
        sid = str(uuid.uuid4())
        _store_question(
            qid,
            {
                "question_id": qid,
                "question": "Private user question",
                "session_id": sid,
                "user_id": owner_id,
                "language": "en",
                "safety_level": "safe",
            },
        )
        app.dependency_overrides[get_current_user] = lambda: other_user
        try:
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                res = await client.get(
                    f"/api/v1/questions/stream?question_id={qid}&session_id={sid}"
                )
                assert res.status_code == 404
        finally:
            _question_store.pop(qid, None)
            app.dependency_overrides.pop(get_current_user, None)

    @pytest.mark.asyncio
    async def test_rate_limiter_enforces_429_when_enabled(self, mock_db_override):
        from types import SimpleNamespace

        from app.security.rate_limiter import limiter

        prev_enabled = limiter.enabled
        limiter.enabled = True
        limiter.reset()
        try:
            with patch("app.api.v1.auth.UserRepository") as mock_repo_cls:
                repo = mock_repo_cls.return_value
                repo.get_by_email = AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4()))
                async with AsyncClient(
                    transport=ASGITransport(app=app), base_url="http://test"
                ) as client:
                    statuses = []
                    for _ in range(7):
                        res = await client.post(
                            "/api/v1/auth/register",
                            json={
                                "email": "ratelimit@breathewise.app",
                                "password": "ValidPassword1!",
                                "name": "Rate Limit User",
                            },
                        )
                        statuses.append(res.status_code)
                    assert 409 in statuses
                    assert 429 in statuses
        finally:
            limiter.reset()
            limiter.enabled = prev_enabled
