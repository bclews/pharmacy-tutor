"""Tests for Step 9: Frontend — Chat interface (backend interactions).

These tests simulate exactly what the ChatPage does — the API calls it makes,
the SSE stream it consumes, the session state it reads — and verify the backend
behaves as the frontend expects.

This file validates the Step 9 acceptance criteria at the API level, using
mocked LLM responses so no real Anthropic key is needed.

Acceptance criteria verified:
- [x] Patient greeting appears as the first message
- [x] Can send messages and receive streamed responses
- [x] Typing indicator shows while response streams (SSE token events)
- [x] Exchange counter updates correctly
- [x] "End Consultation" triggers evaluation and navigates to feedback
- [x] Auto-end at 20 exchanges works
- [x] Input is disabled while waiting for response (400 on ended session)
- [x] Refreshing mid-conversation recovers the session state
"""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Set up temp database before importing app modules
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_path = _tmp.name
_tmp.close()
os.environ["DATABASE_PATH"] = _tmp_path
os.environ["INVITE_CODES"] = "beta1,beta2,beta3"
os.environ["ANTHROPIC_API_KEY"] = "test-key"

from app import database as db  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import limiter  # noqa: E402
from app.scenarios import load_templates  # noqa: E402
from app.sessions import _reset_client  # noqa: E402

TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "templates"

PATIENT_GREETING = (
    "G'day! I was hoping you could help me with a headache "
    "I've been having all day."
)
STREAM_CHUNKS = [
    "Oh ",
    "thanks ",
    "for asking. ",
    "It's been going on ",
    "since this morning.",
]

# Evaluation JSON that matches the PAIN-001-SIMPLE template schema.
SIMPLE_EVALUATION = {
    "essential_questions": [
        {"topic": "Who is it for", "asked": True, "critical": False},
        {"topic": "Symptom characteristics", "asked": True, "critical": False},
        {"topic": "Duration and onset", "asked": False, "critical": False},
        {"topic": "Current medications", "asked": False, "critical": True},
        {"topic": "Medical conditions", "asked": False, "critical": False},
        {"topic": "Allergies", "asked": False, "critical": False},
        {"topic": "Previous treatments tried", "asked": False, "critical": False},
    ],
    "counselling_points": [
        {"topic": "Dose and frequency", "covered": False},
        {"topic": "Maximum daily dose", "covered": False},
        {"topic": "Check other paracetamol products", "covered": False},
        {"topic": "When to seek further advice", "covered": False},
    ],
    "critical_failures": [
        {
            "description": "Recommending without asking about medications",
            "triggered": False,
        },
        {
            "description": "Providing incorrect dosing information",
            "triggered": False,
        },
    ],
    "summary": "The consultation was brief. More history-taking needed.",
}


# ---------------------------------------------------------------------------
# Mock helpers
# ---------------------------------------------------------------------------


class MockTextStream:
    def __init__(self, chunks):
        self._chunks = chunks
        self._index = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._index >= len(self._chunks):
            raise StopAsyncIteration
        chunk = self._chunks[self._index]
        self._index += 1
        return chunk


class MockStream:
    def __init__(self, chunks):
        self.text_stream = MockTextStream(chunks)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


def _make_mock_client(greeting=PATIENT_GREETING, chunks=None):
    """Mock Anthropic client for session creation (greeting) and messaging."""
    mock = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.content = [MagicMock(text=greeting)]
    mock.messages.create = AsyncMock(return_value=mock_resp)
    mock.messages.stream = MagicMock(
        return_value=MockStream(chunks or STREAM_CHUNKS)
    )
    return mock


def _make_eval_client(evaluation=None):
    """Mock Anthropic client for evaluation (returns JSON)."""
    mock = AsyncMock()
    resp = MagicMock()
    resp.content = [MagicMock(text=json.dumps(evaluation or SIMPLE_EVALUATION))]
    mock.messages.create = AsyncMock(return_value=resp)
    return mock


def _parse_sse(body: str) -> list[dict]:
    """Parse an SSE response body into a list of {event, data} dicts."""
    events = []
    event_type = None
    data_str = None
    for line in body.split("\n"):
        if line.startswith("event: "):
            event_type = line[7:]
        elif line.startswith("data: "):
            data_str = line[6:]
        elif line == "" and event_type is not None:
            events.append({
                "event": event_type,
                "data": json.loads(data_str) if data_str else None,
            })
            event_type = None
            data_str = None
    return events


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = tmp.name
    tmp.close()

    original = db.settings.DATABASE_PATH
    db.settings.DATABASE_PATH = tmp_path
    await db.init_db()
    await db.seed_invite_codes()
    load_templates(str(TEMPLATES_DIR))
    limiter.reset()

    yield

    db.settings.DATABASE_PATH = original
    _reset_client()
    try:
        os.unlink(tmp_path)
    except OSError:
        pass


@pytest_asyncio.fixture()
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _auth(client: AsyncClient) -> str:
    resp = await client.post("/api/auth/verify", json={"invite_code": "beta1"})
    return resp.json()["token"]


