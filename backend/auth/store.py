"""Token store for per-user bearer tokens.

The raw token is returned once by issue(). The database keeps only its
SHA-256 hex digest. Revocation deletes that row.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

_PREFIX = "agt_"


def default_db_path() -> Path:
    override = os.environ.get("AUTH_TOKEN_DB")
    if override:
        return Path(override)
    return Path(__file__).resolve().parent / "data" / "tokens.sqlite"


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class TokenStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                create table if not exists tokens (
                    token_hash text primary key,
                    user_id text not null,
                    created_at text not null
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.execute("pragma foreign_keys = on")
        return conn

    def issue(self, user_id: str) -> str:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id is required")
        token = _PREFIX + secrets.token_urlsafe(32)
        created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                "insert into tokens (token_hash, user_id, created_at) values (?, ?, ?)",
                (_digest(token), user_id, created),
            )
        return token

    def user_id_for(self, token: str) -> str | None:
        if not token:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "select user_id from tokens where token_hash = ?",
                (_digest(token),),
            ).fetchone()
        if row is None:
            return None
        return str(row[0])

    def revoke(self, token: str) -> bool:
        if not token:
            return False
        with self._connect() as conn:
            cursor = conn.execute(
                "delete from tokens where token_hash = ?",
                (_digest(token),),
            )
        return cursor.rowcount > 0
