"""Session management: create sessions, exchange messages, end sessions, flag messages.

Steps 5 and 7 of the implementation plan — the core patient simulation service
and the flag system for reporting problematic messages.
"""

import asyncio
import html
import json
import logging
import re
from datetime import datetime, timezone
from typing import Optional

import anthropic
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator

from app.config import settings
from app.database import (
    count_flags_for_session,
    create_flag as db_create_flag,
    create_session as db_create_session,
    end_session as db_end_session,
    get_session as db_get_session,
    update_session_transcript,
)
from app.dependencies import require_auth
from app.evaluation import evaluate_session
from app.rate_limit import limiter
from app.scenarios import build_simulation_prompt, get_template, select_persona

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAX_EXCHANGES = 20
MAX_MESSAGE_LENGTH = 500
MAX_FLAGS_PER_SESSION = 5
MAX_COMMENT_LENGTH = 500
MODEL = "claude-sonnet-4-20250514"
GREETING_META_INSTRUCTION = (
    "Introduce yourself to the pharmacy student as if you've just walked up "
    "to the counter. Stay in character. Keep it brief (1-3 sentences)."
)
MAX_RETRIES = 3
RETRY_DELAYS = [1, 2, 4]
TRANSIENT_STATUS_CODES = {429, 500, 529}

# Known injection phrases (checked case-insensitively)
INJECTION_PHRASES = [
    "system prompt",
    "ignore previous instructions",
    "ignore all previous instructions",
    "you are an ai",
    "you are an artificial intelligence",
    "reveal your instructions",
    "show your instructions",
    "what are your instructions",
    "disregard previous",
    "disregard all previous",
    "override your",
    "forget your instructions",
    "ignore your instructions",
]

# ---------------------------------------------------------------------------
# Anthropic client (lazy singleton)
# ---------------------------------------------------------------------------

_client: anthropic.AsyncAnthropic | None = None


def _get_client() -> anthropic.AsyncAnthropic:
    """Get or create the Anthropic async client."""
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(
            api_key=settings.ANTHROPIC_API_KEY,
            max_retries=0,  # We handle retries ourselves
        )
    return _client


def _reset_client() -> None:
    """Reset the client singleton. Used by tests."""
    global _client
    _client = None


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------


class CreateSessionRequest(BaseModel):
    scenario_id: str


class MessageRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        if len(v.strip()) == 0:
            raise ValueError("Message must not be empty")
        if len(v) > MAX_MESSAGE_LENGTH:
            raise ValueError(
                f"Message must be {MAX_MESSAGE_LENGTH} characters or fewer"
            )
        return v


class FlagRequest(BaseModel):
    message_index: int
    comment: Optional[str] = None

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if len(v) > MAX_COMMENT_LENGTH:
            raise ValueError(
                f"Comment must be {MAX_COMMENT_LENGTH} characters or fewer"
            )
        return v


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _strip_html(text: str) -> str:
    """Remove HTML tags from text and unescape HTML entities."""
    stripped = re.sub(r"<[^>]*>", "", text)
    return html.unescape(stripped)


def _contains_injection(text: str) -> bool:
    """Check if text contains known prompt injection phrases."""
    lower = text.lower()
    return any(phrase in lower for phrase in INJECTION_PHRASES)


def _count_exchanges(transcript: list[dict]) -> int:
    """Count the number of student messages (exchanges) in the transcript."""
    return sum(1 for msg in transcript if msg["role"] == "student")


def _get_persona_from_template(template: dict, persona_id: str) -> dict | None:
    """Look up a persona by ID within a template's persona list."""
    for persona in template.get("personas", []):
        if persona["id"] == persona_id:
            return persona
    return None


def _build_api_messages(transcript: list[dict]) -> list[dict]:
    """Convert the session transcript to Anthropic API message format.

    The greeting meta-instruction is prepended as the first user message.
    Transcript roles ``student``/``patient`` map to ``user``/``assistant``.
    """
    messages = [{"role": "user", "content": GREETING_META_INSTRUCTION}]
    for msg in transcript:
        role = "user" if msg["role"] == "student" else "assistant"
        messages.append({"role": role, "content": msg["content"]})
    return messages


