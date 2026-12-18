"""Plain HTTP agent API for a voice agent (Mazed).

Mazed calls tools as ordinary HTTP requests. This router exposes the same
tools as MCP, resolves the bearer token to a user, and adds one short
sentence ("say") the agent can speak. Real secrets stay inside the toolbox.

Mount with ``app.include_router(build_agent_router(...))``.
The router already carries the ``/agent`` prefix; do not add it again.
"""
from __future__ import annotations

import asyncio
import re
import time
from typing import Any

from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import JSONResponse

from .contracts import Gate, ToolLookup, TokenResolver, ToolSpec, Vault

_UNAUTHORIZED = "I'm not connected to your toolbox."
_ACT_NOTE = " [needs approval on the phone]"
_BUILTINS = ("vault_list", "ticket_status", "apps_list")
_TERMINAL = {"done", "rejected", "expired", "failed"}
_EMPTY_SCHEMA: dict[str, Any] = {"type": "object", "properties": {}}
_TICKET_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"ticket_id": {"type": "string"}},
    "required": ["ticket_id"],
}

_EURO = re.compile(r"€\s*(\d+)(?:[.,](\d{1,2}))?")
_MIDDOT = re.compile(r"\s*·\s*")
_MACHINE_ID = re.compile(r"\b(?:cart|ord|order|ticket)_[0-9a-fA-F]+\b")
_LONG_HEX = re.compile(r"\b[0-9a-fA-F]{16,}\b")
_EMPTY_ASSIGN = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*=(?=\s|,|$)")


