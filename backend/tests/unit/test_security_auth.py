"""Unit tests for Auth, Password validation, and JWT Token security."""
from __future__ import annotations
import uuid
import pytest
from pydantic import ValidationError
from app.schemas.auth import RegisterRequest, LoginRequest
from app.security.auth import (
    hash_password,
    verify_password,
    create_access_token,
    verify_access_token,
    revoke_access_token,
    create_refresh_token,
    _hash_rt,
)
from app.config.settings import Settings
from fastapi import HTTPException

class TestPasswordHashing:
    def test_hash_and_verify_correct_password(self):
        pw = "StrongPass123!"
        hashed = hash_password(pw)
        assert hashed != pw
        assert verify_password(pw, hashed) is True

    def test_verify_incorrect_password(self):
        pw = "StrongPass123!"
        hashed = hash_password(pw)
        assert verify_password("WrongPassword!", hashed) is False

class TestPasswordSchemaValidation:
    def test_valid_registration_password(self):
        req = RegisterRequest(
            email="user@example.com",
            password="SecurePassword123!",
            name="Valid User",
        )
        assert req.password == "SecurePassword123!"
        assert req.name == "Valid User"

    def test_password_missing_uppercase(self):
        with pytest.raises(ValidationError) as exc:
            RegisterRequest(
                email="user@example.com",
                password="lowercase123!",
                name="User",
            )
        assert "uppercase" in str(exc.value)

    def test_password_missing_digit(self):
        with pytest.raises(ValidationError) as exc:
            RegisterRequest(
                email="user@example.com",
                password="NoDigitsAtAll!",
                name="User",
            )
        assert "number" in str(exc.value)

    def test_password_too_short(self):
        with pytest.raises(ValidationError) as exc:
            RegisterRequest(
                email="user@example.com",
                password="Aa1!",
                name="User",
            )
        assert "String should have at least 8 characters" in str(exc.value)

    def test_name_and_full_name_resolution(self):
        req1 = RegisterRequest(email="u1@e.com", password="Pass1234", full_name="John Doe")
        assert req1.name == "John Doe"

        req2 = RegisterRequest(email="u2@e.com", password="Pass1234", name="Jane Doe")
        assert req2.full_name == "Jane Doe"

class TestJWTTokenSecurity:
    def test_create_and_verify_access_token(self):
        user_id = uuid.uuid4()
        token, exp = create_access_token(user_id)
        assert isinstance(token, str)
        payload = verify_access_token(token)
        assert payload["sub"] == str(user_id)
        assert payload.get("type") == "access"
        assert "exp" in payload

    def test_refresh_token_hashing(self):
        rt, exp = create_refresh_token(uuid.uuid4())
        assert len(rt) > 20
        h1 = _hash_rt(rt)
        h2 = _hash_rt(rt)
        assert h1 == h2
        assert len(h1) == 64  # SHA-256 hex digest

    @pytest.mark.asyncio
    async def test_revoked_access_token_rejected(self):
        user_id = uuid.uuid4()
        token, _ = create_access_token(user_id)
        assert verify_access_token(token)["sub"] == str(user_id)
        await revoke_access_token(token)
        with pytest.raises(HTTPException) as exc:
            verify_access_token(token)
        assert exc.value.status_code == 401

    def test_production_rejects_default_secrets(self):
        with pytest.raises(ValidationError):
            Settings(environment="production")
