"""One row per tool call. Newest first. Args stored here are already redacted."""
from __future__ import annotations

import json
import time
from typing import Any

from .db import Database


class CallLog:
    def __init__(self, db: Database):
        self._db = db

    def record(
        self,
        user_id: str,
        tool: str,
        tool_class: str,
        args_redacted: Any,
        status: str,
        summary: str,
        ticket_id: str | None,
    ) -> None:
        self._db.execute(
            """
            INSERT INTO calls (time, user_id, tool, class, args_redacted, status, summary, ticket_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                time.time(),
                user_id,
                tool,
                tool_class,
                json.dumps(args_redacted),
                status,
                summary,
                ticket_id,
            ),
        )

    def list(self, user_id: str, limit: int = 100) -> list[dict[str, Any]]:
        rows = self._db.fetchall(
            """
            SELECT time, user_id, tool, class, args_redacted, status, summary, ticket_id
            FROM calls
            WHERE user_id = ?
            ORDER BY time DESC, id DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        return [
            {
                "time": row["time"],
                "user": row["user_id"],
                "tool": row["tool"],
                "class": row["class"],
                "args_redacted": json.loads(row["args_redacted"]),
                "status": row["status"],
                "summary": row["summary"],
                "ticket_id": row["ticket_id"],
            }
            for row in rows
        ]
