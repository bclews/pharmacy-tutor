"""Tests for the database data access layer.

All tests use an in-memory SQLite database via a temporary file
(aiosqlite doesn't support shared in-memory databases across connections,
so we use a temp file that is cleaned up after each test).
"""

import json
import os
import tempfile
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio

# Override settings before importing database module
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_path = _tmp.name
_tmp.close()
os.environ["DATABASE_PATH"] = _tmp_path
os.environ["INVITE_CODES"] = "beta1,beta2,beta3"

from app import database as db  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def setup_and_teardown():
    """Reset the database before each test."""
    # Use a fresh temp file for each test
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = tmp.name
    tmp.close()

    # Patch the settings to point to the new temp file
    original_path = db.settings.DATABASE_PATH
    db.settings.DATABASE_PATH = tmp_path

    await db.init_db()

    yield

    db.settings.DATABASE_PATH = original_path
    # Clean up temp file
    try:
        os.unlink(tmp_path)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Table creation tests
# ---------------------------------------------------------------------------


class TestInitDb:
    async def test_tables_are_created(self):
        """All four tables should exist after init_db."""
        conn = await db.get_db()
        try:
            cursor = await conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
            rows = await cursor.fetchall()
            table_names = sorted(row[0] for row in rows)
            assert "flags" in table_names
            assert "invite_codes" in table_names
            assert "sessions" in table_names
            assert "tokens" in table_names
        finally:
            await conn.close()

    async def test_init_db_is_idempotent(self):
        """Calling init_db again should not fail or duplicate tables."""
        await db.init_db()
        conn = await db.get_db()
        try:
            cursor = await conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='sessions'"
            )
            row = await cursor.fetchone()
            assert row[0] == 1
        finally:
            await conn.close()


# ---------------------------------------------------------------------------
# Invite code seeding tests
# ---------------------------------------------------------------------------


class TestSeedInviteCodes:
    async def test_seeds_codes_on_first_run(self):
        """Invite codes should be seeded from env var when table is empty."""
        original_codes = db.settings.INVITE_CODES
        db.settings.INVITE_CODES = "alpha,bravo,charlie"
        try:
            await db.seed_invite_codes()

            conn = await db.get_db()
            try:
                cursor = await conn.execute("SELECT code FROM invite_codes ORDER BY code")
                rows = await cursor.fetchall()
                codes = [row[0] for row in rows]
                assert codes == ["alpha", "bravo", "charlie"]
            finally:
                await conn.close()
        finally:
            db.settings.INVITE_CODES = original_codes

    async def test_does_not_seed_on_subsequent_runs(self):
        """If invite_codes table already has rows, seeding should be skipped."""
        original_codes = db.settings.INVITE_CODES
        db.settings.INVITE_CODES = "first"
        try:
            await db.seed_invite_codes()

            # Change the env var and seed again
            db.settings.INVITE_CODES = "second"
            await db.seed_invite_codes()

            conn = await db.get_db()
            try:
                cursor = await conn.execute("SELECT code FROM invite_codes")
                rows = await cursor.fetchall()
                codes = [row[0] for row in rows]
                assert codes == ["first"]
                assert "second" not in codes
            finally:
                await conn.close()
        finally:
            db.settings.INVITE_CODES = original_codes

    async def test_skips_seeding_when_no_env_var(self):
        """If INVITE_CODES is empty, seeding does nothing."""
        original_codes = db.settings.INVITE_CODES
        db.settings.INVITE_CODES = ""
        try:
            await db.seed_invite_codes()

            conn = await db.get_db()
            try:
                cursor = await conn.execute("SELECT COUNT(*) FROM invite_codes")
                row = await cursor.fetchone()
                assert row[0] == 0
            finally:
                await conn.close()
        finally:
            db.settings.INVITE_CODES = original_codes

    async def test_handles_whitespace_in_codes(self):
        """Whitespace around codes should be stripped."""
        original_codes = db.settings.INVITE_CODES
        db.settings.INVITE_CODES = " x1 , x2 , x3 "
        try:
            await db.seed_invite_codes()

            conn = await db.get_db()
            try:
                cursor = await conn.execute("SELECT code FROM invite_codes ORDER BY code")
                rows = await cursor.fetchall()
                codes = [row[0] for row in rows]
                assert codes == ["x1", "x2", "x3"]
            finally:
                await conn.close()
        finally:
            db.settings.INVITE_CODES = original_codes


# ---------------------------------------------------------------------------
# Session tests
# ---------------------------------------------------------------------------


