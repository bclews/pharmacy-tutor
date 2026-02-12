import sqlite3
from pathlib import Path

from app.config import settings


def get_db_path() -> str:
    return settings.DATABASE_PATH


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables if they don't exist."""
    db_path = get_db_path()
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript("""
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
        """)
        conn.commit()
    finally:
        conn.close()


def seed_invite_codes(codes: list[str]) -> None:
    """Seed invite codes from env var. Skips if table already has rows."""
    conn = _connect()
    try:
        count = conn.execute("SELECT COUNT(*) FROM invite_codes").fetchone()[0]
        if count > 0:
            return
        for code in codes:
            stripped = code.strip()
            if stripped:
                conn.execute(
                    "INSERT INTO invite_codes (code) VALUES (?)", (stripped,)
                )
        conn.commit()
    finally:
        conn.close()


def verify_invite_code(code: str) -> bool:
    """Check if an invite code is valid and active."""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT 1 FROM invite_codes WHERE code = ? AND active = 1", (code,)
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def create_token(token_id: str, invite_code: str, created_at: str, expires_at: str) -> None:
    """Store a new auth token."""
    conn = _connect()
    try:
        conn.execute(
            "INSERT INTO tokens (id, invite_code, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token_id, invite_code, created_at, expires_at),
        )
        conn.commit()
    finally:
        conn.close()


def get_token(token_id: str) -> dict | None:
    """Look up a token. Returns None if not found or expired."""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT * FROM tokens WHERE id = ? AND expires_at > datetime('now')",
            (token_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def delete_expired_tokens() -> int:
    """Delete all expired tokens. Returns count deleted."""
    conn = _connect()
    try:
        cursor = conn.execute(
            "DELETE FROM tokens WHERE expires_at <= datetime('now')"
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()