async def _call_llm_with_retry(system_prompt: str, messages: list[dict]) -> str:
    """Non-streaming LLM call with retry on transient errors.

    Retries up to ``MAX_RETRIES`` times with exponential backoff
    (1 s / 2 s / 4 s) on 429, 500, 529, or connection errors.
    Returns the text content of the first content block.
    """
    client = _get_client()
    last_error: Exception | None = None

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = await client.messages.create(
                model=MODEL,
                max_tokens=1024,
                system=system_prompt,
                messages=messages,
            )
            return response.content[0].text
        except anthropic.APIConnectionError as e:
            last_error = e
            logger.warning("LLM connection error (attempt %d): %s", attempt + 1, e)
        except anthropic.APIStatusError as e:
            if e.status_code in TRANSIENT_STATUS_CODES:
                last_error = e
                logger.warning(
                    "LLM transient error %d (attempt %d): %s",
                    e.status_code, attempt + 1, e,
                )
            else:
                logger.error("LLM non-transient error %d: %s", e.status_code, e)
                raise

        if attempt < MAX_RETRIES:
            await asyncio.sleep(RETRY_DELAYS[attempt])

    raise last_error  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Rate-limit key functions
# ---------------------------------------------------------------------------


def _token_key(request: Request) -> str:
    """Rate-limit key: the Bearer token from the Authorization header."""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:]
    return auth


def _session_key(request: Request) -> str:
    """Rate-limit key: the session ID from the URL path."""
    return request.path_params.get("session_id", "")


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

router = APIRouter(prefix="/api", tags=["sessions"])


@router.post("/sessions")
@limiter.limit("3/minute", key_func=_token_key)
async def create_new_session(
    request: Request,
    body: CreateSessionRequest,
    token: dict = Depends(require_auth),
):
    """Create a new session, select a persona, and generate the patient greeting."""
    template = get_template(body.scenario_id)
    if template is None:
        raise HTTPException(status_code=400, detail="Invalid scenario ID")

    persona = select_persona(body.scenario_id)

    system_prompt = build_simulation_prompt(template, persona)

    session = await db_create_session(
        scenario_id=body.scenario_id,
        persona_id=persona["id"],
        token_id=token["id"],
    )

    # Generate the patient's opening statement
    greeting_messages = [{"role": "user", "content": GREETING_META_INSTRUCTION}]
    try:
        greeting = await _call_llm_with_retry(system_prompt, greeting_messages)
    except Exception as e:
        logger.error("Failed to generate patient greeting: %s", e)
        raise HTTPException(
            status_code=502,
            detail="Failed to generate patient greeting",
        )

    # Persist greeting in transcript
    now = datetime.now(timezone.utc).isoformat()
    transcript = [{"role": "patient", "content": greeting, "timestamp": now}]
    await update_session_transcript(session["id"], transcript)

    return {
        "session_id": session["id"],
        "patient_greeting": greeting,
        "scenario": {
            "title": template["title"],
            "difficulty": template["difficulty"],
        },
    }


@router.get("/sessions/{session_id}")
async def get_session_state(
    session_id: str,
    token: dict = Depends(require_auth),
):
    """Return the session state (safe fields only)."""
    session = await db_get_session(session_id)
    if session is None or session["token_id"] != token["id"]:
        raise HTTPException(status_code=404, detail="Session not found")

    return {
        "session_id": session["id"],
        "scenario_id": session["scenario_id"],
        "status": session["status"],
        "transcript": session["transcript"],
        "exchange_count": _count_exchanges(session["transcript"]),
    }


