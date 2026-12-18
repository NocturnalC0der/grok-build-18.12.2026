"""Voice agent HTTP API: bearer auth, tool list, shop read/act, spoken say."""
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from toolbox.agent_api import build_agent_router
from toolbox.registry import Registry
from toolbox.rules import RulesGate
from toolbox.runner import ToolRunner
from toolbox.scrub import args_hash
from toolbox.vault_stub import StubVault

TOOLSETS = _BACKEND / "toolsets"
AUTH = {"Authorization": "Bearer tok"}
PAN = "4242424242424242"
ADDRESS = "Testgasse 1, 1010 Wien"


class FakeResolver:
    def resolve(self, bearer_token: str) -> str | None:
        if bearer_token == "tok":
            return "demo"
        return None


@pytest.fixture
def stack(tmp_path: Path):
    vault = StubVault()
    registry = Registry(TOOLSETS)
    runner = ToolRunner(vault, browser=False)
    gate = RulesGate(registry, runner, vault, tmp_path / "agent.sqlite")
    app = FastAPI()
    app.include_router(build_agent_router(gate, registry, vault, FakeResolver()))
    return gate, TestClient(app)


def _cart(client: TestClient) -> str:
    response = client.post(
        "/agent/tools/shop_add_to_cart",
        headers=AUTH,
        json={"product_id": "hoodie", "qty": 1},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "done"
    return body["result"]["cart_id"]


def test_missing_token_is_unauthorized(stack) -> None:
    _gate, client = stack
    response = client.get("/agent/tools")
    assert response.status_code == 401
    assert response.json() == {
        "error": "unauthorized",
        "say": "I'm not connected to your toolbox.",
    }
    wrong = client.get("/agent/tools", headers={"Authorization": "Bearer nope"})
    assert wrong.status_code == 401
    assert wrong.json()["say"] == "I'm not connected to your toolbox."


def test_tools_list_hides_never_and_adds_vault(stack) -> None:
    _gate, client = stack
    response = client.get("/agent/tools", headers=AUTH)
    assert response.status_code == 200
    names = [tool["name"] for tool in response.json()["tools"]]
    assert "shop_search" in names
    assert "vault_list" in names
    assert "echo_delete_everything" not in names
    search = next(tool for tool in response.json()["tools"] if tool["name"] == "shop_search")
    assert search["url"] == "/agent/tools/shop_search"
    assert search["class"] == "read"
    assert response.json()["say"]


def test_shop_search_say_is_speakable(stack) -> None:
    _gate, client = stack
    response = client.post("/agent/tools/shop_search", headers=AUTH, json={"query": "hoodie"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    assert "·" not in body["say"]
    assert "€" not in body["say"]
    assert "euros" in body["say"]
    assert "12" in body["say"]


def test_checkout_waits_and_approved_say_hides_secrets(stack) -> None:
    gate, client = stack
    cart = _cart(client)
    args = {"cart": cart, "addr": "addr:home", "card": "card:visa"}
    waiting = client.post("/agent/tools/shop_checkout", headers=AUTH, json=args)
    assert waiting.status_code == 200
    body = waiting.json()
    assert body["status"] == "waiting"
    assert body["ticket_id"]
    assert "approval page" in body["say"].lower()

    asyncio.run(gate.decide("demo", body["ticket_id"], True, args_hash("shop_checkout", args)))

    done = client.get(f"/agent/tickets/{body['ticket_id']}", headers=AUTH)
    posted = client.post(
        "/agent/tools/ticket_status",
        headers=AUTH,
        json={"ticket_id": body["ticket_id"]},
    )
    assert done.status_code == 200
    assert posted.status_code == 200
    assert done.json()["state"] == "done"
    assert posted.json()["state"] == "done"
    assert posted.json()["say"] == done.json()["say"]
    say = done.json()["say"]
    assert say.startswith("Done.")
    assert ADDRESS not in say
    assert "Testgasse" not in say
    assert PAN not in say
    dumped = done.text + posted.text
    assert PAN not in dumped
    assert ADDRESS not in dumped


def test_wait_on_act_returns_waiting_quickly(stack) -> None:
    _gate, client = stack
    cart = _cart(client)
    started = time.monotonic()
    response = client.post(
        "/agent/tools/shop_checkout",
        headers=AUTH,
        params={"wait": 2},
        json={"cart": cart, "addr": "addr:home", "card": "card:visa"},
    )
    elapsed = time.monotonic() - started
    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "waiting"
    assert elapsed < 3.5
    assert elapsed >= 1.5


def test_unknown_tool_is_404(stack) -> None:
    _gate, client = stack
    response = client.post("/agent/tools/not_a_real_tool", headers=AUTH, json={})
    assert response.status_code == 404
    assert response.json()["say"] == "I don't have a tool called not_a_real_tool."


def test_vault_list_says_labels_not_values(stack) -> None:
    _gate, client = stack
    response = client.post("/agent/tools/vault_list", headers=AUTH, json={})
    assert response.status_code == 200
    body = response.json()
    say = body["say"]
    assert "Home" in say
    assert "Visa" in say
    assert "saved items" in say
    assert "Testgasse" not in say
    assert PAN not in say
    assert ADDRESS not in say
    dumped = response.text
    assert PAN not in dumped
    assert ADDRESS not in dumped
