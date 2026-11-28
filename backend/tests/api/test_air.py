"""API Tests for Air Quality endpoints (/api/v1/air)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.models.user import User
from app.security.auth import create_access_token, get_current_user

TEST_USER_ID = uuid.uuid4()
MOCK_USER = User(
    id=TEST_USER_ID,
    email="tester@breathewise.app",
    name="Test User",
    auth_provider="email",
    preferred_language="en",
    created_at=datetime.now(timezone.utc),
    updated_at=datetime.now(timezone.utc),
)


@pytest.fixture(scope="module")
def auth_headers():
    token, _ = create_access_token(TEST_USER_ID)
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture(scope="module")
async def client():
    app.dependency_overrides[get_current_user] = lambda: MOCK_USER
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_stage_info_stages(client: AsyncClient, auth_headers: dict):
    """Verify CPCB NAQI stages 1 through 6 map accurately."""
    stages_to_test = [
        (30, 1, "Good"),
        (80, 2, "Satisfactory"),
        (150, 3, "Moderate"),
        (250, 4, "Poor"),
        (350, 5, "Very Poor"),
        (450, 6, "Severe"),
    ]
    for naqi, expected_stage, expected_label in stages_to_test:
        res = await client.get(f"/api/v1/air/stage?naqi={naqi}", headers=auth_headers)
        assert res.status_code == 200
        data = res.json()
        assert data["stage"] == expected_stage
        assert data["label"] == expected_label
        assert "health_advice" in data
        assert "mask_recommendation" in data
        assert "outdoor_activity" in data


@pytest.mark.asyncio
async def test_stage_info_validation(client: AsyncClient, auth_headers: dict):
    """Verify validation boundaries for NAQI parameter."""
    res = await client.get("/api/v1/air/stage?naqi=-5", headers=auth_headers)
    assert res.status_code == 422

    res = await client.get("/api/v1/air/stage?naqi=1000", headers=auth_headers)
    assert res.status_code == 422

    res = await client.get("/api/v1/air/stage", headers=auth_headers)
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_current_aqi_coordinate_validation(client: AsyncClient, auth_headers: dict):
    """Verify coordinate bounding validation for /air/current."""
    res = await client.get("/api/v1/air/current", headers=auth_headers)
    assert res.status_code == 422

    res = await client.get("/api/v1/air/current?lat=95.0&lon=77.0", headers=auth_headers)
    assert res.status_code == 422

    res = await client.get("/api/v1/air/current?lat=28.0&lon=185.0", headers=auth_headers)
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_nearby_stations_validation(client: AsyncClient, auth_headers: dict):
    """Verify radius and limit parameter bounds for /air/stations/nearby."""
    res = await client.get("/api/v1/air/stations/nearby?lat=28.6&lon=77.2&radius_km=150", headers=auth_headers)
    assert res.status_code == 422

    res = await client.get("/api/v1/air/stations/nearby?lat=28.6&lon=77.2&limit=100", headers=auth_headers)
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_security_headers_present(client: AsyncClient):
    """Verify that every response carries mandatory security headers."""
    res = await client.get("/health")
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
