"""Ticket rows. Raw args stay in args_json and are never copied onto the Ticket object."""
from __future__ import annotations

import json
import time
import uuid
from typing import Any

from .contracts import Ticket, TicketState
from .db import Database


def _loads(text: str | None) -> Any:
    if text is None:
        return None
    return json.loads(text)


def _ticket_from_row(row: Any) -> Ticket:
    return Ticket(
        id=row["id"],
        user_id=row["user_id"],
        tool=row["tool"],
        args_redacted=_loads(row["args_redacted"]),
        args_hash=row["args_hash"],
        summary_for_phone=row["summary_for_phone"],
        state=row["state"],
        created=row["created"],
        decided_at=row["decided_at"],
        result_redacted=_loads(row["result_redacted"]),
    )


_TICKET_COLS = (
    "id, user_id, tool, args_redacted, args_hash, summary_for_phone, "
    "state, created, decided_at, result_redacted"
)


class TicketStore:
    def __init__(self, db: Database):
        self._db = db

    def create(
        self,
        user_id: str,
        tool: str,
        args: dict[str, Any],
        args_redacted: dict[str, Any],
        args_hash: str,
        summary_for_phone: str,
    ) -> Ticket:
        ticket_id = uuid.uuid4().hex
        created = time.time()
        self._db.execute(
            """
            INSERT INTO tickets (
                id, user_id, tool, args_json, args_redacted, args_hash,
                summary_for_phone, state, created
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'waiting', ?)
            """,
            (
                ticket_id,
                user_id,
                tool,
                json.dumps(args),
                json.dumps(args_redacted),
                args_hash,
                summary_for_phone,
                created,
            ),
        )
        ticket = self.get(ticket_id)
        if ticket is None:
            raise RuntimeError("ticket insert failed")
        return ticket

    def get(self, ticket_id: str) -> Ticket | None:
        row = self._db.fetchone(
            f"SELECT {_TICKET_COLS} FROM tickets WHERE id = ?",
            (ticket_id,),
        )
        return _ticket_from_row(row) if row else None

    def raw_args(self, ticket_id: str) -> dict[str, Any]:
        row = self._db.fetchone("SELECT args_json FROM tickets WHERE id = ?", (ticket_id,))
        if row is None:
            raise ValueError("unknown ticket")
        args = json.loads(row["args_json"])
        if not isinstance(args, dict):
            raise ValueError("stored args are not an object")
        return args

    def list(self, user_id: str, state: TicketState | None = None) -> list[Ticket]:
        if state is None:
            rows = self._db.fetchall(
                f"SELECT {_TICKET_COLS} FROM tickets WHERE user_id = ? ORDER BY created DESC",
                (user_id,),
            )
        else:
            rows = self._db.fetchall(
                f"SELECT {_TICKET_COLS} FROM tickets WHERE user_id = ? AND state = ? ORDER BY created DESC",
                (user_id, state),
            )
        return [_ticket_from_row(row) for row in rows]

    def set_state(self, ticket_id: str, state: TicketState, decided_at: float | None) -> None:
        self._db.execute(
            "UPDATE tickets SET state = ?, decided_at = ? WHERE id = ?",
            (state, decided_at, ticket_id),
        )

    def finish(self, ticket_id: str, state: TicketState, result_redacted: Any) -> None:
        self._db.execute(
            "UPDATE tickets SET state = ?, result_redacted = ? WHERE id = ?",
            (state, json.dumps(result_redacted), ticket_id),
        )
