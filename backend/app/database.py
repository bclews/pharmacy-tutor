import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import aiosqlite

from app.config import settings

_DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS invite_codes (
    code TEXT PRIMARY KEY,
    label TEXT,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS tokens (
    id TEXT PRIMARY KEY,
    invite_code TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    scenario_id TEXT NOT NULL,
    persona_id TEXT NOT NULL,
    token_id TEXT NOT NULL REFERENCES tokens(id),
    transcript TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    evaluation TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS flags (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    message_index INTEGER NOT NULL,
    comment TEXT,
    created_at TEXT NOT NULL
);
"""


def get_db_path() -> str:
    return settings.DATABASE_PATH


async def get_db() -> aiosqlite.Connection:
    """Open a connection to the SQLite database."""
    db_path = get_db_path()
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db() -> None:
    """Create tables if they don't exist."""
    db_path = get_db_path()
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    db = await get_db()
    try:
        await db.executescript(_DB_SCHEMA)
        await db.commit()
    finally:
        await db.close()


async def seed_invite_codes() -> None:
    """Seed invite_codes table from INVITE_CODES env var.

    Only seeds if the table is empty (first run). Skips on subsequent runs.
    """
    codes_str = settings.INVITE_CODES
    if not codes_str:
        return

    db = await get_db()
    try:
        cursor = await db.execute("SELECT COUNT(*) FROM invite_codes")
        row = await cursor.fetchone()
        if row[0] > 0:
            return

        codes = [c.strip() for c in codes_str.split(",") if c.strip()]
        for code in codes:
            await db.execute(
                "INSERT OR IGNORE INTO invite_codes (code) VALUES (?)",
                (code,),
            )
        await db.commit()
    finally:
        await db.close()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Session functions
# ---------------------------------------------------------------------------

async def create_session(
    scenario_id: str,
    persona_id: str,
    token_id: str,
) -> dict:
    """Create a new session and return it as a dict."""
    session_id = str(uuid.uuid4())
    now = _utcnow()
    transcript = json.dumps([])

    db = await get_db()
    try:
        await db.execute(
            """INSERT INTO sessions
               (id, scenario_id, persona_id, token_id, transcript, status, created_at)
               VALUES (?, ?, ?, ?, ?, 'active', ?)""",
            (session_id, scenario_id, persona_id, token_id, transcript, now),
        )
        await db.commit()
    finally:
        await db.close()

    return {
        "id": session_id,
        "scenario_id": scenario_id,
        "persona_id": persona_id,
        "token_id": token_id,
        "transcript": [],
        "status": "active",
        "evaluation": None,
        "created_at": now,
        "completed_at": None,
    }


async def get_session(session_id: str) -> Optional[dict]:
    """Retrieve a session by ID. Returns None if not found."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return _session_row_to_dict(row)
    finally:
        await db.close()


async def update_session_transcript(
    session_id: str, transcript: list
) -> None:
    """Update the transcript JSON for a session."""
    db = await get_db()
    try:
        await db.execute(
            "UPDATE sessions SET transcript = ? WHERE id = ?",
            (json.dumps(transcript), session_id),
        )
        await db.commit()
    finally:
        await db.close()


async def end_session(session_id: str) -> None:
    """Mark a session as completed."""
    now = _utcnow()
    db = await get_db()
    try:
        await db.execute(
            "UPDATE sessions SET status = 'completed', completed_at = ? WHERE id = ?",
            (now, session_id),
        )
        await db.commit()
    finally:
        await db.close()


async def set_evaluation(session_id: str, evaluation: dict) -> None:
    """Store evaluation results and mark session as evaluated."""
    db = await get_db()
    try:
        await db.execute(
            "UPDATE sessions SET evaluation = ?, status = 'evaluated' WHERE id = ?",
            (json.dumps(evaluation), session_id),
        )
        await db.commit()
    finally:
        await db.close()


def _session_row_to_dict(row: aiosqlite.Row) -> dict:
    return {
        "id": row["id"],
        "scenario_id": row["scenario_id"],
        "persona_id": row["persona_id"],
        "token_id": row["token_id"],
        "transcript": json.loads(row["transcript"]),
        "status": row["status"],
        "evaluation": json.loads(row["evaluation"]) if row["evaluation"] else None,
        "created_at": row["created_at"],
        "completed_at": row["completed_at"],
    }


# ---------------------------------------------------------------------------
# Token functions
# ---------------------------------------------------------------------------

async def create_token(token_id: str, invite_code: str, expires_at: str) -> dict:
    """Store a new auth token. Returns the token dict."""
    now = _utcnow()
    db = await get_db()
    try:
        await db.execute(
            """INSERT INTO tokens (id, invite_code, created_at, expires_at)
               VALUES (?, ?, ?, ?)""",
            (token_id, invite_code, now, expires_at),
        )
        await db.commit()
    finally:
        await db.close()

    return {
        "id": token_id,
        "invite_code": invite_code,
        "created_at": now,
        "expires_at": expires_at,
    }


async def get_token(token_id: str) -> Optional[dict]:
    """Retrieve a token by ID. Returns None if not found."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM tokens WHERE id = ?", (token_id,)
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "invite_code": row["invite_code"],
            "created_at": row["created_at"],
            "expires_at": row["expires_at"],
        }
    finally:
        await db.close()


async def delete_expired_tokens() -> int:
    """Delete all tokens past their expiry. Returns count deleted."""
    now = _utcnow()
    db = await get_db()
    try:
        cursor = await db.execute(
            "DELETE FROM tokens WHERE expires_at < ?", (now,)
        )
        await db.commit()
        return cursor.rowcount
    finally:
        await db.close()


# ---------------------------------------------------------------------------
# Invite code functions
# ---------------------------------------------------------------------------

async def verify_invite_code(code: str) -> bool:
    """Check if an invite code exists and is active."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT 1 FROM invite_codes WHERE code = ? AND active = 1",
            (code,),
        )
        row = await cursor.fetchone()
        return row is not None
    finally:
        await db.close()


# ---------------------------------------------------------------------------
# Flag functions
# ---------------------------------------------------------------------------

async def create_flag(
    session_id: str,
    message_index: int,
    comment: Optional[str] = None,
) -> dict:
    """Create a flag on a session message. Returns the flag dict."""
    flag_id = str(uuid.uuid4())
    now = _utcnow()

    db = await get_db()
    try:
        await db.execute(
            """INSERT INTO flags (id, session_id, message_index, comment, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (flag_id, session_id, message_index, comment, now),
        )
        await db.commit()
    finally:
        await db.close()

    return {
        "id": flag_id,
        "session_id": session_id,
        "message_index": message_index,
        "comment": comment,
        "created_at": now,
    }


async def get_flags_for_session(session_id: str) -> list[dict]:
    """Get all flags for a session, ordered by creation time."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM flags WHERE session_id = ? ORDER BY created_at",
            (session_id,),
        )
        rows = await cursor.fetchall()
        return [
            {
                "id": row["id"],
                "session_id": row["session_id"],
                "message_index": row["message_index"],
                "comment": row["comment"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    finally:
        await db.close()


async def count_flags_for_session(session_id: str) -> int:
    """Count the number of flags for a session."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT COUNT(*) FROM flags WHERE session_id = ?",
            (session_id,),
        )
        row = await cursor.fetchone()
        return row[0]
    finally:
        await db.close()
