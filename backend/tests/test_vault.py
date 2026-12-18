"""Encrypted vault + phone auth (step B)."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from auth.store import TokenStore
from toolbox.api import build_api_router
from toolbox.db import connect
from toolbox.users import UserStore
from toolbox.vault import EncryptedVault


class _FakeGate:
    def list_tickets(self, user_id, state=None):
        return []

    def ticket_status(self, user_id, ticket_id):
        raise ValueError("unknown ticket")

    async def decide(self, user_id, ticket_id, approve, args_hash):
        raise ValueError("unknown ticket")

    def log(self, user_id, limit=100):
        return [
            {
                "time": 1.0,
                "user": user_id,
                "tool": "shop_checkout",
                "class": "act",
                "args_redacted": {"addr": "Home, Vienna 1xxx", "card": "Visa •••• 4242"},
                "status": "done",
                "summary": "paid",
                "ticket_id": "t1",
            }
        ]


def test_encrypted_vault_roundtrip(tmp_path):
    vault = EncryptedVault(connect(tmp_path / "v.sqlite"), master_key=b"0" * 32)
    put = vault.put("demo", "card", "Visa", "4242424242424242")
    assert put["handle"] == "card:visa"
    assert "4242" in put["mask"]
    assert "4242424242424242" not in put["mask"]
    assert vault.list_masks("demo")[0]["mask"].endswith("4242")
    assert vault.secret("demo", "card:visa", "shop.example", "tkt_1") == "4242424242424242"
    try:
        vault.secret("demo", "card:visa", "shop.example", None)
        assert False, "card without ticket should fail"
    except PermissionError:
        pass
    assert "4242424242424242" in vault.all_values("demo")


def test_signup_login_and_agents(tmp_path):
    db = connect(tmp_path / "u.sqlite")
    users = UserStore(db)
    vault = EncryptedVault(db, master_key=b"1" * 32)
    tokens = TokenStore(tmp_path / "a.sqlite")
    app = FastAPI()
    app.include_router(build_api_router(_FakeGate(), vault, users, tokens, ""))
    with TestClient(app) as client:
        bad = client.post("/api/auth/login", json={"email": "x@y.z", "password": "nope"})
        assert bad.status_code == 401
        created = client.post(
            "/api/auth/signup",
            json={"email": "bilal@test.local", "password": "test-password-1"},
        )
        assert created.status_code == 200
        assert created.json()["email"] == "bilal@test.local"
        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == "bilal@test.local"
        add = client.post(
            "/api/vault",
            json={"kind": "addr", "label": "Home", "value": "Testgasse 1, 1010 Wien"},
        )
        assert add.status_code == 200
        assert add.json()["handle"] == "addr:home"
        card = client.post(
            "/api/vault",
            json={"kind": "card", "label": "Visa", "value": "4242424242424242"},
        )
        assert card.status_code == 200
        listed = client.get("/api/vault")
        assert any(i["handle"] == "addr:home" for i in listed.json())
        issued = client.post("/api/agents/token")
        assert issued.status_code == 200
        assert issued.json()["token"].startswith("agt_")
        agents = client.get("/api/agents")
        assert len(agents.json()) == 1
        token_id = agents.json()[0]["id"]
        assert client.delete(f"/api/agents/{token_id}").status_code == 200
        log = client.get("/api/log")
        assert log.status_code == 200
        row = log.json()[0]
        assert row["agent_saw"]["card"] == "card:visa"
        assert row["site_got"]["card"] == card.json()["mask"]
