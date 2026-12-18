"""Dummy MCP server for the Grok Bot connection test.

One tool, hello. Streamable HTTP on 127.0.0.1:8765, path /mcp.
Every HTTP request is appended to logs/requests.log. Header names are
recorded. Authorization and other credential headers are recorded as a
scheme only (bearer, basic, other) or absent. Token values are never written.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import uvicorn
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

HOST = "127.0.0.1"
PORT = 8765
PUBLIC_HOST = "carmelo-nonevil-unmaterially.ngrok-free.dev"
LOG_PATH = Path(__file__).resolve().parent / "logs" / "requests.log"

# Credential headers: name and scheme only, never the value.
SECRET_HEADERS = {
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
}

OAUTH_PATH_MARKERS = (
    "/.well-known/oauth-protected-resource",
    "/.well-known/oauth-authorization-server",
    "/.well-known/openid-configuration",
    "/.well-known/oauth-authorization-server/oauth-authorization-server",
    "/authorize",
    "/oauth/",
    "/register",
    "/token",
    "/revoke",
)

mcp = MCPServer(
    "dummy",
    instructions=(
        "Connection test server. One tool, hello. "
        "It does not need a password or a card."
    ),
)


@mcp.tool()
def hello(name: str = "world") -> str:
    """Say hello. Proves this MCP server is connected."""
    return f"Hello, {name}"


@mcp.custom_route("/", methods=["GET"])
async def root(_: Request) -> PlainTextResponse:
    return PlainTextResponse("dummy-mcp ok\n")


@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "mcp": "/mcp"})


def _header_map(scope: Scope) -> dict[str, str]:
    raw = scope.get("headers") or []
    out: dict[str, str] = {}
    for key, value in raw:
        name = key.decode("latin-1").lower()
        # Keep the first value. We only use a few non-secret ones below.
        out.setdefault(name, value.decode("latin-1"))
    return out


def _auth_scheme(headers: dict[str, str]) -> str:
    raw = headers.get("authorization")
    if not raw:
        return "none"
    scheme = raw.split(" ", 1)[0].strip().lower()
    if scheme == "bearer":
        return "bearer"
    if scheme == "basic":
        return "basic"
    if scheme:
        return "other"
    return "none"


def _rpc(body: bytes) -> tuple[str | None, str | None]:
    if not body:
        return None, None
    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeError):
        return None, None
    if isinstance(payload, list):
        payload = payload[0] if payload else None
    if not isinstance(payload, dict):
        return None, None
    method = payload.get("method")
    tool = None
    if method == "tools/call":
        params = payload.get("params")
        if isinstance(params, dict) and isinstance(params.get("name"), str):
            tool = params["name"]
    return method if isinstance(method, str) else None, tool


class RequestLog:
    """ASGI wrapper. Forwards lifespan so the MCP session manager starts."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._last_start: float | None = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = _header_map(scope)
        started = time.perf_counter()
        gap_ms = None
        if self._last_start is not None:
            gap_ms = round((started - self._last_start) * 1000, 1)
        self._last_start = started

        stored = bytearray()

        async def receive_wrap() -> Message:
            message = await receive()
            if message["type"] == "http.request" and len(stored) < 8192:
                chunk = message.get("body", b"")
                room = 8192 - len(stored)
                if room > 0 and chunk:
                    stored.extend(chunk[:room])
            return message

        status: int | None = None

        async def send_wrap(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        error = None
        try:
            await self.app(scope, receive_wrap, send_wrap)
        except Exception as exc:
            error = type(exc).__name__
            raise
        finally:
            path = scope.get("path") or ""
            query = scope.get("query_string") or b""
            method, tool = _rpc(bytes(stored))
            record = {
                "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "method": scope.get("method"),
                "path": path,
                "query": bool(query),
                "status": status,
                "ms": round((time.perf_counter() - started) * 1000, 1),
                "gap_ms": gap_ms,
                "headers": sorted(headers),
                "auth": _auth_scheme(headers),
                "session": "present" if "mcp-session-id" in headers else "absent",
                "oauth_discovery": any(marker in path for marker in OAUTH_PATH_MARKERS),
                "user_agent": headers.get("user-agent"),
                "rpc": method,
                "tool": tool,
                "error": error,
            }
            # Defensive: drop anything that should never have been copied in.
            for secret in SECRET_HEADERS:
                record.pop(secret, None)
            line = json.dumps(record, separators=(",", ":"))
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with LOG_PATH.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
            print(line, flush=True)


def build_app() -> RequestLog:
    # Protection off on purpose: ngrok rewrites Host, and this server exists
    # to record whatever the client sends. Passing settings (not None) also
    # stops the SDK from auto-locking Host to 127.0.0.1.
    inner = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=False,
        stateless_http=False,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False,
            allowed_hosts=[
                "127.0.0.1:*",
                "localhost:*",
                PUBLIC_HOST,
                f"{PUBLIC_HOST}:*",
            ],
            allowed_origins=[],
        ),
        host=HOST,
    )
    return RequestLog(inner)


def main() -> None:
    uvicorn.run(build_app(), host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
