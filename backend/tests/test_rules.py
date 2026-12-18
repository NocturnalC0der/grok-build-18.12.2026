"""Rules gate, tickets, scrubbing and the phone API. Echo toolset + StubVault, no network."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from toolbox.api import build_api_router
from toolbox.contracts import ToolResult, ToolSpec, Toolset
from toolbox.rules import RulesGate
from toolbox.scrub import args_hash, scrub
from toolbox.vault_stub import StubVault

PAN = "4242424242424242"
ADDRESS = "Testgasse 1, 1010 Wien"
ECHO = Path(__file__).resolve().parents[1] / "toolsets" / "echo"


def load_echo() -> Toolset:
    raw = json.loads((ECHO / "toolset.json").read_text())
    tools = [
        ToolSpec(
            name=t["name"],
            description=t["description"],
            tool_class=t["class"],
            runner=t["runner"],
            script=t["script"],
            input_schema=t["input_schema"],
            handles=t.get("handles", []),
        )
        for t in raw["tools"]
    ]
    return Toolset(
        app=raw["app"], host=raw["host"], login=raw["login"], tools=tools, path=ECHO,
    )


class EchoLookup:
    def __init__(self, toolset: Toolset):
        self.toolset = toolset
        self._by_name = {tool.name: tool for tool in toolset.tools}

    def tools_for(self, user_id: str) -> list[ToolSpec]:
        return list(self.toolset.tools)

    def find(self, tool_name: str) -> tuple[Toolset, ToolSpec]:
        try:
            return self.toolset, self._by_name[tool_name]
        except KeyError:
            raise KeyError(tool_name) from None


class _Ctx:
    def __init__(self, vault: StubVault, user_id: str, host: str, ticket_id: str | None):
        self.user_id = user_id
        self.host = host
        self.ticket_id = ticket_id
        self._vault = vault

    def secret(self, handle: str) -> str:
        return self._vault.secret(self.user_id, handle, self.host, self.ticket_id)


class EchoRunner:
    """Loads the echo scripts and calls run(args, ctx), the same way the real runner will."""

    def __init__(self, vault: StubVault):
        self.vault = vault
        self.calls: list[dict] = []
        self._mods: dict[Path, object] = {}

    def _load(self, path: Path):
        mod = self._mods.get(path)
        if mod is None:
            spec = importlib.util.spec_from_file_location(f"echo_{path.stem}", path)
            if spec is None or spec.loader is None:
                raise RuntimeError(f"cannot load {path}")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self._mods[path] = mod
        return mod

    async def run(self, toolset, tool, args, user_id, ticket_id):
        self.calls.append({"tool": tool.name, "ticket_id": ticket_id})
        mod = self._load(toolset.path / tool.script)
        raw = await mod.run(args, _Ctx(self.vault, user_id, toolset.host, ticket_id))
        return ToolResult(data=raw["data"], summary=raw["summary"])


def build(tmp_path: Path, ttl: int = 600, runner=None, lookup=None):
    vault = StubVault()
    toolset = load_echo()
    lookup = lookup or EchoLookup(toolset)
    runner = runner or EchoRunner(vault)
    db = tmp_path / "toolbox.sqlite"
    gate = RulesGate(lookup, runner, vault, db, ttl)
    return gate, runner, vault, db


def test_scrub_and_args_hash():
    src = {"a": f"xx {PAN} yy", "b": ["AB", "keep"]}
    out = scrub(src, [PAN, "AB", "yy"])
    assert out == {"a": "xx [redacted] yy", "b": ["AB", "keep"]}
    assert src["a"] == f"xx {PAN} yy"
    payload = json.dumps(
        {"tool": "echo_pay", "args": {"amount_eur": 1, "card": "card:visa"}},
        sort_keys=True,
        separators=(",", ":"),
    )
    assert args_hash("echo_pay", {"card": "card:visa", "amount_eur": 1}) == hashlib.sha256(
        payload.encode()
    ).hexdigest()


async def test_read_runs_and_scrubs(tmp_path):
    gate, runner, _vault, db = build(tmp_path)
    message = f"card {PAN} at {ADDRESS}"
    res = await gate.call("demo", "echo_read", {"message": message})
    assert res["status"] == "done"
    assert res["result"] == {"echo": "card [redacted] at [redacted]"}
    assert PAN not in json.dumps(res)
    assert ADDRESS not in json.dumps(res)
    assert runner.calls == [{"tool": "echo_read", "ticket_id": None}]
    assert PAN.encode() not in db.read_bytes()
    assert gate.log("demo")[0]["status"] == "done"


async def test_read_error_is_scrubbed(tmp_path):
    toolset = load_echo()

    class Boom:
        async def run(self, toolset, tool, args, user_id, ticket_id):
            raise RuntimeError(f"boom {PAN}")

    gate, _runner, _vault, db = build(tmp_path, runner=Boom(), lookup=EchoLookup(toolset))
    res = await gate.call("demo", "echo_read", {"message": "hi"})
    assert res["status"] == "error"
    assert PAN not in res["message"]
    assert "[redacted]" in res["message"]
    assert PAN.encode() not in db.read_bytes()


async def test_act_waits_until_approved_with_matching_hash(tmp_path):
    gate, runner, _vault, db = build(tmp_path)
    args = {"amount_eur": 12.9, "card": "card:visa"}
    res = await gate.call("demo", "echo_pay", args)
    assert res["status"] == "waiting"
    assert res["message"] == "Approve on your phone, then call ticket_status"
    assert "Visa •••• 4242" in res["summary_for_phone"]
    assert "card:visa" not in res["summary_for_phone"]
    assert runner.calls == []
    status = gate.ticket_status("demo", res["ticket_id"])
    assert status["state"] == "waiting"
    assert "result" not in status
    assert status["args_hash"] == args_hash("echo_pay", args)

    decided = await gate.decide("demo", res["ticket_id"], True, status["args_hash"])
    assert decided.state == "done"
    assert decided.result_redacted == {"paid_eur": 12.9, "card_used": "[redacted]"}
    assert PAN not in json.dumps(decided.result_redacted)
    assert runner.calls == [{"tool": "echo_pay", "ticket_id": res["ticket_id"]}]
    done = gate.ticket_status("demo", res["ticket_id"])
    assert done["result"]["card_used"] == "[redacted]"
    assert PAN.encode() not in db.read_bytes()
    blob = db.read_bytes()
    assert b"card:visa" in blob  # raw args stay server-side for the approved run


async def test_wrong_hash_does_not_run(tmp_path):
    gate, runner, _vault, _db = build(tmp_path)
    res = await gate.call("demo", "echo_pay", {"amount_eur": 1, "card": "card:visa"})
    with pytest.raises(ValueError, match="hash mismatch"):
        await gate.decide("demo", res["ticket_id"], True, "0" * 64)
    assert runner.calls == []
    assert gate.ticket_status("demo", res["ticket_id"])["state"] == "waiting"


async def test_reject_and_wrong_user(tmp_path):
    gate, runner, _vault, _db = build(tmp_path)
    res = await gate.call("demo", "echo_pay", {"amount_eur": 1, "card": "card:visa"})
    with pytest.raises(PermissionError):
        await gate.decide("other", res["ticket_id"], True, "0" * 64)
    assert runner.calls == []
    rejected = await gate.decide("demo", res["ticket_id"], False, "nope")
    assert rejected.state == "rejected"
    assert runner.calls == []
    with pytest.raises(ValueError):
        await gate.decide("demo", res["ticket_id"], True, rejected.args_hash)


async def test_never_is_refused_and_log_is_newest_first(tmp_path):
    gate, runner, _vault, db = build(tmp_path)
    res = await gate.call("demo", "echo_delete_everything", {"message": PAN})
    assert res["status"] == "refused"
    assert runner.calls == []
    rows = gate.log("demo")
    assert rows
    assert rows[0]["tool"] == "echo_delete_everything"
    assert rows[0]["class"] == "never"
    assert rows[0]["status"] == "refused"
    assert PAN not in json.dumps(rows)
    assert rows == sorted(rows, key=lambda row: (row["time"],), reverse=True)
    assert PAN.encode() not in db.read_bytes()


async def test_unknown_tool_and_expired_ticket(tmp_path):
    gate, runner, _vault, _db = build(tmp_path, ttl=-1)
    missing = await gate.call("demo", "no_such_tool", {})
    assert missing["status"] == "error"
    res = await gate.call("demo", "echo_pay", {"amount_eur": 1, "card": "card:visa"})
    assert gate.ticket_status("demo", res["ticket_id"])["state"] == "expired"
    with pytest.raises(ValueError, match="expired"):
        await gate.decide("demo", res["ticket_id"], True, "0" * 64)
    assert runner.calls == []


def test_phone_api_lists_and_decides(tmp_path):
    import asyncio

    from auth.store import TokenStore

    from toolbox.db import connect
    from toolbox.users import UserStore

    gate, runner, vault, _db = build(tmp_path)
    waiting = asyncio.run(
        gate.call("demo", "echo_pay", {"amount_eur": 3, "card": "card:visa"})
    )
    users = UserStore(connect(tmp_path / "users.sqlite"))
    users.ensure_demo("demo")
    tokens = TokenStore(tmp_path / "agents.sqlite")
    app = FastAPI()
    app.include_router(build_api_router(gate, vault, users, tokens, "phone-token"))
    with TestClient(app) as client:
        assert client.get("/api/tickets").status_code == 401
        headers = {"Authorization": "Bearer phone-token"}
        listed = client.get("/api/tickets", headers=headers)
        assert listed.status_code == 200
        body = listed.json()
        assert body[0]["id"] == waiting["ticket_id"]
        assert body[0]["state"] == "waiting"
        assert "args_hash" in body[0]
        assert "args_json" not in body[0]
        assert "card:visa" not in listed.text
        assert PAN not in listed.text
        masks = client.get("/api/vault", headers=headers)
        assert masks.status_code == 200
        assert any(item["handle"] == "card:visa" for item in masks.json())
        assert PAN not in masks.text
        bad = client.post(
            f"/api/tickets/{body[0]['id']}/decide",
            headers=headers,
            json={"approve": True, "args_hash": "0" * 64},
        )
        assert bad.status_code == 400
        assert "hash mismatch" in bad.text
        ok = client.post(
            f"/api/tickets/{body[0]['id']}/decide",
            headers=headers,
            json={"approve": True, "args_hash": body[0]["args_hash"]},
        )
        assert ok.status_code == 200
        decided = ok.json()
        assert decided["state"] == "done"
        assert decided["result"]["card_used"] == "[redacted]"
        assert "args_json" not in decided
        assert PAN not in ok.text
        log = client.get("/api/log", headers=headers)
        assert log.status_code == 200
        assert log.json()
        assert PAN not in log.text
    assert runner.calls == [{"tool": "echo_pay", "ticket_id": waiting["ticket_id"]}]

    open_app = FastAPI()
    open_app.include_router(build_api_router(gate, vault, users, tokens, ""))
    with TestClient(open_app) as client:
        assert client.get("/api/tickets").status_code == 200
