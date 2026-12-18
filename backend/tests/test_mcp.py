"""In-process checks for the MCP mount, the registry, and the file token resolver."""
from __future__ import annotations

import json
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

import httpx
import pytest
from starlette.applications import Starlette
from starlette.routing import Mount

from toolbox.auth import FileTokenResolver
from toolbox.mcp_server import INSTRUCTIONS, build_mcp
from toolbox.registry import Registry
from toolbox.vault_stub import StubVault

TOOLSETS = Path(__file__).resolve().parents[1] / "toolsets"
_RPC_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


class FakeGate:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []

    async def call(self, user_id: str, tool_name: str, args: dict) -> dict:
        self.calls.append((user_id, tool_name, args))
        return {"status": "done", "result": {"message": args.get("message")}, "summary": "echo"}

    def ticket_status(self, user_id: str, ticket_id: str) -> dict:
        return {"user_id": user_id, "ticket_id": ticket_id, "state": "waiting"}


def test_registry_loads_echo_toolset() -> None:
    registry = Registry(TOOLSETS)
    toolset, tool = registry.find("echo_read")
    assert toolset.app == "echo"
    assert toolset.host == "example.org"
    assert tool.tool_class == "read"
    assert tool.script == "echo_read.py"
    names = [spec.name for spec in registry.tools_for("demo") if spec.name.startswith("echo_")]
    assert names == ["echo_read", "echo_pay", "echo_delete_everything"]
    pay = registry.find("echo_pay")[1]
    assert pay.tool_class == "act"
    assert pay.handles == ["card"]
    with pytest.raises(KeyError):
        registry.find("missing_tool")


def test_file_token_resolver_env_and_issue(tmp_path: Path) -> None:
    path = tmp_path / "tokens.json"
    resolver = FileTokenResolver(path, env_tokens="env-tok:demo, other:ada")
    assert resolver.resolve("env-tok") == "demo"
    assert resolver.resolve("other") == "ada"
    assert resolver.resolve("nope") is None
    issued = resolver.issue("demo")
    assert resolver.resolve(issued) == "demo"
    assert json.loads(path.read_text())[issued] == "demo"
    # A token written to the file wins over the same string in the environment.
    resolver.issue("ada")
    stored = json.loads(path.read_text())
    stored["env-tok"] = "from-file"
    path.write_text(json.dumps(stored))
    assert FileTokenResolver(path, "env-tok:demo").resolve("env-tok") == "from-file"


@pytest.mark.asyncio
async def test_mcp_auth_list_and_call(tmp_path: Path) -> None:
    registry = Registry(TOOLSETS)
    gate = FakeGate()
    resolver = FileTokenResolver(tmp_path / "tokens.json", env_tokens="demo-token:demo")
    mount = build_mcp(gate, registry, StubVault(), resolver)
    parent = Starlette(routes=[Mount("/mcp", app=mount.app)])

    async with mount.lifespan():
        transport = httpx.ASGITransport(app=parent)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # Starlette's mount matches /mcp/ (the mount root). /mcp without the slash
            # is the parent's redirect, not this app.
            missing = await client.post("/mcp/", headers=_RPC_HEADERS, json=_rpc("tools/list", {}))
            assert missing.status_code == 401
            assert missing.headers["www-authenticate"] == "Bearer"

            bad = await client.post(
                "/mcp/",
                headers={**_RPC_HEADERS, "Authorization": "Bearer wrong"},
                json=_rpc("tools/list", {}),
            )
            assert bad.status_code == 401

            listed = await _post(client, "demo-token", "tools/list", {})
            names = {tool["name"] for tool in listed["tools"]}
            assert {"echo_read", "echo_pay", "vault_list", "ticket_status", "apps_list"} <= names
            assert "echo_delete_everything" not in names
            pay = next(tool for tool in listed["tools"] if tool["name"] == "echo_pay")
            assert pay["description"].endswith(" [needs approval on the phone]")

            opened = await _post(
                client,
                "demo-token",
                "initialize",
                {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "0"},
                },
            )
            assert opened["instructions"] == INSTRUCTIONS

            called = await _post(
                client, "demo-token", "tools/call", {"name": "echo_read", "arguments": {"message": "hi"}}
            )
            assert gate.calls == [("demo", "echo_read", {"message": "hi"})]
            assert json.loads(called["content"][0]["text"])["result"]["message"] == "hi"

            masks = await _post(client, "demo-token", "tools/call", {"name": "vault_list", "arguments": {}})
            handles = {row["handle"] for row in json.loads(masks["content"][0]["text"])}
            assert "card:visa" in handles
            assert gate.calls == [("demo", "echo_read", {"message": "hi"})]


def _rpc(method: str, params: dict, req_id: int = 1) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}


async def _post(client: httpx.AsyncClient, token: str, method: str, params: dict, path: str = "/mcp/") -> dict:
    response = await client.post(
        path,
        headers={**_RPC_HEADERS, "Authorization": f"Bearer {token}"},
        json=_rpc(method, params),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "error" not in body, body
    return body["result"]
