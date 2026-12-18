"""Email/password users and session cookies for the phone UI (step B). Test accounts only today."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass

from .db import Database

SESSION_COOKIE = "toolbox_session"
SESSION_TTL_S = 60 * 60 * 24 * 14  # 14 days


def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
    except ValueError:
        return False
    candidate = _hash_password(password, salt)
    return hmac.compare_digest(candidate, stored)


@dataclass
class User:
    id: str
    email: str


class UserStore:
    def __init__(self, db: Database):
        self._db = db
        self._ensure_tables()

    def _ensure_tables(self) -> None:
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created REAL NOT NULL
            )
            """
        )
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires REAL NOT NULL
            )
            """
        )

    def ensure_demo(self, password: str, email: str = "demo@toolbox.local") -> User | None:
        """Demo login for user id "demo". The password comes from TOOLBOX_DEMO_PASSWORD (reset on every start);
        without one the demo account gets no usable web login (public deploy must set it)."""
        existing = self._db.fetchone("SELECT id, email FROM users WHERE email = ?", (email,))
        if not password:
            if existing:
                self._db.execute("UPDATE users SET password_hash = ? WHERE email = ?", ("disabled$", email))
            return None
        if existing:
            self._db.execute("UPDATE users SET password_hash = ? WHERE email = ?", (_hash_password(password), email))
            return User(id=existing["id"], email=existing["email"])
        # Keep user id "demo" so A's UI_TOKEN and smoke tests keep working.
        return self.signup(email, password, user_id="demo")

    def signup(self, email: str, password: str, user_id: str | None = None) -> User:
        email = email.strip().lower()
        if not email or "@" not in email:
            raise ValueError("valid email required")
        if len(password) < (4 if user_id == "demo" else 10):
            raise ValueError("password too short")
        if self._db.fetchone("SELECT 1 FROM users WHERE email = ?", (email,)):
            raise ValueError("email already registered")
        uid = user_id or ("u_" + secrets.token_urlsafe(10))
        self._db.execute(
            "INSERT INTO users (id, email, password_hash, created) VALUES (?, ?, ?, ?)",
            (uid, email, _hash_password(password), time.time()),
        )
        return User(id=uid, email=email)

    def login(self, email: str, password: str) -> User:
        email = email.strip().lower()
        row = self._db.fetchone(
            "SELECT id, email, password_hash FROM users WHERE email = ?",
            (email,),
        )
        if row is None or not _verify_password(password, row["password_hash"]):
            raise ValueError("invalid email or password")
        return User(id=row["id"], email=row["email"])

    def create_session(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        self._db.execute(
            "INSERT INTO sessions (token, user_id, expires) VALUES (?, ?, ?)",
            (token, user_id, time.time() + SESSION_TTL_S),
        )
        return token

    def resolve_session(self, token: str | None) -> User | None:
        if not token:
            return None
        row = self._db.fetchone(
            """
            SELECT u.id, u.email, s.expires
            FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        )
        if row is None:
            return None
        if row["expires"] < time.time():
            self._db.execute("DELETE FROM sessions WHERE token = ?", (token,))
            return None
        return User(id=row["id"], email=row["email"])

    def destroy_session(self, token: str | None) -> None:
        if token:
            self._db.execute("DELETE FROM sessions WHERE token = ?", (token,))