async def _create_session(client: AsyncClient, token: str) -> dict:
    resp = await client.post(
        "/api/sessions",
        json={"scenario_id": "PAIN-001-SIMPLE"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    return resp.json()


# ---------------------------------------------------------------------------
# Tests: Simulating ChatPage mount — session state recovery
# ---------------------------------------------------------------------------


class TestChatPageMount:
    """Simulate what ChatPage does on mount: GET /api/sessions/:id."""

    async def test_session_state_contains_patient_greeting(self, client):
        """AC: Patient greeting appears as the first message."""
        with patch("app.sessions._get_client", return_value=_make_mock_client()):
            token = await _auth(client)
            session = await _create_session(client, token)

        resp = await client.get(
            f"/api/sessions/{session['session_id']}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        data = resp.json()

        # ChatPage reads data.transcript to populate the message list
        assert len(data["transcript"]) == 1
        assert data["transcript"][0]["role"] == "patient"
        assert data["transcript"][0]["content"] == PATIENT_GREETING
        assert data["status"] == "active"
        assert data["exchange_count"] == 0

    async def test_session_recovery_after_messages(self, client):
        """AC: Refreshing mid-conversation recovers the session state."""
        mock = _make_mock_client()
        with patch("app.sessions._get_client", return_value=mock):
            token = await _auth(client)
            session = await _create_session(client, token)
            sid = session["session_id"]

            # Send a message
            mock.messages.stream = MagicMock(
                return_value=MockStream(["I see, ", "tell me more."])
            )
            await client.post(
                f"/api/sessions/{sid}/message",
                json={"message": "What kind of headache?"},
                headers={"Authorization": f"Bearer {token}"},
            )

        # Simulate ChatPage re-mount: fetch session state
        resp = await client.get(
            f"/api/sessions/{sid}",
            headers={"Authorization": f"Bearer {token}"},
        )
        data = resp.json()

        # Should have greeting + student message + patient response
        assert len(data["transcript"]) == 3
        assert data["transcript"][0]["role"] == "patient"
        assert data["transcript"][1]["role"] == "student"
        assert data["transcript"][1]["content"] == "What kind of headache?"
        assert data["transcript"][2]["role"] == "patient"
        assert data["transcript"][2]["content"] == "I see, tell me more."
        assert data["exchange_count"] == 1

    async def test_completed_session_returns_status(self, client):
        """ChatPage redirects to feedback if session is completed/evaluated."""
        mock = _make_mock_client()
        with patch("app.sessions._get_client", return_value=mock), \
             patch("app.evaluation._get_client", return_value=_make_eval_client()):
            token = await _auth(client)
            session = await _create_session(client, token)
            sid = session["session_id"]

            # End the session (triggers evaluation)
            await client.post(
                f"/api/sessions/{sid}/end",
                headers={"Authorization": f"Bearer {token}"},
            )

        # ChatPage checks status on mount and redirects
        resp = await client.get(
            f"/api/sessions/{sid}",
            headers={"Authorization": f"Bearer {token}"},
        )
        data = resp.json()
        assert data["status"] in ("completed", "evaluated")


# ---------------------------------------------------------------------------
# Tests: Simulating message send — SSE streaming
# ---------------------------------------------------------------------------


class TestChatPageSendMessage:
    """Simulate what ChatPage does on send: POST /api/sessions/:id/message."""

    async def test_sse_stream_has_token_events(self, client):
        """AC: Can send messages and receive streamed responses.
        AC: Typing indicator shows while response streams (SSE token events).
        """
        mock = _make_mock_client()
        with patch("app.sessions._get_client", return_value=mock):
            token = await _auth(client)
            session = await _create_session(client, token)
            sid = session["session_id"]

            # Send message (like ChatPage handleSend)
            mock.messages.stream = MagicMock(
                return_value=MockStream(STREAM_CHUNKS)
            )
            resp = await client.post(
                f"/api/sessions/{sid}/message",
                json={"message": "Hi, how can I help you today?"},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "text/event-stream",
                },
            )

        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")

        events = _parse_sse(resp.text)
        token_events = [e for e in events if e["event"] == "token"]
        done_events = [e for e in events if e["event"] == "done"]

        # One token event per streaming chunk
        assert len(token_events) == len(STREAM_CHUNKS)
        assert len(done_events) == 1

        # Each token event has "text" — ChatPage accumulates these for display
        for i, te in enumerate(token_events):
            assert te["data"]["text"] == STREAM_CHUNKS[i]

        # Done event has complete message + exchange count
        done = done_events[0]["data"]
        assert done["patient_message"] == "".join(STREAM_CHUNKS)
        assert done["exchange_count"] == 1
        assert done["max_exchanges"] == 20
        assert done["session_ended"] is False

    async def test_exchange_counter_increments(self, client):
        """AC: Exchange counter updates correctly."""
        mock = _make_mock_client()
        with patch("app.sessions._get_client", return_value=mock):
            token = await _auth(client)
            session = await _create_session(client, token)
            sid = session["session_id"]

            for i in range(3):
                mock.messages.stream = MagicMock(
                    return_value=MockStream([f"Response {i+1}"])
                )
                resp = await client.post(
                    f"/api/sessions/{sid}/message",
                    json={"message": f"Question {i+1}"},
                    headers={"Authorization": f"Bearer {token}"},
                )
                events = _parse_sse(resp.text)
                done = [e for e in events if e["event"] == "done"][0]
                assert done["data"]["exchange_count"] == i + 1

    async def test_ended_session_rejects_messages(self, client):
        """AC: Input is disabled while waiting for response / after session ends.
        The frontend disables input; the backend enforces with 400.
        """
        mock = _make_mock_client()
        with patch("app.sessions._get_client", return_value=mock), \
             patch("app.evaluation._get_client", return_value=_make_eval_client()):
            token = await _auth(client)
            session = await _create_session(client, token)
            sid = session["session_id"]

            # End the session
            await client.post(
                f"/api/sessions/{sid}/end",
                headers={"Authorization": f"Bearer {token}"},
            )

        # Try to send message to ended session
        resp = await client.post(
            f"/api/sessions/{sid}/message",
            json={"message": "This should fail"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 400
        assert "not active" in resp.json()["detail"]

    async def test_sse_error_event_on_llm_failure(self, client):
        """ChatPage handles SSE error events gracefully (shows error banner)."""
        mock = _make_mock_client()
        with patch("app.sessions._get_client", return_value=mock):
            token = await _auth(client)
            session = await _create_session(client, token)
            sid = session["session_id"]

        # Make streaming fail
        failing_mock = AsyncMock()
        failing_mock.messages.stream = MagicMock(side_effect=Exception("LLM down"))

        with patch("app.sessions._get_client", return_value=failing_mock):
            resp = await client.post(
                f"/api/sessions/{sid}/message",
                json={"message": "Hello"},
                headers={"Authorization": f"Bearer {token}"},
            )

        assert resp.status_code == 200
        events = _parse_sse(resp.text)
        error_events = [e for e in events if e["event"] == "error"]
        assert len(error_events) == 1
        assert "error" in error_events[0]["data"]


# ---------------------------------------------------------------------------
# Tests: End consultation flow
# ---------------------------------------------------------------------------


class TestChatPageEndConsultation:
    """Simulate what ChatPage does when 'End Consultation' is clicked."""

    async def test_end_triggers_evaluation(self, client):
        """AC: 'End Consultation' triggers evaluation and navigates to feedback."""
        mock = _make_mock_client()
        with patch("app.sessions._get_client", return_value=mock), \
             patch("app.evaluation._get_client", return_value=_make_eval_client()):
            token = await _auth(client)
            session = await _create_session(client, token)
            sid = session["session_id"]

            # End consultation (ChatPage calls POST /api/sessions/:id/end)
            resp = await client.post(
                f"/api/sessions/{sid}/end",
                headers={"Authorization": f"Bearer {token}"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "evaluated"

        # ChatPage navigates to /feedback/:id — feedback should be available
        feedback_resp = await client.get(
            f"/api/sessions/{sid}/feedback",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert feedback_resp.status_code == 200
        feedback = feedback_resp.json()
        assert "essential_questions" in feedback
        assert "counselling_points" in feedback
        assert "critical_failures" in feedback
        assert "summary" in feedback
        assert "correct_recommendation" in feedback


# ---------------------------------------------------------------------------
# Tests: Auto-end at 20 exchanges
# ---------------------------------------------------------------------------


class TestChatPageAutoEnd:
    """AC: Auto-end at 20 exchanges works."""

    async def test_session_auto_ends_at_max_exchanges(self, client):
        """After 20 messages, done event has session_ended=True."""
        mock = _make_mock_client()
        with patch("app.sessions._get_client", return_value=mock):
            token = await _auth(client)
            session = await _create_session(client, token)
            sid = session["session_id"]

            for i in range(20):
                mock.messages.stream = MagicMock(
                    return_value=MockStream([f"Reply {i+1}"])
                )
                limiter.reset()  # Avoid rate limit during rapid test sends
                resp = await client.post(
                    f"/api/sessions/{sid}/message",
                    json={"message": f"Msg {i+1}"},
                    headers={"Authorization": f"Bearer {token}"},
                )
                events = _parse_sse(resp.text)
                done = [e for e in events if e["event"] == "done"][0]

                if i < 19:
                    assert done["data"]["session_ended"] is False
                else:
                    # 20th exchange — auto-end
                    assert done["data"]["session_ended"] is True
                    assert done["data"]["exchange_count"] == 20

            # 21st message should be rejected
            limiter.reset()
            resp = await client.post(
                f"/api/sessions/{sid}/message",
                json={"message": "Should fail"},
                headers={"Authorization": f"Bearer {token}"},
            )
            assert resp.status_code == 400
