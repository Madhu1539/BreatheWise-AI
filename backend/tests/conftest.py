"""Global pytest configuration and fixtures for BreatheWise AI backend."""

from __future__ import annotations

import sys
from pathlib import Path

# Clean sys.path: remove any external project paths (e.g. Smart Stadiums) and place breathewise backend at index 0
sys.path = [p for p in sys.path if "Smart Stadiums" not in p]
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import pytest  # noqa: E402

from app.security.rate_limiter import limiter  # noqa: E402

# Disable slowapi rate limiter across test sessions to prevent 429 errors
limiter.enabled = False


@pytest.fixture(autouse=True, scope="session")
def disable_rate_limits():
    """Ensure limiter stays disabled throughout testing."""
    limiter.enabled = False
    yield
    limiter.enabled = True