async def _create_token_for_test() -> str:
    """Helper to insert a token so foreign key constraints pass."""
    expires = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
    token = await db.create_token("test-token-id", "beta1", expires)
    return token["id"]


class TestSessions:
    async def test_create_session(self):
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-001", "persona-1", token_id)

        assert session["scenario_id"] == "PAIN-001"
        assert session["persona_id"] == "persona-1"
        assert session["token_id"] == token_id
        assert session["status"] == "active"
        assert session["transcript"] == []
        assert session["evaluation"] is None
        assert session["completed_at"] is None
        assert session["id"] is not None
        assert session["created_at"] is not None

    async def test_get_session(self):
        token_id = await _create_token_for_test()
        created = await db.create_session("PAIN-001", "persona-1", token_id)

        fetched = await db.get_session(created["id"])
        assert fetched is not None
        assert fetched["id"] == created["id"]
        assert fetched["scenario_id"] == "PAIN-001"
        assert fetched["status"] == "active"
        assert fetched["transcript"] == []

    async def test_get_session_not_found(self):
        result = await db.get_session("nonexistent-id")
        assert result is None

    async def test_update_session_transcript(self):
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-001", "persona-1", token_id)

        transcript = [
            {"role": "patient", "content": "Hello!", "timestamp": "2025-01-01T00:00:00Z"},
            {"role": "student", "content": "Hi there", "timestamp": "2025-01-01T00:00:05Z"},
        ]
        await db.update_session_transcript(session["id"], transcript)

        fetched = await db.get_session(session["id"])
        assert fetched["transcript"] == transcript
        assert len(fetched["transcript"]) == 2

    async def test_end_session(self):
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-001", "persona-1", token_id)

        await db.end_session(session["id"])

        fetched = await db.get_session(session["id"])
        assert fetched["status"] == "completed"
        assert fetched["completed_at"] is not None

    async def test_set_evaluation(self):
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-001", "persona-1", token_id)
        await db.end_session(session["id"])

        evaluation = {
            "essential_questions": [
                {"topic": "Current medications", "asked": True, "critical": True}
            ],
            "counselling_points": [
                {"topic": "Dosage", "covered": True}
            ],
            "critical_failures": [],
            "summary": "Good job.",
        }
        await db.set_evaluation(session["id"], evaluation)

        fetched = await db.get_session(session["id"])
        assert fetched["status"] == "evaluated"
        assert fetched["evaluation"] == evaluation

    async def test_session_lifecycle(self):
        """Test the full lifecycle: active -> completed -> evaluated."""
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-002", "persona-2", token_id)
        assert (await db.get_session(session["id"]))["status"] == "active"

        transcript = [
            {"role": "patient", "content": "I have a headache.", "timestamp": "t1"},
        ]
        await db.update_session_transcript(session["id"], transcript)
        assert len((await db.get_session(session["id"]))["transcript"]) == 1

        await db.end_session(session["id"])
        assert (await db.get_session(session["id"]))["status"] == "completed"

        await db.set_evaluation(session["id"], {"summary": "ok"})
        fetched = await db.get_session(session["id"])
        assert fetched["status"] == "evaluated"
        assert fetched["evaluation"]["summary"] == "ok"


# ---------------------------------------------------------------------------
# Token tests
# ---------------------------------------------------------------------------


class TestTokens:
    async def test_create_token(self):
        expires = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
        token = await db.create_token("tok-abc", "beta1", expires)

        assert token["id"] == "tok-abc"
        assert token["invite_code"] == "beta1"
        assert token["expires_at"] == expires
        assert token["created_at"] is not None

    async def test_get_token(self):
        expires = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
        await db.create_token("tok-get", "beta1", expires)

        fetched = await db.get_token("tok-get")
        assert fetched is not None
        assert fetched["id"] == "tok-get"
        assert fetched["invite_code"] == "beta1"

    async def test_get_token_not_found(self):
        result = await db.get_token("nonexistent")
        assert result is None

    async def test_delete_expired_tokens(self):
        # Create an expired token
        past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        await db.create_token("tok-expired", "beta1", past)

        # Create a valid token
        future = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
        await db.create_token("tok-valid", "beta2", future)

        deleted = await db.delete_expired_tokens()
        assert deleted == 1

        assert await db.get_token("tok-expired") is None
        assert await db.get_token("tok-valid") is not None

    async def test_delete_expired_tokens_none_expired(self):
        future = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
        await db.create_token("tok-fresh", "beta1", future)

        deleted = await db.delete_expired_tokens()
        assert deleted == 0
        assert await db.get_token("tok-fresh") is not None


