"""OWNER: B (branch b-vault-ui). Phone API: auth, vault, tickets, agents, log."""
from __future__ import annotations

import hmac
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from auth.store import TokenStore

from . import config
from .contracts import Gate, Vault
from .users import SESSION_COOKIE, UserStore


class DecideBody(BaseModel):
    approve: bool
    args_hash: str


class AuthBody(BaseModel):
    email: str
    password: str


class VaultPutBody(BaseModel):
    kind: str = Field(description="addr | card | login")
    label: str
    value: str
    host: str | None = None
    handle: str | None = None


def ticket_json(ticket: Any) -> dict[str, Any]:
    """What the phone sees. args_hash is included so it can approve. Raw args are not."""
    body: dict[str, Any] = {
        "id": ticket.id,
        "user_id": ticket.user_id,
        "tool": ticket.tool,
        "args_redacted": ticket.args_redacted,
        "args_hash": ticket.args_hash,
        "summary_for_phone": ticket.summary_for_phone,
        "state": ticket.state,
        "created": ticket.created,
        "decided_at": ticket.decided_at,
    }
    if ticket.state == "done":
        body["result"] = ticket.result_redacted
    return body


def _side_by_side(entry: dict[str, Any], masks: list[dict[str, str]]) -> dict[str, Any]:
    """Demo closing shot: agent column = handles; site column = masks (plaintext never shown on phone)."""
    by_handle = {m["handle"]: m["mask"] for m in masks}
    by_mask = {m["mask"]: m["handle"] for m in masks}
    args = entry.get("args_redacted") or {}
    agent_view: dict[str, Any] = {}
    site_view: dict[str, Any] = {}
    if isinstance(args, dict):
        for key, value in args.items():
            if isinstance(value, str) and value in by_handle:
                agent_view[key] = value
                site_view[key] = by_handle[value]
            elif isinstance(value, str) and value in by_mask:
                agent_view[key] = by_mask[value]
                site_view[key] = value
            else:
                agent_view[key] = value
                site_view[key] = value
    return {
        **entry,
        "agent_saw": agent_view,
        "site_got": site_view,
    }


