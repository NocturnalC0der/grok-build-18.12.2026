"""OWNER: agent G1 (branch a-mcp). Default agent-token resolver until D's auth layer replaces it.

Required API:
    class FileTokenResolver:                       # implements contracts.TokenResolver
        def __init__(self, tokens_file: Path, env_tokens: str = ""): ...
            # tokens_file: JSON {"<token>": "<user_id>"}; env_tokens: "tok1:user1,tok2:user2" (TOOLBOX_TOKENS)
        def resolve(self, bearer_token: str) -> str | None
        def issue(self, user_id: str) -> str         # new random token, saved to tokens_file
"""
from __future__ import annotations

import json
import secrets
from pathlib import Path


class FileTokenResolver:
    def __init__(self, tokens_file: Path, env_tokens: str = ""):
        self._path = Path(tokens_file)
        self._env = _parse_env_tokens(env_tokens)

    def resolve(self, bearer_token: str) -> str | None:
        if not bearer_token:
            return None
        user_id = self._read().get(bearer_token)
        if user_id:
            return user_id
        return self._env.get(bearer_token)

    def issue(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        data = self._read()
        data[token] = user_id
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(data), encoding="utf-8")
        return token

    def _read(self) -> dict[str, str]:
        if not self._path.is_file():
            return {}
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(raw, dict):
            return {}
        return {str(token): str(user_id) for token, user_id in raw.items() if token and user_id}


def _parse_env_tokens(env_tokens: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for part in (env_tokens or "").split(","):
        token, sep, user_id = part.strip().partition(":")
        if sep and token and user_id:
            found[token] = user_id
    return found


class ChainResolver:
    """Try several TokenResolvers in order (D's digest store first, then the env/file tokens)."""

    def __init__(self, *resolvers):
        self._resolvers = resolvers

    def resolve(self, bearer_token: str) -> str | None:
        for r in self._resolvers:
            user = r.resolve(bearer_token)
            if user:
                return user
        return None