# ---------------------------------------------------------------------------
# Invite code verification tests
# ---------------------------------------------------------------------------


class TestVerifyInviteCode:
    async def test_valid_code(self):
        original_codes = db.settings.INVITE_CODES
        db.settings.INVITE_CODES = "testcode"
        try:
            await db.seed_invite_codes()
            result = await db.verify_invite_code("testcode")
            assert result is True
        finally:
            db.settings.INVITE_CODES = original_codes

    async def test_invalid_code(self):
        result = await db.verify_invite_code("nonexistent")
        assert result is False

    async def test_inactive_code(self):
        """A deactivated code should fail verification."""
        original_codes = db.settings.INVITE_CODES
        db.settings.INVITE_CODES = "deactivated"
        try:
            await db.seed_invite_codes()

            # Deactivate it manually
            conn = await db.get_db()
            try:
                await conn.execute(
                    "UPDATE invite_codes SET active = 0 WHERE code = ?",
                    ("deactivated",),
                )
                await conn.commit()
            finally:
                await conn.close()

            result = await db.verify_invite_code("deactivated")
            assert result is False
        finally:
            db.settings.INVITE_CODES = original_codes


# ---------------------------------------------------------------------------
# Flag tests
# ---------------------------------------------------------------------------


class TestFlags:
    async def test_create_flag_with_comment(self):
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-001", "persona-1", token_id)

        flag = await db.create_flag(session["id"], 0, "This was inaccurate")
        assert flag["session_id"] == session["id"]
        assert flag["message_index"] == 0
        assert flag["comment"] == "This was inaccurate"
        assert flag["id"] is not None
        assert flag["created_at"] is not None

    async def test_create_flag_without_comment(self):
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-001", "persona-1", token_id)

        flag = await db.create_flag(session["id"], 2)
        assert flag["comment"] is None
        assert flag["message_index"] == 2

    async def test_get_flags_for_session(self):
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-001", "persona-1", token_id)

        await db.create_flag(session["id"], 0, "first")
        await db.create_flag(session["id"], 1, "second")
        await db.create_flag(session["id"], 3, "third")

        flags = await db.get_flags_for_session(session["id"])
        assert len(flags) == 3
        assert flags[0]["comment"] == "first"
        assert flags[1]["comment"] == "second"
        assert flags[2]["comment"] == "third"

    async def test_get_flags_for_session_empty(self):
        flags = await db.get_flags_for_session("no-such-session")
        assert flags == []

    async def test_count_flags_for_session(self):
        token_id = await _create_token_for_test()
        session = await db.create_session("PAIN-001", "persona-1", token_id)

        assert await db.count_flags_for_session(session["id"]) == 0

        await db.create_flag(session["id"], 0)
        assert await db.count_flags_for_session(session["id"]) == 1

        await db.create_flag(session["id"], 1)
        await db.create_flag(session["id"], 2)
        assert await db.count_flags_for_session(session["id"]) == 3

    async def test_flags_isolated_between_sessions(self):
        """Flags from one session should not appear in another."""
        token_id = await _create_token_for_test()
        s1 = await db.create_session("PAIN-001", "persona-1", token_id)
        s2 = await db.create_session("PAIN-002", "persona-2", token_id)

        await db.create_flag(s1["id"], 0, "flag for s1")
        await db.create_flag(s2["id"], 0, "flag for s2")

        assert await db.count_flags_for_session(s1["id"]) == 1
        assert await db.count_flags_for_session(s2["id"]) == 1

        flags_s1 = await db.get_flags_for_session(s1["id"])
        assert flags_s1[0]["comment"] == "flag for s1"


# ---------------------------------------------------------------------------
# Parameterized query verification
# ---------------------------------------------------------------------------


class TestParameterizedQueries:
    """Verify that SQL injection via parameters is not possible."""

    async def test_sql_injection_in_invite_code(self):
        """A malicious invite code should not cause SQL injection."""
        result = await db.verify_invite_code("'; DROP TABLE invite_codes; --")
        assert result is False

        # Table should still exist
        conn = await db.get_db()
        try:
            cursor = await conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='invite_codes'"
            )
            row = await cursor.fetchone()
            assert row[0] == 1
        finally:
            await conn.close()

    async def test_sql_injection_in_session_id(self):
        """A malicious session ID should return None, not cause errors."""
        result = await db.get_session("'; DROP TABLE sessions; --")
        assert result is None