def build_agent_router(
    gate: Gate,
    lookup: ToolLookup,
    vault: Vault,
    resolver: TokenResolver,
) -> APIRouter:
    router = APIRouter(prefix="/agent")

    def identify(authorization: str | None) -> str | JSONResponse:
        token = _bearer(authorization)
        try:
            user_id = resolver.resolve(token) if token else None
        except Exception:
            user_id = None
        if not isinstance(user_id, str) or not user_id:
            return JSONResponse(
                status_code=401,
                content={"error": "unauthorized", "say": _UNAUTHORIZED},
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user_id

    def spoken(user_id: str, text: str, limit: int = 25) -> str:
        return _scrub_say(vault, user_id, _cap(_speakable(text), limit))

    def finish(user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = _annotate(payload)
        body["say"] = spoken(user_id, _say_for(body))
        return body

    @router.get("/tools")
    async def list_tools(authorization: str | None = Header(default=None)) -> Any:
        user_id = identify(authorization)
        if isinstance(user_id, JSONResponse):
            return user_id
        tools = _visible_tools(lookup, user_id)
        return {
            "tools": tools,
            "say": spoken(user_id, f"You have {len(tools)} tools. Tell me what you want to do."),
        }

    @router.post("/tools/{name}")
    async def call_tool(
        name: str,
        request: Request,
        authorization: str | None = Header(default=None),
        wait: float | None = Query(default=None),
    ) -> Any:
        user_id = identify(authorization)
        if isinstance(user_id, JSONResponse):
            return user_id
        args = await _json_args(request)
        if isinstance(args, JSONResponse):
            return args

        if name == "vault_list":
            return _vault_body(vault, user_id, spoken)
        if name == "apps_list":
            return _apps_body(lookup, user_id, spoken)
        if name == "ticket_status":
            ticket_id = args.get("ticket_id")
            return _ticket_response(
                gate, user_id, "" if ticket_id is None else str(ticket_id), spoken,
            )

        try:
            lookup.find(name)
        except KeyError:
            return JSONResponse(
                status_code=404,
                content={"error": "unknown_tool", "say": f"I don't have a tool called {name}."},
            )

        try:
            payload = await gate.call(user_id, name, args)
        except Exception as exc:
            payload = {"status": "error", "message": _one_line(exc)}
        if not isinstance(payload, dict):
            payload = {"status": "error", "message": "empty tool response"}

        wait_s = _wait_seconds(wait)
        if wait_s and payload.get("status") == "waiting" and payload.get("ticket_id"):
            payload = await _poll(gate, user_id, payload, wait_s)
        return finish(user_id, payload)

    @router.get("/tickets/{ticket_id}")
    async def read_ticket(
        ticket_id: str,
        authorization: str | None = Header(default=None),
    ) -> Any:
        user_id = identify(authorization)
        if isinstance(user_id, JSONResponse):
            return user_id
        return _ticket_response(gate, user_id, ticket_id, spoken)

    return router


def _bearer(header: str | None) -> str | None:
    if not header:
        return None
    scheme, _, token = header.strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _visible_tools(lookup: ToolLookup, user_id: str) -> list[dict[str, Any]]:
    tools: list[dict[str, Any]] = []
    for spec in lookup.tools_for(user_id):
        if spec.tool_class == "never" or spec.name in _BUILTINS:
            continue
        tools.append(_tool_entry(spec))
    tools.extend(
        [
            _builtin_entry(
                "vault_list",
                "List saved items by label and handle, such as card:visa. "
                "Pass a handle into other tools. Never ask for a password or a card number.",
                _EMPTY_SCHEMA,
            ),
            _builtin_entry(
                "ticket_status",
                "Read an approval ticket. After an act tool returns a ticket, tell the user "
                "to approve it, then check this until it is done.",
                _TICKET_SCHEMA,
            ),
            _builtin_entry(
                "apps_list",
                "List installed apps, the host each one may call, and their tool names.",
                _EMPTY_SCHEMA,
            ),
        ]
    )
    return tools


def _tool_entry(spec: ToolSpec) -> dict[str, Any]:
    description = spec.description or ""
    if spec.tool_class == "act":
        description += _ACT_NOTE
    schema = spec.input_schema if isinstance(spec.input_schema, dict) else dict(_EMPTY_SCHEMA)
    return _builtin_entry(spec.name, description, schema, spec.tool_class)


def _builtin_entry(
    name: str,
    description: str,
    schema: dict[str, Any],
    tool_class: str = "read",
) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "class": tool_class,
        "input_schema": schema,
        "url": f"/agent/tools/{name}",
    }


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


def _apps_body(lookup: ToolLookup, user_id: str, spoken) -> dict[str, Any]:
    apps = _apps(lookup, user_id)
    names = [item["app"] for item in apps]
    listed = ", ".join(names) if names else "none"
    return {
        "status": "done",
        "result": apps,
        "say": spoken(user_id, f"You have {len(names)} apps: {listed}."),
    }


def _vault_body(vault: Vault, user_id: str, spoken) -> dict[str, Any]:
    masks = vault.list_masks(user_id)
    labels: list[str] = []
    for item in masks:
        label = item.get("label") if isinstance(item, dict) else None
        if isinstance(label, str) and label.strip():
            labels.append(label.strip())
    listed = ", ".join(labels) if labels else "none"
    return {
        "status": "done",
        "result": masks,
        "say": spoken(user_id, f"You have {len(labels)} saved items: {listed}."),
    }


def _ticket_response(gate: Gate, user_id: str, ticket_id: str, spoken) -> dict[str, Any]:
    if not ticket_id.strip():
        return {
            "status": "error",
            "message": "ticket_status needs ticket_id",
            "say": spoken(user_id, "That didn't work: I need a ticket reference."),
        }
    try:
        payload = gate.ticket_status(user_id, ticket_id)
    except Exception as exc:
        return {
            "status": "error",
            "message": _one_line(exc),
            "say": spoken(user_id, f"That didn't work: {_one_line(exc)}."),
        }
    if not isinstance(payload, dict):
        payload = {"status": "error", "message": "empty ticket response"}
    body = _annotate(payload)
    body["say"] = spoken(user_id, _say_for(body))
    return body


async def _poll(gate: Gate, user_id: str, payload: dict[str, Any], wait_s: float) -> dict[str, Any]:
    ticket_id = str(payload["ticket_id"])
    deadline = time.monotonic() + wait_s
    latest = payload
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        await asyncio.sleep(min(1.0, remaining))
        try:
            status = gate.ticket_status(user_id, ticket_id)
        except Exception as exc:
            return {"status": "error", "ticket_id": ticket_id, "message": _one_line(exc)}
        if isinstance(status, dict):
            latest = status
        if str(latest.get("state") or "") in _TERMINAL:
            break
    return latest


async def _json_args(request: Request) -> dict[str, Any] | JSONResponse:
    raw = await request.body()
    if not raw or not raw.strip():
        return {}
    try:
        import json
        data = json.loads(raw)
    except Exception:
        return JSONResponse(
            status_code=400,
            content={"error": "bad_request", "say": "That didn't work: I could not read that request."},
        )
    if not isinstance(data, dict):
        return JSONResponse(
            status_code=400,
            content={"error": "bad_request", "say": "That didn't work: the tool arguments must be an object."},
        )
    return data


def _wait_seconds(wait: float | None) -> float:
    if wait is None:
        return 0.0
    try:
        value = float(wait)
    except (TypeError, ValueError):
        return 0.0
    if value != value or value <= 0:  # NaN or non-positive
        return 0.0
    return min(value, 25.0)


def _annotate(payload: dict[str, Any]) -> dict[str, Any]:
    body = dict(payload)
    if "status" in body and "state" not in body:
        body["state"] = body["status"]
    if "status" not in body and "state" in body:
        body["status"] = body["state"]
    if "ticket_id" not in body and isinstance(body.get("id"), str):
        body["ticket_id"] = body["id"]
    return body


def _say_for(payload: dict[str, Any]) -> str:
    status = str(payload.get("status") or payload.get("state") or "")
    if status == "done":
        summary = payload.get("summary_for_phone") if payload.get("ticket_id") else payload.get("summary")
        if not isinstance(summary, str):
            summary = str(payload.get("summary") or payload.get("summary_for_phone") or "")
        core = _result_speech(payload.get("result"), summary)
        if payload.get("ticket_id"):
            return f"Done. {core}"
        return core
    if status == "waiting" or status == "approved":
        summary = str(payload.get("summary_for_phone") or payload.get("summary") or "")
        parts = [p.strip() for p in summary.split("·")]
        tool = parts[1] if len(parts) > 1 else ""
        words = tool.split("_")
        if words and words[0] in ("oebb", "shop", "echo"):
            app = {"oebb": "ÖBB", "shop": "shop", "echo": "test"}[words[0]]
            words = words[1:]
            action = f"the {app} {' '.join(words)}".strip()
        else:
            action = "that"
        return f"I've sent {action} to your approval page. Tell me when you've approved it."
    if status == "rejected":
        return "You rejected that, so I didn't do it."
    if status == "expired":
        return "That approval timed out."
    if status == "refused":
        return "I'm not allowed to do that."
    message = _one_line(payload.get("message") or "something went wrong")
    return f"That didn't work: {message}."


def _result_speech(result: Any, summary: str) -> str:
    if isinstance(result, dict):
        say = result.get("say")
        if isinstance(say, str) and say.strip():
            return _speakable(say)
    return _speakable(summary)


def _speakable(text: str) -> str:
    def euro(match: re.Match[str]) -> str:
        whole, cents = match.group(1), match.group(2)
        if cents:
            return f"{int(whole)} euros {int(cents)}"
        return f"{int(whole)} euros"

    spoken = _EURO.sub(euro, text)
    spoken = spoken.replace("€", " euros ")
    spoken = _MIDDOT.sub(", ", spoken)
    spoken = spoken.replace("·", ", ")
    spoken = spoken.replace("•", " ")
    spoken = _MACHINE_ID.sub(" ", spoken)
    spoken = _LONG_HEX.sub(lambda match: "reference " + match.group(0)[-4:], spoken)
    spoken = _EMPTY_ASSIGN.sub(" ", spoken)
    spoken = spoken.replace("=", " ")
    spoken = re.sub(r"\s+", " ", spoken)
    spoken = re.sub(r"\s+,", ",", spoken)
    spoken = re.sub(r"(,\s*)+", ", ", spoken)
    return spoken.strip(" ,")


def _fit(prefix: str, middle: str, suffix: str, limit: int = 25) -> str:
    pre = prefix.split()
    suf = suffix.split()
    room = max(limit - len(pre) - len(suf), 0)
    mid = middle.split()[:room]
    return " ".join(pre + mid + suf)


def _cap(text: str, limit: int = 25) -> str:
    words = text.split()
    if len(words) <= limit:
        cleaned = text.strip()
    else:
        cleaned = " ".join(words[:limit]).rstrip(",;:")
    if cleaned and cleaned[-1] not in ".!?":
        cleaned += "."
    return cleaned


def _scrub_say(vault: Vault, user_id: str, text: str) -> str:
    try:
        secrets = vault.all_values(user_id)
    except Exception:
        return text
    for secret in sorted(
        (item for item in secrets if isinstance(item, str) and len(item) >= 4),
        key=len,
        reverse=True,
    ):
        text = text.replace(secret, "redacted")
    return text


def _one_line(value: Any) -> str:
    text = str(value or "").strip().splitlines()[0] if str(value or "").strip() else "something went wrong"
    lowered = text.lower()
    if "traceback" in lowered or ".py" in lowered or "/users/" in lowered:
        text = "something went wrong"
    text = _speakable(text).rstrip(".")
    return " ".join(text.split()[:12]) or "something went wrong"