def build_api_router(
    gate: Gate,
    vault: Vault,
    users: UserStore,
    tokens: TokenStore,
    ui_token: str,
) -> APIRouter:
    router = APIRouter()

    def current_user(request: Request) -> str:
        # 1) Session cookie from phone sign-in
        user = users.resolve_session(request.cookies.get(SESSION_COOKIE))
        if user is not None:
            return user.id
        # 2) Legacy phone bearer (smoke / deploy)
        header = request.headers.get("authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme.lower() == "bearer" and ui_token and hmac.compare_digest(token, ui_token):
            return "demo"
        if ui_token:
            raise HTTPException(status_code=401, detail="unauthorized")
        # 3) Open local mode (no TOOLBOX_UI_TOKEN)
        return "demo"

    failures: dict[str, list[float]] = {}

    def throttle(request: Request) -> str:
        ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "?")
        recent = [t for t in failures.get(ip, []) if t > time.time() - 600]
        failures[ip] = recent
        if len(recent) >= 10:
            raise HTTPException(status_code=429, detail="too many attempts, try again in 10 minutes")
        return ip

    @router.get("/api/auth/options")
    def auth_options() -> dict[str, bool]:
        return {"signup": config.SIGNUP}

    @router.post("/api/auth/signup")
    def signup(body: AuthBody, response: Response) -> dict[str, str]:
        if not config.SIGNUP:
            raise HTTPException(status_code=403, detail="sign-up is closed on this server")
        try:
            user = users.signup(body.email, body.password)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        token = users.create_session(user.id)
        response.set_cookie(
            SESSION_COOKIE,
            token,
            httponly=True,
            samesite="lax",
            secure=config.SECURE_COOKIE,
            max_age=60 * 60 * 24 * 14,
            path="/",
        )
        return {"user_id": user.id, "email": user.email}

    @router.post("/api/auth/login")
    def login(body: AuthBody, request: Request, response: Response) -> dict[str, str]:
        ip = throttle(request)
        try:
            user = users.login(body.email, body.password)
        except ValueError as exc:
            failures.setdefault(ip, []).append(time.time())
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        token = users.create_session(user.id)
        response.set_cookie(
            SESSION_COOKIE,
            token,
            httponly=True,
            samesite="lax",
            secure=config.SECURE_COOKIE,
            max_age=60 * 60 * 24 * 14,
            path="/",
        )
        return {"user_id": user.id, "email": user.email}

    @router.post("/api/auth/logout")
    def logout(request: Request, response: Response) -> dict[str, bool]:
        users.destroy_session(request.cookies.get(SESSION_COOKIE))
        response.delete_cookie(SESSION_COOKIE, path="/")
        return {"ok": True}

    @router.get("/api/auth/me")
    def me(request: Request) -> dict[str, str]:
        user = users.resolve_session(request.cookies.get(SESSION_COOKIE))
        if user is not None:
            return {"user_id": user.id, "email": user.email}
        header = request.headers.get("authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme.lower() == "bearer" and ui_token and hmac.compare_digest(token, ui_token):
            return {"user_id": "demo", "email": "demo@toolbox.local"}
        raise HTTPException(status_code=401, detail="unauthorized")

    @router.get("/api/vault")
    def api_vault(request: Request) -> list[dict[str, str]]:
        return vault.list_masks(current_user(request))

    @router.post("/api/vault")
    def api_vault_put(body: VaultPutBody, request: Request) -> dict[str, str]:
        uid = current_user(request)
        put = getattr(vault, "put", None)
        if put is None:
            raise HTTPException(status_code=501, detail="vault is read-only stub")
        try:
            return put(uid, body.kind, body.label, body.value, host=body.host, handle=body.handle)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/api/tickets")
    def api_tickets(request: Request, state: str | None = None) -> list[dict[str, Any]]:
        return [ticket_json(t) for t in gate.list_tickets(current_user(request), state)]

    @router.get("/api/tickets/{ticket_id}")
    def api_ticket(ticket_id: str, request: Request) -> dict[str, Any]:
        uid = current_user(request)
        try:
            return gate.ticket_status(uid, ticket_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/api/tickets/{ticket_id}/decide")
    async def api_decide(ticket_id: str, body: DecideBody, request: Request) -> dict[str, Any]:
        uid = current_user(request)
        try:
            ticket = await gate.decide(uid, ticket_id, body.approve, body.args_hash)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            code = 404 if str(exc) == "unknown ticket" else 400
            raise HTTPException(status_code=code, detail=str(exc)) from exc
        return ticket_json(ticket)

    @router.get("/api/log")
    def api_log(request: Request, limit: int = 100) -> list[dict[str, Any]]:
        uid = current_user(request)
        masks = vault.list_masks(uid)
        return [_side_by_side(row, masks) for row in gate.log(uid, limit)]

    @router.get("/api/agents")
    def api_agents(request: Request) -> list[dict[str, str]]:
        return tokens.list_for_user(current_user(request))

    @router.post("/api/agents/token")
    def api_agents_issue(request: Request) -> dict[str, str]:
        uid = current_user(request)
        raw = tokens.issue(uid)
        return {
            "token": raw,
            "mcp_url": f"{config.PUBLIC_URL.rstrip('/')}/mcp",
            "id": __import__("hashlib").sha256(raw.encode()).hexdigest()[:12],
        }

    @router.delete("/api/agents/{token_id}")
    def api_agents_revoke(token_id: str, request: Request) -> dict[str, bool]:
        ok = tokens.revoke_by_id(current_user(request), token_id)
        if not ok:
            raise HTTPException(status_code=404, detail="token not found")
        return {"ok": True}

    return router
