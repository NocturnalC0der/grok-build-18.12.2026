"""Encrypted per-user vault (step B). Envelope encryption: AES-GCM secrets, data key wrapped by master key."""
from __future__ import annotations

import base64
import json
import os
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .db import Database


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text.encode("ascii"))


def load_master_key() -> bytes:
    """32-byte master key from TOOLBOX_MASTER_KEY (urlsafe base64). Demo fallback is fixed and insecure."""
    raw = os.environ.get("TOOLBOX_MASTER_KEY", "").strip()
    if raw:
        key = _unb64(raw)
        if len(key) != 32:
            raise ValueError("TOOLBOX_MASTER_KEY must decode to 32 bytes")
        return key
    # Local/demo only — never use this on a real deploy without setting TOOLBOX_MASTER_KEY.
    if os.environ.get("TOOLBOX_UI_TOKEN"):
        raise RuntimeError("TOOLBOX_MASTER_KEY is required on a public deploy")
    return hashlib_sha256_bytes(b"toolbox-demo-master-key-v1")


def hashlib_sha256_bytes(data: bytes) -> bytes:
    import hashlib

    return hashlib.sha256(data).digest()


def _mask_for(kind: str, label: str, value: str) -> str:
    if kind == "card":
        digits = "".join(c for c in value if c.isdigit())
        last4 = digits[-4:] if len(digits) >= 4 else "????"
        return f"{label} •••• {last4}"
    if kind == "addr":
        # Prefer "Label, City …" without the street number detail.
        city = ""
        for part in value.replace("\n", ",").split(","):
            part = part.strip()
            if any(ch.isdigit() for ch in part) and len(part) <= 12:
                continue
            if part and not any(ch.isdigit() for ch in part[:1]):
                city = part
                break
        return f"{label}, {city}" if city else label
    if kind == "login":
        return f"{label}, signed in"
    return label


class EncryptedVault:
    """SQLite-backed vault. Implements contracts.Vault plus put() for the phone UI."""

    def __init__(self, db: Database, master_key: bytes | None = None):
        self._db = db
        self._master = master_key if master_key is not None else load_master_key()
        self._ensure_tables()

    def _ensure_tables(self) -> None:
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS vault_keys (
                user_id TEXT PRIMARY KEY,
                wrapped_key TEXT NOT NULL
            )
            """
        )
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS vault_entries (
                user_id TEXT NOT NULL,
                handle TEXT NOT NULL,
                kind TEXT NOT NULL,
                label TEXT NOT NULL,
                mask TEXT NOT NULL,
                ciphertext TEXT NOT NULL,
                host TEXT,
                PRIMARY KEY (user_id, handle)
            )
            """
        )

    def _wrap(self, data_key: bytes) -> str:
        nonce = secrets.token_bytes(12)
        ct = AESGCM(self._master).encrypt(nonce, data_key, b"vault-key")
        return _b64(nonce + ct)

    def _unwrap(self, wrapped: str) -> bytes:
        blob = _unb64(wrapped)
        nonce, ct = blob[:12], blob[12:]
        return AESGCM(self._master).decrypt(nonce, ct, b"vault-key")

    def _encrypt(self, data_key: bytes, plaintext: str) -> str:
        nonce = secrets.token_bytes(12)
        ct = AESGCM(data_key).encrypt(nonce, plaintext.encode("utf-8"), b"vault-secret")
        return _b64(nonce + ct)

    def _decrypt(self, data_key: bytes, ciphertext: str) -> str:
        blob = _unb64(ciphertext)
        nonce, ct = blob[:12], blob[12:]
        return AESGCM(data_key).decrypt(nonce, ct, b"vault-secret").decode("utf-8")

    def _data_key(self, user_id: str) -> bytes:
        row = self._db.fetchone("SELECT wrapped_key FROM vault_keys WHERE user_id = ?", (user_id,))
        if row is None:
            data_key = AESGCM.generate_key(bit_length=256)
            self._db.execute(
                "INSERT INTO vault_keys (user_id, wrapped_key) VALUES (?, ?)",
                (user_id, self._wrap(data_key)),
            )
            return data_key
        return self._unwrap(row["wrapped_key"])

    def put(
        self,
        user_id: str,
        kind: str,
        label: str,
        value: str,
        host: str | None = None,
        handle: str | None = None,
    ) -> dict[str, str]:
        kind = kind.strip().lower()
        label = label.strip()
        if kind not in ("addr", "card", "login", "profile", "credential", "payment"):
            raise ValueError(f"unsupported kind {kind}")
        if not label or not value:
            raise ValueError("label and value are required")
        # Normalize payment/credential kinds to handle prefixes used in the plan.
        prefix = {"payment": "card", "credential": "login", "profile": "addr"}.get(kind, kind)
        slug = "".join(c for c in label.lower().replace(" ", "") if c.isalnum()) or "item"
        handle = handle or f"{prefix}:{slug}"
        mask = _mask_for(prefix, label, value)
        data_key = self._data_key(user_id)
        ciphertext = self._encrypt(data_key, value)
        self._db.execute(
            """
            INSERT INTO vault_entries (user_id, handle, kind, label, mask, ciphertext, host)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, handle) DO UPDATE SET
                kind=excluded.kind, label=excluded.label, mask=excluded.mask,
                ciphertext=excluded.ciphertext, host=excluded.host
            """,
            (user_id, handle, prefix, label, mask, ciphertext, host),
        )
        return {"handle": handle, "kind": prefix, "label": label, "mask": mask}

    def list_masks(self, user_id: str) -> list[dict[str, str]]:
        rows = self._db.fetchall(
            "SELECT handle, kind, label, mask FROM vault_entries WHERE user_id = ? ORDER BY handle",
            (user_id,),
        )
        return [
            {"handle": r["handle"], "kind": r["kind"], "label": r["label"], "mask": r["mask"]}
            for r in rows
        ]

    def secret(self, user_id: str, handle: str, host: str, ticket_id: str | None) -> str:
        row = self._db.fetchone(
            "SELECT kind, ciphertext, host FROM vault_entries WHERE user_id = ? AND handle = ?",
            (user_id, handle),
        )
        if row is None:
            raise PermissionError(f"unknown handle {handle}")
        allowed = row["host"]
        if allowed and allowed != host:
            raise PermissionError(f"{handle} is not released to {host}")
        if row["kind"] in ("card", "login") and ticket_id is None:
            raise PermissionError(f"{handle} needs an approved ticket")
        return self._decrypt(self._data_key(user_id), row["ciphertext"])

    def all_values(self, user_id: str) -> list[str]:
        rows = self._db.fetchall(
            "SELECT ciphertext FROM vault_entries WHERE user_id = ?",
            (user_id,),
        )
        data_key = self._data_key(user_id) if rows else b""
        out: list[str] = []
        for row in rows:
            out.append(self._decrypt(data_key, row["ciphertext"]))
        return out

    def seed_demo_if_empty(self, user_id: str = "demo") -> None:
        if self.list_masks(user_id):
            return
        self.put(user_id, "addr", "Home", "Testgasse 1, 1010 Wien")
        self.put(user_id, "card", "Visa", "4242424242424242")
        self.put(user_id, "login", "ÖBB", "demo-session-cookie", host="tickets.oebb.at")


def open_vault(db_path: Path) -> EncryptedVault:
    from .db import connect

    return EncryptedVault(connect(db_path))
