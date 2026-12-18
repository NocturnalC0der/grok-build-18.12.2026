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
