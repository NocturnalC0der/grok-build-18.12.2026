"""OWNER: agent G3 (branch a-rules). Phone API. See notes in rules.py."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from .contracts import Gate, Ticket, Vault


class DecideBody(BaseModel):
    approve: bool
    args_hash: str


def ticket_json(ticket: Ticket) -> dict[str, Any]:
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


def build_api_router(gate: Gate, vault: Vault, ui_token: str) -> APIRouter:
    router = APIRouter()

    def user_id(request: Request) -> str:
        if not ui_token:
            return "demo"
        header = request.headers.get("authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme.lower() == "bearer" and token == ui_token:
            return "demo"
        raise HTTPException(status_code=401, detail="unauthorized")

    @router.get("/api/vault")
    def api_vault(request: Request) -> list[dict[str, str]]:
        return vault.list_masks(user_id(request))

    @router.get("/api/tickets")
    def api_tickets(request: Request, state: str | None = None) -> list[dict[str, Any]]:
        return [ticket_json(t) for t in gate.list_tickets(user_id(request), state)]

    @router.get("/api/tickets/{ticket_id}")
    def api_ticket(ticket_id: str, request: Request) -> dict[str, Any]:
        uid = user_id(request)
        try:
            return gate.ticket_status(uid, ticket_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/api/tickets/{ticket_id}/decide")
    async def api_decide(ticket_id: str, body: DecideBody, request: Request) -> dict[str, Any]:
        uid = user_id(request)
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
        return gate.log(user_id(request), limit)

    return router
