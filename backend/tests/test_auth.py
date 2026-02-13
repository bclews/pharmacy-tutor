"""Tests for Step 3: Auth flow.

Acceptance criteria:
- Valid invite code returns a token
- Invalid invite code returns 401 (same message for wrong vs non-existent)
- Token works as Bearer auth for subsequent requests
- Expired token returns 401
- Missing/malformed Authorization header returns 401
- Rate limiting works (6th request in a minute returns 429)
- Invite code input > 50 chars or with special characters returns 400
"""

import os
import tempfile
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

# Set up temp database before importing app modules
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_path = _tmp.name
_tmp.close()
os.environ["DATABASE_PATH"] = _tmp_path
os.environ["INVITE_CODES"] = "beta1,beta2,beta3"
os.environ["ANTHROPIC_API_KEY"] = "test-key"

from app import database as db  # noqa: E402
from app.dependencies import require_auth  # noqa: E402
from app.rate_limit import limiter  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    """Reset the database and seed invite codes before each test."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = tmp.name
    tmp.close()

    original_path = db.settings.DATABASE_PATH
    db.settings.DATABASE_PATH = tmp_path

    await db.init_db()
    await db.seed_invite_codes()

    yield

    db.settings.DATABASE_PATH = original_path
    try:
        os.unlink(tmp_path)
    except OSError:
        pass


@pytest.fixture()
def client():
    """Create a fresh test client with rate limiter reset."""
    limiter.reset()
    from app.main import app
    return TestClient(app, raise_server_exceptions=False)


# --- Valid invite code returns a token ---


def test_valid_invite_code_returns_token(client):
    resp = client.post("/api/auth/verify", json={"invite_code": "beta1"})
    assert resp.status_code == 200
    data = resp.json()
    assert "token" in data
    assert "expires_at" in data
    assert len(data["token"]) == 64  # 256-bit hex = 64 hex chars


def test_valid_invite_code_different_codes(client):
    """All seeded codes should work."""
    for code in ["beta1", "beta2", "beta3"]:
        resp = client.post("/api/auth/verify", json={"invite_code": code})
        assert resp.status_code == 200
        assert "token" in resp.json()


# --- Invalid invite code returns 401 ---


def test_invalid_invite_code_returns_401(client):
    resp = client.post("/api/auth/verify", json={"invite_code": "wrongcode"})
    assert resp.status_code == 401


def test_nonexistent_code_same_error_as_wrong_code(client):
    """Wrong code and non-existent code should give the same error message."""
    resp1 = client.post("/api/auth/verify", json={"invite_code": "wrongcode"})
    resp2 = client.post("/api/auth/verify", json={"invite_code": "doesnotexist"})
    assert resp1.status_code == resp2.status_code == 401
    assert resp1.json()["detail"] == resp2.json()["detail"]


# --- Token works as Bearer auth ---


async def test_token_works_for_protected_endpoint(client):
    """A valid token should be stored and retrievable."""
    resp = client.post("/api/auth/verify", json={"invite_code": "beta1"})
    token = resp.json()["token"]

    token_data = await db.get_token(token)
    assert token_data is not None
    assert token_data["invite_code"] == "beta1"


async def test_require_auth_dependency_accepts_valid_token(client):
    """Auth dependency should accept a valid token."""
    resp = client.post("/api/auth/verify", json={"invite_code": "beta1"})
    token = resp.json()["token"]

    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    result = await require_auth(creds)
    assert result["invite_code"] == "beta1"


# --- Expired token returns 401 ---


async def test_expired_token_not_accepted(client):
    """An expired token should be rejected by the auth dependency."""
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    await db.create_token("expired-tok", "beta1", past)

    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="expired-tok")
    with pytest.raises(HTTPException) as exc_info:
        await require_auth(creds)
    assert exc_info.value.status_code == 401


# --- Missing/malformed Authorization header returns 401 ---


async def test_missing_auth_header_rejected():
    """Auth dependency should reject missing credentials."""
    with pytest.raises(HTTPException) as exc_info:
        await require_auth(None)
    assert exc_info.value.status_code == 401


async def test_invalid_token_rejected():
    """Auth dependency should reject tokens that don't exist."""
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="nonexistent-token")
    with pytest.raises(HTTPException) as exc_info:
        await require_auth(creds)
    assert exc_info.value.status_code == 401


# --- Rate limiting (6th request returns 429) ---


def test_rate_limit_on_verify_endpoint(client):
    """6th request within a minute should return 429."""
    for i in range(5):
        resp = client.post("/api/auth/verify", json={"invite_code": "beta1"})
        assert resp.status_code == 200, f"Request {i+1} failed unexpectedly"

    resp = client.post("/api/auth/verify", json={"invite_code": "beta1"})
    assert resp.status_code == 429


# --- Input validation ---


def test_invite_code_too_long_returns_400(client):
    """Invite code > 50 chars should be rejected with 400."""
    resp = client.post("/api/auth/verify", json={"invite_code": "a" * 51})
    assert resp.status_code == 400


def test_invite_code_special_chars_returns_400(client):
    """Invite code with special characters should be rejected with 400."""
    for code in ["beta-1", "beta_1", "beta 1", "beta!1", "beta@1", "'; DROP TABLE--"]:
        resp = client.post("/api/auth/verify", json={"invite_code": code})
        assert resp.status_code == 400, f"Code '{code}' was not rejected"


def test_invite_code_empty_returns_400(client):
    """Empty invite code should be rejected with 400."""
    resp = client.post("/api/auth/verify", json={"invite_code": ""})
    assert resp.status_code == 400


def test_invite_code_exactly_50_chars_allowed(client):
    """50-char alphanumeric code should pass validation (but will be wrong code -> 401)."""
    resp = client.post("/api/auth/verify", json={"invite_code": "a" * 50})
    assert resp.status_code == 401


# --- Invite code seeding ---


async def test_invite_codes_seeded_on_startup():
    """Invite codes from env var should be in the database."""
    assert await db.verify_invite_code("beta1") is True
    assert await db.verify_invite_code("beta2") is True
    assert await db.verify_invite_code("beta3") is True


async def test_seed_does_not_duplicate():
    """Calling seed again should not add duplicates."""
    await db.seed_invite_codes()

    conn = await db.get_db()
    try:
        cursor = await conn.execute("SELECT COUNT(*) FROM invite_codes")
        row = await cursor.fetchone()
        assert row[0] == 3
    finally:
        await conn.close()


# --- Token cleanup ---


async def test_delete_expired_tokens():
    """Expired tokens should be cleaned up."""
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    await db.create_token("cleanup-tok", "beta1", past)

    deleted = await db.delete_expired_tokens()
    assert deleted >= 1

    assert await db.get_token("cleanup-tok") is None


# --- Health endpoint remains unprotected ---


def test_health_endpoint_no_auth_required(client):
    """Health check should work without any auth."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
