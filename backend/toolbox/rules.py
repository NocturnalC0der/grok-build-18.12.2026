"""OWNER: agent G3 (branch a-rules). Rules, tickets, call log, scrubbing. Implements contracts.Gate.

Required API:
    class RulesGate:
        def __init__(self, lookup: ToolLookup, runner: Runner, vault: Vault, db_path: Path, ticket_ttl_s: int = 600): ...
        # plus every method of contracts.Gate
    In api.py:
    def build_api_router(gate: Gate, vault: Vault, ui_token: str) -> fastapi.APIRouter
        # GET /api/vault (masks), GET /api/tickets, POST /api/tickets/{id}/decide {"approve": bool, "args_hash": str},
        # GET /api/tickets/{id}, GET /api/log ; auth: "Authorization: Bearer <ui_token>" -> user "demo" (until B's sign-in)
"""
from __future__ import annotations

import hmac
import json
import time
from pathlib import Path
from typing import Any

from .calllog import CallLog
from .contracts import Ticket, ToolResult
from .db import connect
from .scrub import args_hash, redact_args, scrub, summary_for_phone
from .tickets import TicketStore

_APPROVE_MESSAGE = "Approve on your phone, then call ticket_status"


class RulesGate:
    def __init__(self, lookup: Any, runner: Any, vault: Any, db_path: Path, ticket_ttl_s: int = 600):
        self._lookup = lookup
        self._runner = runner
        self._vault = vault
        self._ttl = ticket_ttl_s
        db = connect(db_path)
        self._tickets = TicketStore(db)
        self._logbook = CallLog(db)

    async def call(self, user_id: str, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        try:
            toolset, tool = self._lookup.find(tool_name)
        except KeyError:
            message = f"unknown tool: {tool_name}"
            self._record(user_id, tool_name, "unknown", args, "error", message, None)
            return {"status": "error", "message": message}

        if tool.tool_class == "never":
            message = f"{tool_name} is refused"
            self._record(user_id, tool_name, "never", args, "refused", message, None)
            return {"status": "refused", "message": message}

        if tool.tool_class == "read":
            try:
                result = await self._runner.run(toolset, tool, args, user_id, None)
            except Exception as exc:
                message = self._scrub_text(user_id, str(exc))
                self._record(user_id, tool_name, "read", args, "error", message, None)
                return {"status": "error", "message": message}
            data, summary = self._scrubbed_result(user_id, result)
            self._record(user_id, tool_name, "read", args, "done", summary, None)
            return {"status": "done", "result": data, "summary": summary}

        if tool.tool_class == "act":
            try:
                digest = args_hash(tool.name, args)
                stored_args = json.loads(json.dumps(args))
            except (TypeError, ValueError) as exc:
                message = self._scrub_text(user_id, f"arguments are not JSON: {exc}")
                self._record(user_id, tool_name, "act", {}, "error", message, None)
                return {"status": "error", "message": message}
            redacted = self._safe_args(user_id, args)
            if not isinstance(redacted, dict):
                redacted = {}
            summary = self._scrub_text(user_id, summary_for_phone(toolset.app, tool.name, redacted))
            ticket = self._tickets.create(
                user_id, tool.name, stored_args, redacted, digest, summary,
            )
            self._record(user_id, tool_name, "act", args, "waiting", summary, ticket.id)
            return {
                "status": "waiting",
                "ticket_id": ticket.id,
                "summary_for_phone": summary,
                "message": _APPROVE_MESSAGE,
            }

        message = f"unknown class: {tool.tool_class}"
        self._record(user_id, tool_name, tool.tool_class, args, "error", message, None)
        return {"status": "error", "message": message}

    async def decide(self, user_id: str, ticket_id: str, approve: bool, args_hash: str) -> Ticket:
        ticket = self._tickets.get(ticket_id)
        if ticket is None:
            raise ValueError("unknown ticket")
        if ticket.user_id != user_id:
            raise PermissionError("wrong user")
        self._expire_if_needed(ticket)
        if ticket.state != "waiting":
            raise ValueError(f"ticket is {ticket.state}")
        if not approve:
            self._tickets.set_state(ticket_id, "rejected", time.time())
            self._record(
                user_id, ticket.tool, "act", ticket.args_redacted,
                "rejected", ticket.summary_for_phone, ticket_id,
            )
            return self._must_get(ticket_id)

        if not hmac.compare_digest(str(args_hash), ticket.args_hash):
            self._record(
                user_id, ticket.tool, "act", ticket.args_redacted,
                "refused", "hash mismatch", ticket_id,
            )
            raise ValueError("hash mismatch")

        self._tickets.set_state(ticket_id, "approved", time.time())
        raw = self._tickets.raw_args(ticket_id)
        try:
            toolset, tool = self._lookup.find(ticket.tool)
            result = await self._runner.run(toolset, tool, raw, user_id, ticket_id)
        except Exception as exc:
            message = self._scrub_text(user_id, str(exc))
            self._tickets.finish(ticket_id, "failed", {"error": message})
            self._record(user_id, ticket.tool, "act", raw, "failed", message, ticket_id)
            return self._must_get(ticket_id)

        data, summary = self._scrubbed_result(user_id, result)
        self._tickets.finish(ticket_id, "done", data)
        self._record(user_id, ticket.tool, tool.tool_class, raw, "done", summary, ticket_id)
        return self._must_get(ticket_id)

    def ticket_status(self, user_id: str, ticket_id: str) -> dict[str, Any]:
        ticket = self._require_owner(user_id, ticket_id)
        out: dict[str, Any] = {
            "id": ticket.id,
            "state": ticket.state,
            "summary_for_phone": ticket.summary_for_phone,
            "args_hash": ticket.args_hash,
        }
        if ticket.state == "done":
            out["result"] = ticket.result_redacted
        return out

    def list_tickets(self, user_id: str, state: str | None = None) -> list[Ticket]:
        tickets = self._tickets.list(user_id, None)
        for ticket in tickets:
            self._expire_if_needed(ticket)
        if state is None:
            return tickets
        return [ticket for ticket in tickets if ticket.state == state]

    def log(self, user_id: str, limit: int = 100) -> list[dict[str, Any]]:
        return self._logbook.list(user_id, limit)

    def _require_owner(self, user_id: str, ticket_id: str) -> Ticket:
        ticket = self._tickets.get(ticket_id)
        if ticket is None:
            raise ValueError("unknown ticket")
        if ticket.user_id != user_id:
            raise PermissionError("wrong user")
        self._expire_if_needed(ticket)
        return ticket

    def _must_get(self, ticket_id: str) -> Ticket:
        ticket = self._tickets.get(ticket_id)
        if ticket is None:
            raise RuntimeError("ticket disappeared")
        return ticket

    def _expire_if_needed(self, ticket: Ticket) -> None:
        if ticket.state == "waiting" and (time.time() - ticket.created) > self._ttl:
            decided = time.time()
            self._tickets.set_state(ticket.id, "expired", decided)
            ticket.state = "expired"
            ticket.decided_at = decided

    def _secrets(self, user_id: str) -> list[str]:
        return list(self._vault.all_values(user_id))

    def _safe_args(self, user_id: str, args: Any) -> Any:
        redacted = redact_args(args, self._vault.list_masks(user_id))
        return scrub(redacted, self._secrets(user_id))

    def _scrub_text(self, user_id: str, text: str) -> str:
        cleaned = scrub(text, self._secrets(user_id))
        return cleaned if isinstance(cleaned, str) else str(cleaned)

    def _scrubbed_result(self, user_id: str, result: Any) -> tuple[Any, str]:
        data, summary = _split_result(result)
        secrets = self._secrets(user_id)
        cleaned = scrub(data, secrets)
        summary_clean = scrub(summary, secrets)
        if not isinstance(summary_clean, str):
            summary_clean = json.dumps(summary_clean, default=str)
        return cleaned, summary_clean

    def _record(
        self,
        user_id: str,
        tool: str,
        tool_class: str,
        args: Any,
        status: str,
        summary: str,
        ticket_id: str | None,
    ) -> None:
        self._logbook.record(
            user_id,
            tool,
            tool_class,
            self._safe_args(user_id, args),
            status,
            self._scrub_text(user_id, summary),
            ticket_id,
        )


def _split_result(result: Any) -> tuple[Any, str]:
    if isinstance(result, ToolResult):
        summary = result.summary if isinstance(result.summary, str) else json.dumps(result.summary, default=str)
        return result.data, summary
    if isinstance(result, dict) and "data" in result:
        summary = result.get("summary", "")
        if not isinstance(summary, str):
            summary = json.dumps(summary, default=str)
        return result["data"], summary
    raise TypeError("runner returned an unexpected result")
