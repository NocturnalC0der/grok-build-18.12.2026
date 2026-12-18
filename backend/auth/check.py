"""Show that resolve_token accepts one bearer and rejects the other two.

Prints user ids and the words missing, unknown, pass. Never prints a token.
Run from the repo root: python3 auth/check.py
"""

from __future__ import annotations

import secrets
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

# Repo root on the path so `python3 auth/check.py` can import the package.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from auth.resolve import DigestTokenResolver, TokenRejected, issue_token, resolve_token
from auth.store import TokenStore


def _reject(request: object, store: TokenStore) -> str:
    try:
        resolve_token(request, store)
    except TokenRejected as exc:
        return exc.reason
    return "accepted"


def main() -> int:
    with tempfile.TemporaryDirectory() as directory:
        store = TokenStore(Path(directory) / "tokens.sqlite")
        token = issue_token("user-test", store)
        unknown = "agt_" + secrets.token_urlsafe(32)
        valid = resolve_token(
            {"headers": {"Authorization": f"Bearer {token}"}},
            store,
        )
        missing = _reject(SimpleNamespace(headers={}), store)
        rejected = _reject(
            {"headers": [("authorization", f"Bearer {unknown}".encode())]},
            store,
        )
        lines = [
            f"valid user_id={valid}",
            "missing rejected" if missing == "missing" else "missing fail",
            "unknown rejected" if rejected == "unknown" else "unknown fail",
        ]
        if token in "\n".join(lines) or unknown in "\n".join(lines):
            print("fail")
            return 1
        resolver = DigestTokenResolver(store)
        found = resolver.resolve(token)
        empty = resolver.resolve("")
        unknown_hit = resolver.resolve(unknown)
        lines.extend(
            [
                f"resolve user_id={found}",
                f"resolve empty {empty}",
                f"resolve unknown {unknown_hit}",
            ]
        )
        if token in "\n".join(lines) or unknown in "\n".join(lines):
            print("fail")
            return 1
        if (
            valid != "user-test"
            or missing != "missing"
            or rejected != "unknown"
            or found != "user-test"
            or empty is not None
            or unknown_hit is not None
        ):
            print("\n".join(lines))
            print("fail")
            return 1
        # The stored row is a digest, not the token.
        raw = (Path(directory) / "tokens.sqlite").read_bytes()
        if token.encode() in raw or unknown.encode() in raw:
            print("fail")
            return 1
        print("\n".join(lines))
        print("pass")
        return 0


if __name__ == "__main__":
    sys.exit(main())
