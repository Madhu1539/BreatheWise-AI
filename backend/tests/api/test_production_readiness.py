"""Production readiness tests: health, reliability, authz, DB failures, Gemini, RAG, and connectors."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.ai.citation_validator import CitationValidator
from app.ai.intent_router import IntentRouter, IntentType
from app.ai.number_validator import NumberValidator
from app.ai.providers.base import LLMMessage
from app.ai.providers.gemini_provider import GeminiProvider
from app.api.v1.questions import _MAX_QUESTION_STORE, _question_store, _store_question
from app.data_ingestion.connectors.firms import FIRMSConnector
from app.data_ingestion.connectors.openaq import OpenAQConnector
from app.data_ingestion.connectors.openmeteo import OpenMeteoConnector
from app.db.base import get_db
from app.main import app
from app.models.user import User
from app.security.auth import create_access_token, get_current_user, get_current_user_id
from app.services.retrieval_service import RetrievalService


def _make_mock_user() -> User:
    return User(
        id=uuid.uuid4(),
        email="readiness@breathewise.app",
        name="Readiness User",
        auth_provider="email",
        preferred_language="en",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


class TestSystemHealthAndTracing:
    @pytest.mark.asyncio
    async def test_root_and_request_id_propagation(self):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.get("/", headers={"X-Request-ID": "trace-abc-123"})
            assert res.status_code == 200
            assert res.json()["status"] == "ok"
            assert res.headers.get("X-Request-ID") == "trace-abc-123"

            # Malicious/invalid request ID header must be replaced safely
            res_bad = await client.get("/", headers={"X-Request-ID": "bad\r\ninjection header!"})
            assert res_bad.status_code == 200
            assert res_bad.headers.get("X-Request-ID")
            assert res_bad.headers.get("X-Request-ID") != "bad\r\ninjection header!"

    @pytest.mark.asyncio
    async def test_health_degraded_returns_503_without_leaking_secrets(self):
        broken_conn = AsyncMock()
        broken_conn.__aenter__.side_effect = RuntimeError("postgresql://secret:pw@host/db down")
        fake_engine = MagicMock()
        fake_engine.connect.return_value = broken_conn
        with patch("app.main.engine", fake_engine):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                res = await client.get("/health")
                assert res.status_code == 503
                body = res.json()
                assert body["status"] == "degraded"
                assert body["db"] == "error"
                assert "secret" not in res.text
                assert "postgresql://" not in res.text


class TestAuthAndAuthorizationHardening:
    @pytest.mark.asyncio
    async def test_protected_routes_require_auth(self):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            for method, path in [
                ("GET", "/api/v1/household"),
                ("GET", "/api/v1/plans/current"),
                ("GET", "/api/v1/alerts"),
                ("GET", "/api/v1/privacy/export"),
                ("GET", "/api/v1/questions/history"),
            ]:
                res = await client.request(method, path)
                assert res.status_code == 401, (
                    f"Expected 401 for {method} {path}, got {res.status_code}"
                )

    @pytest.mark.asyncio
    async def test_invalid_uuid_path_params_return_422(self):
        mock_user = _make_mock_user()
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_current_user_id] = lambda: mock_user.id
        try:
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                r1 = await client.delete("/api/v1/alerts/not-a-uuid")
                r2 = await client.post("/api/v1/community/groups/not-a-uuid/join")
                r3 = await client.post("/api/v1/community/actions/not-a-uuid/endorse")
                assert r1.status_code == 422
                assert r2.status_code == 422
                assert r3.status_code == 422
        finally:
            app.dependency_overrides.pop(get_current_user, None)
            app.dependency_overrides.pop(get_current_user_id, None)

    @pytest.mark.asyncio
    async def test_logout_revokes_access_token_for_subsequent_calls(self):
        uid = uuid.uuid4()
        token, _ = create_access_token(uid)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res_logout = await client.post(
                "/api/v1/auth/logout",
                json={"refresh_token": "dummy-rt"},
                headers={"Authorization": f"Bearer {token}"},
            )
            assert res_logout.status_code == 200
            res_me = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert res_me.status_code == 401

    @pytest.mark.asyncio
    async def test_question_store_bounded_and_session_enforced(self):
        _question_store.clear()
        for i in range(_MAX_QUESTION_STORE + 5):
            _store_question(
                f"q-{i}",
                {"question_id": f"q-{i}", "user_id": "u1", "session_id": "s1"},
            )
        assert len(_question_store) == _MAX_QUESTION_STORE
        assert "q-0" not in _question_store

        mock_user = _make_mock_user()
        _store_question(
            "owned-q",
            {
                "question_id": "owned-q",
                "user_id": str(mock_user.id),
                "session_id": "expected-session",
                "question": "What is PM2.5?",
                "safety_level": "SAFE",
            },
        )
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db] = lambda: AsyncMock()
        try:
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                res = await client.get(
                    "/api/v1/questions/stream?question_id=owned-q&session_id=wrong-session"
                )
                assert res.status_code == 404
        finally:
            app.dependency_overrides.pop(get_current_user, None)
            app.dependency_overrides.pop(get_db, None)
            _question_store.clear()


class TestDatabaseFailureResilience:
    @pytest.mark.asyncio
    async def test_unhandled_db_failure_returns_safe_500_with_cors_and_request_id(self):
        mock_user = _make_mock_user()
        broken_db = AsyncMock()
        broken_db.execute.side_effect = RuntimeError("sensitive internal pg error")
        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_db] = lambda: broken_db
        try:
            async with AsyncClient(
                transport=ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://test",
            ) as client:
                res = await client.get(
                    "/api/v1/community/groups",
                    headers={"Origin": "http://localhost:3000"},
                )
                assert res.status_code == 500
                body = res.json()
                assert body["code"] == "INTERNAL_ERROR"
                assert "sensitive internal pg error" not in res.text
                assert res.headers.get("Access-Control-Allow-Origin") == "http://localhost:3000"
                assert res.headers.get("X-Request-ID")
        finally:
            app.dependency_overrides.pop(get_current_user, None)
            app.dependency_overrides.pop(get_db, None)


class TestGeminiAndRAGIntegration:
    @pytest.mark.asyncio
    async def test_gemini_provider_requires_key(self):
        with patch("app.ai.providers.gemini_provider.settings") as mock_settings:
            mock_settings.gemini_api_key = ""
            mock_settings.ai_api_key = ""
            mock_settings.ai_model = "gemini-3-flash-preview"
            provider = GeminiProvider()
            with pytest.raises(ValueError, match="GEMINI_API_KEY"):
                await provider.complete([LLMMessage(role="user", content="Hi")])

    @pytest.mark.asyncio
    async def test_gemini_complete_fallback_and_embed(self):
        fake_usage = SimpleNamespace(
            prompt_token_count=10, candidates_token_count=20, total_token_count=30
        )
        fake_resp = SimpleNamespace(text="Wear an N95 mask.", usage_metadata=fake_usage)
        mock_model_primary = MagicMock()
        mock_model_primary.generate_content_async = AsyncMock(side_effect=RuntimeError("quota"))
        mock_model_fallback = MagicMock()
        mock_model_fallback.generate_content_async = AsyncMock(return_value=fake_resp)

        with (
            patch("app.ai.providers.gemini_provider.settings") as mock_settings,
            patch("app.ai.providers.gemini_provider.genai.configure"),
            patch(
                "app.ai.providers.gemini_provider.genai.GenerativeModel",
                side_effect=[mock_model_primary, mock_model_fallback],
            ),
            patch(
                "app.ai.providers.gemini_provider.genai.embed_content_async",
                new=AsyncMock(return_value={"embedding": [0.1] * 1536}),
            ) as mock_embed,
        ):
            mock_settings.gemini_api_key = "test-key"
            mock_settings.ai_api_key = ""
            mock_settings.ai_model = "gemini-3-flash-preview"
            mock_settings.embedding_model = "gemini-embedding-001"
            mock_settings.embedding_dimensions = 1536

            provider = GeminiProvider()
            out = await provider.complete(
                [LLMMessage(role="user", content="Should I wear a mask?")]
            )
            assert out.content == "Wear an N95 mask."
            assert out.model == "gemini-3.1-flash-lite-preview"

            vec = await provider.embed("PM2.5 health effects")
            assert len(vec) == 1536
            mock_embed.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rag_retrieval_hybrid_scoring_and_validators(self):
        svc = RetrievalService()
        assert svc._bm25(["pm25"], []) == []
        assert svc._bm25(["pm25"], ["", ""]) == [0.0, 0.0]

        fake_rows = [
            {
                "id": "1",
                "content": "Avoid outdoor exercise when PM2.5 is high.",
                "cosine_similarity": 0.9,
            },
            {
                "id": "2",
                "content": "PM2.5 fine particles penetrate deep into lungs and cause asthma flares.",
                "cosine_similarity": 0.85,
            },
        ]
        with patch.object(svc, "_vector_search", new=AsyncMock(return_value=fake_rows)):
            ranked = await svc.retrieve(
                query="PM2.5 lungs asthma",
                db=AsyncMock(),
                query_embedding=[0.01] * 1536,
            )
            assert len(ranked) == 2
            assert ranked[0]["id"] == "2"

        cleaned, valid, invalid = CitationValidator.validate_and_clean(
            "Keep windows shut [1] and run HEPA [2] per [9].",
            num_chunks_provided=2,
        )
        assert valid == [1, 2]
        assert invalid == [9]
        assert "[9]" not in cleaned

        audit = NumberValidator.audit_claims(
            "Reduces exposure by 92% reduction.", allowed_percentages=[50.0]
        )
        assert audit["has_ungrounded_numbers"] is True

        router = IntentRouter()
        assert await router.classify("Is HEPA purifier good indoors?") == IntentType.D_INDOOR
        with patch("app.ai.intent_router.get_llm_provider", side_effect=RuntimeError("offline")):
            assert await router.classify("random fallback query") == IntentType.A_REAL_TIME_AQI


class TestExternalConnectorsResilience:
    def test_connector_normalizers_and_firms_config(self):
        firms = FIRMSConnector()
        parsed = firms._parse(
            "latitude,longitude,confidence,acq_date,frp\n"
            "28.61,77.20,high,2026-11-28,15.2\n"
            "bad,row,ignored,now,oops\n"
        )
        assert len(parsed) == 1
        assert parsed[0]["frp"] == 15.2

        aq_rows = OpenAQConnector()._normalize(
            [
                {
                    "locationId": 42,
                    "location": {
                        "name": "Station A",
                        "city": "Delhi",
                        "coordinates": {"latitude": 28.6, "longitude": 77.2},
                    },
                    "datetime": {"utc": "2026-11-28T00:00:00Z"},
                    "measurements": [{"parameter": "pm25", "value": 120.5, "unit": "µg/m³"}],
                }
            ]
        )
        assert aq_rows[0]["pm25"] == 120.5

        meteo_rows = OpenMeteoConnector().normalize_air_quality_forecast(
            {
                "latitude": 28.6,
                "longitude": 77.2,
                "hourly": {"time": ["2026-11-28T00:00"], "pm2_5": [95.0]},
            }
        )
        assert len(meteo_rows) == 1
        assert meteo_rows[0]["pm25"] == 95.0
