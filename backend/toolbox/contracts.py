"""Shared contracts for the toolbox core (step A). See notes/10-build-plan.md section 4.

Every module codes against these types and protocols, so the four parts (MCP server,
runner, rules/tickets, deploy) can be built in parallel and wired together in app.py.
Do not change this file in a feature branch; ask the orchestrator.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

ToolClass = Literal["read", "act", "never"]
RunnerKind = Literal["http", "html", "browser", "python"]
TicketState = Literal["waiting", "approved", "rejected", "expired", "done", "failed"]


# ---------------------------------------------------------------- toolsets (4.1)

@dataclass
class ToolSpec:
    name: str                      # globally unique, prefixed by app: "oebb_search_connections"
    description: str
    tool_class: ToolClass          # "class" in toolset.json
    runner: RunnerKind
    script: str                    # file name inside the toolset folder, e.g. "search.py"
    input_schema: dict[str, Any]
    handles: list[str] = field(default_factory=list)   # vault handle kinds this tool may resolve, e.g. ["card", "addr"]


@dataclass
class Toolset:
    app: str                       # "oebb"
    host: str                      # the only host this toolset's tools may send secrets to
    login: str | None              # vault handle of the app login, e.g. "login:oebb"
    tools: list[ToolSpec]
    path: Path                     # folder holding toolset.json and the scripts


@dataclass
class ToolResult:
    data: Any                      # JSON-serialisable result for the agent
    summary: str                   # one line, shown in the log and on the phone


# ---------------------------------------------------------------- vault (owned by B; A uses a stub)

class Vault(Protocol):
    def list_masks(self, user_id: str) -> list[dict[str, str]]:
        """[{"handle": "card:visa", "kind": "card", "label": "Visa", "mask": "Visa •••• 4242"}]"""

    def secret(self, user_id: str, handle: str, host: str, ticket_id: str | None) -> str:
        """Plaintext for one handle. Raises PermissionError if not allowed (wrong host, act without ticket)."""

    def all_values(self, user_id: str) -> list[str]:
        """Every plaintext value of the user, used only by the scrubber."""


# ---------------------------------------------------------------- runner (4.2)

class ToolContext(Protocol):
    user_id: str
    host: str
    ticket_id: str | None

    def secret(self, handle: str) -> str: ...


class Runner(Protocol):
    async def run(self, toolset: Toolset, tool: ToolSpec, args: dict[str, Any],
                  user_id: str, ticket_id: str | None) -> ToolResult:
        """Load tool.script from toolset.path and call its `async def run(args, ctx) -> ToolResult|dict`."""


# ---------------------------------------------------------------- registry

class ToolLookup(Protocol):
    def tools_for(self, user_id: str) -> list[ToolSpec]: ...
    def find(self, tool_name: str) -> tuple[Toolset, ToolSpec]:
        """Raises KeyError if unknown."""


# ---------------------------------------------------------------- tickets (4.4) and rules

@dataclass
class Ticket:
    id: str
    user_id: str
    tool: str
    args_redacted: dict[str, Any]
    args_hash: str
    summary_for_phone: str
    state: TicketState
    created: float
    decided_at: float | None = None
    result_redacted: Any = None


class Gate(Protocol):
    """The single entry point the MCP server uses for every tool call."""

    async def call(self, user_id: str, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        """read  -> {"status": "done", "result": <scrubbed data>, "summary": str}
        act   -> {"status": "waiting", "ticket_id": str, "message": "Approve on your phone, then call ticket_status"}
        never -> {"status": "refused", "message": str}"""

    async def decide(self, user_id: str, ticket_id: str, approve: bool, args_hash: str) -> Ticket:
        """Called by the phone UI. On approve with matching hash: run the tool, store the scrubbed result."""

    def ticket_status(self, user_id: str, ticket_id: str) -> dict[str, Any]: ...

    def list_tickets(self, user_id: str, state: TicketState | None = None) -> list[Ticket]: ...

    def log(self, user_id: str, limit: int = 100) -> list[dict[str, Any]]: ...


# ---------------------------------------------------------------- agent auth (D replaces the default later)

class TokenResolver(Protocol):
    def resolve(self, bearer_token: str) -> str | None:
        """user_id for a valid agent token, else None."""
