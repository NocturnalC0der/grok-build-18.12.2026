"""OWNER: agent G1 (branch a-mcp). The MCP endpoint (Streamable HTTP).

Required API:
    class McpMount:
        app: ASGI app            # mounted by app.py at /mcp
        def lifespan(self) -> AsyncContextManager   # app.py enters it in its own lifespan

    def build_mcp(gate: Gate, lookup: ToolLookup, vault: Vault, resolver: TokenResolver) -> McpMount
"""
from __future__ import annotations

import json
from contextvars import ContextVar
from typing import Any

import mcp.types as types
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp, Receive, Scope, Send

from .contracts import Gate, ToolLookup, TokenResolver, ToolSpec, Vault

INSTRUCTIONS = (
    "This toolbox runs apps for the user. Never ask the user for passwords or card numbers. "
    "Pick values with vault_list handles. Act tools return a ticket_id: tell the user to approve "
    "on their phone, then poll ticket_status."
)

_ACT_NOTE = " [needs approval on the phone]"
_BUILTIN = ("vault_list", "ticket_status", "apps_list")
_user_id: ContextVar[str | None] = ContextVar("toolbox_mcp_user_id", default=None)

_EMPTY_SCHEMA: dict[str, Any] = {"type": "object", "properties": {}}
_TICKET_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"ticket_id": {"type": "string"}},
    "required": ["ticket_id"],
}


class McpMount:
    def __init__(self, app: ASGIApp, manager: StreamableHTTPSessionManager):
        self.app = app
        self._manager = manager

    def lifespan(self):
        """Async context manager that runs the Streamable HTTP session manager."""
        return self._manager.run()


def build_mcp(gate: Gate, lookup: ToolLookup, vault: Vault, resolver: TokenResolver) -> McpMount:
    server = Server(
        "toolbox",
        version="0.1.0",
        instructions=INSTRUCTIONS,
        on_list_tools=lambda ctx, params: _list_tools(lookup, ctx),
        on_call_tool=lambda ctx, params: _call_tool(gate, lookup, vault, ctx, params),
    )
    # Stateless: the tool list depends on the bearer token, so there is no shared session.
    # JSON responses keep each POST self-contained. DNS-rebinding checks stay off so the
    # public Host behind Caddy is accepted; app.py mounts this app at /mcp.
    manager = StreamableHTTPSessionManager(
        app=server,
        json_response=True,
        stateless=True,
        security_settings=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return McpMount(_AuthApp(manager, resolver), manager)


class _AuthApp:
    """Require Authorization: Bearer <token> on every HTTP request and publish user_id."""

    def __init__(self, manager: StreamableHTTPSessionManager, resolver: TokenResolver):
        self._manager = manager
        self._resolver = resolver

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._manager.handle_request(scope, receive, send)
            return
        token = _bearer_token(scope)
        user_id = self._resolver.resolve(token) if token else None
        if not user_id:
            await _unauthorized(send)
            return
        scope = dict(scope)
        state = dict(scope.get("state") or {})
        state["user_id"] = user_id
        scope["state"] = state
        if scope.get("path") in ("", None):
            scope["path"] = "/"
        token_reset = _user_id.set(user_id)
        try:
            await self._manager.handle_request(scope, receive, send)
        finally:
            _user_id.reset(token_reset)


def _bearer_token(scope: Scope) -> str | None:
    for key, value in scope.get("headers") or []:
        if key.lower() == b"authorization":
            text = value.decode("latin-1").strip()
            scheme, _, token = text.partition(" ")
            if scheme.lower() == "bearer" and token.strip():
                return token.strip()
            return None
    return None


async def _unauthorized(send: Send) -> None:
    body = b'{"error":"invalid_token"}'
    await send(
        {
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"www-authenticate", b"Bearer"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


def _current_user(ctx: Any) -> str:
    user_id = _user_id.get()
    if user_id:
        return user_id
    request = getattr(ctx, "request", None)
    state = getattr(request, "state", None)
    user_id = getattr(state, "user_id", None) if state is not None else None
    if isinstance(user_id, str) and user_id:
        return user_id
    raise RuntimeError("toolbox request has no user_id")


async def _list_tools(lookup: ToolLookup, ctx: Any) -> types.ListToolsResult:
    user_id = _current_user(ctx)
    tools: list[types.Tool] = []
    for spec in lookup.tools_for(user_id):
        if spec.tool_class == "never" or spec.name in _BUILTIN:
            continue
        tools.append(_mcp_tool(spec))
    tools.extend(
        [
            types.Tool(
                name="vault_list",
                description=(
                    "List the user's vault handles and masks, such as card:visa. "
                    "Pass a handle into other tools. Never ask for a password or a card number."
                ),
                input_schema=_EMPTY_SCHEMA,
            ),
            types.Tool(
                name="ticket_status",
                description=(
                    "Read an approval ticket. After an act tool returns a ticket_id, tell the user "
                    "to approve on their phone, then poll this until the ticket is done."
                ),
                input_schema=_TICKET_SCHEMA,
            ),
            types.Tool(
                name="apps_list",
                description="List installed apps, the host each one may call, and their tool names.",
                input_schema=_EMPTY_SCHEMA,
            ),
        ]
    )
    return types.ListToolsResult(tools=tools)


def _mcp_tool(spec: ToolSpec) -> types.Tool:
    description = spec.description
    if spec.tool_class == "act":
        description += _ACT_NOTE
    schema = dict(spec.input_schema or _EMPTY_SCHEMA)
    schema.setdefault("type", "object")
    return types.Tool(name=spec.name, description=description, input_schema=schema)


async def _call_tool(gate: Gate, lookup: ToolLookup, vault: Vault, ctx: Any, params: Any) -> types.CallToolResult:
    user_id = _current_user(ctx)
    name = params.name
    args = dict(params.arguments or {})
    try:
        if name == "vault_list":
            data: Any = vault.list_masks(user_id)
        elif name == "ticket_status":
            ticket_id = args.get("ticket_id")
            if not ticket_id:
                return _error("ticket_status needs ticket_id")
            data = gate.ticket_status(user_id, str(ticket_id))
        elif name == "apps_list":
            data = _apps(lookup, user_id)
        else:
            data = await gate.call(user_id, name, args)
    except Exception as exc:
        return _error(str(exc))
    return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(data))])


def _apps(lookup: ToolLookup, user_id: str) -> list[dict[str, Any]]:
    toolsets = lookup.toolsets() if hasattr(lookup, "toolsets") else None
    if toolsets is not None:
        return [
            {
                "app": toolset.app,
                "host": toolset.host,
                "tools": [spec.name for spec in toolset.tools if spec.tool_class != "never"],
            }
            for toolset in toolsets
        ]
    grouped: dict[tuple[str, str], list[str]] = {}
    for spec in lookup.tools_for(user_id):
        if spec.tool_class == "never":
            continue
        try:
            toolset, _spec = lookup.find(spec.name)
        except KeyError:
            continue
        grouped.setdefault((toolset.app, toolset.host), []).append(spec.name)
    return [{"app": app, "host": host, "tools": names} for (app, host), names in grouped.items()]


def _error(message: str) -> types.CallToolResult:
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps({"status": "failed", "message": message}))],
        is_error=True,
    )
