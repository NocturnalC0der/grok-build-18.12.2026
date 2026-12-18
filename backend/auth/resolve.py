"""resolve_token(request) -> user_id for A's toolbox.

Per-user bearer tokens only. No OAuth. The token value is never logged
and never included in an error.

A request is anything with a headers mapping, a dict that has a headers
field, or an ASGI scope whose headers are a list of pairs. Header names
are matched case-insensitively. The value must be "Bearer <token>".
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from auth.store import TokenStore, default_db_path


class TokenRejected(Exception):
    """The request has no bearer, or the bearer is not a known token.

    reason is "missing" or "unknown". The message is that word only.
    """

    def __init__(self, reason: str) -> None:
        if reason not in ("missing", "unknown"):
            raise ValueError("reason must be missing or unknown")
        self.reason = reason
        super().__init__(reason)


_store: TokenStore | None = None


def get_store() -> TokenStore:
    global _store
    if _store is None:
        _store = TokenStore(default_db_path())
    return _store


def issue_token(user_id: str, store: TokenStore | None = None) -> str:
    """Create a token for user_id. The caller sees the raw value once."""
    return (store or get_store()).issue(user_id)


class DigestTokenResolver:
    """A's TokenResolver. resolve(bearer_token) -> user_id or None.

    The store keeps a SHA-256 digest. This class does not replace
    FileTokenResolver. An empty token and an unknown token return None.
    """

    def __init__(self, store: TokenStore | None = None) -> None:
        self._store = store or get_store()

    def issue(self, user_id: str) -> str:
        return self._store.issue(user_id)

    def resolve(self, bearer_token: str) -> str | None:
        if not bearer_token:
            return None
        return self._store.user_id_for(bearer_token)


def _as_text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("latin-1")
    return str(value)


def _header_items(headers: Any) -> list[tuple[str, str]]:
    if isinstance(headers, Mapping):
        return [(_as_text(key).lower(), _as_text(value)) for key, value in headers.items()]
    items: list[tuple[str, str]] = []
    try:
        pairs = list(headers)
    except TypeError:
        return items
    for pair in pairs:
        if not isinstance(pair, tuple) or len(pair) != 2:
            continue
        items.append((_as_text(pair[0]).lower(), _as_text(pair[1])))
    return items


def _headers_of(request: Any) -> Any:
    if isinstance(request, Mapping):
        if "headers" in request:
            return request["headers"]
        return request
    headers = getattr(request, "headers", None)
    if headers is None:
        raise TokenRejected("missing")
    return headers


def _bearer(request: Any) -> str | None:
    try:
        headers = _headers_of(request)
    except TokenRejected:
        return None
    raw = None
    for name, value in _header_items(headers):
        if name == "authorization":
            raw = value
            break
    if raw is None:
        return None
    scheme, _, rest = raw.strip().partition(" ")
    if scheme.lower() != "bearer":
        return None
    token = rest.strip()
    if not token or " " in token:
        return None
    return token


def resolve_token(request: Any, store: TokenStore | None = None) -> str:
    """Return the user_id for the request's bearer token.

    Raises TokenRejected("missing") when there is no bearer.
    Raises TokenRejected("unknown") when the bearer is not stored.
    """
    token = _bearer(request)
    if token is None:
        raise TokenRejected("missing")
    user_id = (store or get_store()).user_id_for(token)
    if user_id is None:
        raise TokenRejected("unknown")
    return user_id