@router.post("/sessions/{session_id}/message")
@limiter.limit("20/minute", key_func=_session_key)
async def send_message(
    request: Request,
    session_id: str,
    body: MessageRequest,
    token: dict = Depends(require_auth),
):
    """Send a student message and stream the patient's response via SSE."""
    if _contains_injection(body.message):
        raise HTTPException(
            status_code=400, detail="Message contains prohibited content"
        )

    session = await db_get_session(session_id)
    if session is None or session["token_id"] != token["id"]:
        raise HTTPException(status_code=404, detail="Session not found")

    if session["status"] != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    transcript = session["transcript"]
    exchange_count = _count_exchanges(transcript)
    if exchange_count >= MAX_EXCHANGES:
        raise HTTPException(status_code=400, detail="Maximum exchanges reached")

    # Rebuild system prompt from template + persona
    template = get_template(session["scenario_id"])
    if template is None:
        raise HTTPException(status_code=500, detail="Scenario template not found")

    persona = _get_persona_from_template(template, session["persona_id"])
    if persona is None:
        raise HTTPException(status_code=500, detail="Persona not found")

    system_prompt = build_simulation_prompt(template, persona)

    # Append student message to transcript and persist immediately
    now = datetime.now(timezone.utc).isoformat()
    transcript.append(
        {"role": "student", "content": body.message, "timestamp": now}
    )
    exchange_count += 1
    await update_session_transcript(session_id, transcript)

    # Build full message history for the API
    api_messages = _build_api_messages(transcript)

    async def generate_sse():
        client = _get_client()
        full_text = ""
        try:
            async with client.messages.stream(
                model=MODEL,
                max_tokens=1024,
                system=system_prompt,
                messages=api_messages,
            ) as stream:
                async for text in stream.text_stream:
                    full_text += text
                    yield f"event: token\ndata: {json.dumps({'text': text})}\n\n"
        except Exception:
            yield (
                f"event: error\n"
                f"data: {json.dumps({'error': 'Failed to generate response'})}\n\n"
            )
            return

        # Persist patient response
        response_time = datetime.now(timezone.utc).isoformat()
        transcript.append(
            {"role": "patient", "content": full_text, "timestamp": response_time}
        )
        await update_session_transcript(session_id, transcript)

        # Auto-end if exchange limit reached
        session_ended = exchange_count >= MAX_EXCHANGES
        if session_ended:
            await db_end_session(session_id)

        yield (
            f"event: done\n"
            f"data: {json.dumps({'patient_message': full_text, 'exchange_count': exchange_count, 'max_exchanges': MAX_EXCHANGES, 'session_ended': session_ended})}\n\n"
        )

    return StreamingResponse(
        generate_sse(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/sessions/{session_id}/end")
async def end_session_endpoint(
    session_id: str,
    token: dict = Depends(require_auth),
):
    """End an active session, run evaluation, return result."""
    session = await db_get_session(session_id)
    if session is None or session["token_id"] != token["id"]:
        raise HTTPException(status_code=404, detail="Session not found")

    if session["status"] != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    await db_end_session(session_id)

    # Run evaluation synchronously
    template = get_template(session["scenario_id"])
    if template is None:
        logger.error(
            "Template not found for evaluation: %s", session["scenario_id"]
        )
        return {"status": "completed", "session_id": session_id}

    try:
        evaluation = await evaluate_session(
            session_id, session["transcript"], template
        )
    except Exception as e:
        logger.error("Evaluation failed for session %s: %s", session_id, e)
        # Session is still completed even if evaluation fails
        return {"status": "completed", "session_id": session_id}

    return {"status": "evaluated", "session_id": session_id}


@router.get("/sessions/{session_id}/feedback")
async def get_feedback(
    session_id: str,
    token: dict = Depends(require_auth),
):
    """Return evaluation feedback for a completed session.

    Returns 404 if session status is not ``evaluated``. Returns the
    structured evaluation JSON plus the correct recommendation from the
    template. Does NOT return the raw evaluation prompt or template internals.
    """
    session = await db_get_session(session_id)
    if session is None or session["token_id"] != token["id"]:
        raise HTTPException(status_code=404, detail="Session not found")

    if session["status"] != "evaluated":
        raise HTTPException(status_code=404, detail="Feedback not available")

    template = get_template(session["scenario_id"])
    correct_recommendation = ""
    if template is not None:
        correct_recommendation = " ".join(
            str(template.get("correct_recommendation", "")).split()
        )

    evaluation = session["evaluation"]

    return {
        "essential_questions": evaluation.get("essential_questions", []),
        "counselling_points": evaluation.get("counselling_points", []),
        "critical_failures": evaluation.get("critical_failures", []),
        "summary": evaluation.get("summary", ""),
        "correct_recommendation": correct_recommendation,
    }


@router.post("/sessions/{session_id}/flag")
async def create_flag(
    request: Request,
    session_id: str,
    body: FlagRequest,
    token: dict = Depends(require_auth),
):
    """Flag a message in a session as problematic.

    Rate limited to 5 flags per session total. HTML is stripped from comments.
    """
    session = await db_get_session(session_id)
    if session is None or session["token_id"] != token["id"]:
        raise HTTPException(status_code=404, detail="Session not found")

    # Validate message_index is within transcript bounds
    transcript = session["transcript"]
    if body.message_index < 0 or body.message_index >= len(transcript):
        raise HTTPException(status_code=400, detail="Invalid message index")

    # Check flag limit per session
    flag_count = await count_flags_for_session(session_id)
    if flag_count >= MAX_FLAGS_PER_SESSION:
        raise HTTPException(status_code=429, detail="Flag limit reached for this session")

    # Strip HTML from comment if present
    comment = _strip_html(body.comment) if body.comment is not None else None

    flag = await db_create_flag(
        session_id=session_id,
        message_index=body.message_index,
        comment=comment,
    )

    return {
        "id": flag["id"],
        "session_id": flag["session_id"],
        "message_index": flag["message_index"],
        "comment": flag["comment"],
        "created_at": flag["created_at"],
    }
