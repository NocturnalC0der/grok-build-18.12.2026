"""End-to-end smoke test of the whole stack over MCP. Never prints a token.

    TOOLBOX_URL=https://toolbox.rolandvan.com AGENT_TOKEN=... UI_TOKEN=... python -m toolbox.smoke
Inside the container UI_TOKEN defaults to TOOLBOX_UI_TOKEN from the environment.

Flow: 401 without token → tools/list → vault_list → shop_search → shop_add_to_cart → shop_checkout (act: ticket)
→ phone API sees the ticket with masks → approve with args_hash → ticket_status → order placed, address and card
never in the agent's view → a tampered hash is refused → never-tool refused → log has entries.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys

import httpx
import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = os.environ.get("TOOLBOX_URL", "http://127.0.0.1:8000").rstrip("/")
AGENT = os.environ.get("AGENT_TOKEN", "")
UI = os.environ.get("UI_TOKEN") or os.environ.get("TOOLBOX_UI_TOKEN", "")
TEST_SECRETS = ["Testgasse 1, 1010 Wien", "4242424242424242"]     # StubVault test values

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, note: str = "") -> None:
    results.append((name, ok, note))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {note}")


def text(res) -> dict:
    return json.loads(res.content[0].text)


async def main() -> int:
    async with httpx.AsyncClient(base_url=URL, timeout=30) as web:
        r = await web.post("/mcp", json={})
        check("mcp without token is refused", r.status_code == 401, str(r.status_code))
        r = await web.get("/health")
        check("health", r.status_code == 200, r.text)

    seen_by_agent: list[str] = []
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {AGENT}"}, timeout=60) as hc, \
            streamable_http_client(f"{URL}/mcp", http_client=hc) as streams:
        async with ClientSession(streams[0], streams[1]) as s:
            await s.initialize()
            names = [t.name for t in (await s.list_tools()).tools]
            check("tools/list has shop + built-ins", {"shop_search", "shop_checkout", "vault_list"} <= set(names),
                  f"{len(names)} tools")
            check("never-tool hidden", "echo_delete_everything" not in names)

            vault = await s.call_tool("vault_list", {})
            seen_by_agent.append(vault.content[0].text)
            check("vault_list shows masks only", "•" in vault.content[0].text or "\\u2022" in vault.content[0].text)

            found = text(await s.call_tool("shop_search", {"query": "hoodie"}))
            seen_by_agent.append(json.dumps(found))
            check("shop_search", found.get("status") == "done", found.get("summary", ""))

            cart = text(await s.call_tool("shop_add_to_cart", {"product_id": "hoodie"}))
            seen_by_agent.append(json.dumps(cart))
            cart_id = cart.get("result", {}).get("cart_id", "")
            check("shop_add_to_cart", cart_id.startswith("cart_"), cart.get("summary", ""))

            pay = text(await s.call_tool("shop_checkout", {"cart": cart_id, "addr": "addr:home", "card": "card:visa"}))
            seen_by_agent.append(json.dumps(pay))
            ticket = pay.get("ticket_id", "")
            check("shop_checkout waits for the phone", pay.get("status") == "waiting" and bool(ticket),
                  pay.get("summary_for_phone", ""))

            st = text(await s.call_tool("ticket_status", {"ticket_id": ticket}))
            check("not run before approval", st.get("state") == "waiting", st.get("state", ""))

            async with httpx.AsyncClient(base_url=URL, timeout=60,
                                         headers={"Authorization": f"Bearer {UI}"}) as phone:
                r = await phone.get("/api/tickets")
                check("phone API lists tickets", r.status_code == 200, f"{len(r.json())} tickets")
                t = (await phone.get(f"/api/tickets/{ticket}")).json()
                check("phone sees masks", "4242424242424242" not in json.dumps(t) and "•" in t.get("summary_for_phone", ""),
                      t.get("summary_for_phone", ""))
                bad = await phone.post(f"/api/tickets/{ticket}/decide", json={"approve": True, "args_hash": "0" * 64})
                check("tampered hash refused", bad.status_code >= 400, str(bad.status_code))
                ok = await phone.post(f"/api/tickets/{ticket}/decide",
                                      json={"approve": True, "args_hash": t["args_hash"]})
                check("approve with the right hash", ok.status_code == 200, ok.json().get("state", ""))
                log = await phone.get("/api/log")
                check("call log", log.status_code == 200 and len(log.json()) >= 4, f"{len(log.json())} rows")

            done = text(await s.call_tool("ticket_status", {"ticket_id": ticket}))
            seen_by_agent.append(json.dumps(done))
            res = done.get("result") or {}
            check("order placed after approval", done.get("state") == "done" and str(res.get("order_id", "")).startswith("ord_"),
                  f"{res.get('order_id')} ship_to={res.get('ship_to')} {res.get('paid_with')}")

            never = text(await s.call_tool("echo_delete_everything", {}))
            check("never-tool refused when called by name", never.get("status") == "refused")

    # ---- the same flow over the plain HTTP agent API (what a Mazed "API call" action uses)
    async with httpx.AsyncClient(base_url=URL, timeout=60, headers={"Authorization": f"Bearer {AGENT}"}) as api:
        r = await api.get("/agent/tools")
        check("http: GET /agent/tools", r.status_code == 200 and "say" in r.json(), f"{len(r.json().get('tools', []))} tools")
        r = await api.post("/agent/tools/shop_search", json={"query": "hoodie"})
        check("http: shop_search say", r.status_code == 200 and "euros" in r.json().get("say", ""), r.json().get("say", ""))
        seen_by_agent.append(r.text)
        cart = (await api.post("/agent/tools/shop_add_to_cart", json={"product_id": "hoodie"})).json()
        seen_by_agent.append(json.dumps(cart))
        r = await api.post("/agent/tools/shop_checkout?wait=1",
                           json={"cart": cart.get("result", {}).get("cart_id", ""), "addr": "addr:home", "card": "card:visa"})
        body = r.json(); seen_by_agent.append(r.text)
        check("http: checkout asks for approval", body.get("status") == "waiting" and "approv" in body.get("say", "").lower(),
              body.get("say", ""))
        async with httpx.AsyncClient(base_url=URL, timeout=60, headers={"Authorization": f"Bearer {UI}"}) as phone:
            t = (await phone.get(f"/api/tickets/{body.get('ticket_id')}")).json()
            await phone.post(f"/api/tickets/{body.get('ticket_id')}/decide", json={"approve": True, "args_hash": t["args_hash"]})
        r = await api.get(f"/agent/tickets/{body.get('ticket_id')}")
        seen_by_agent.append(r.text)
        check("http: ticket done + say", r.json().get("state") == "done" and r.json().get("say", "").startswith("Done"),
              r.json().get("say", ""))
        r = await api.post("/agent/tools/vault_list", json={})
        check("http: vault_list says labels only", r.status_code == 200, r.json().get("say", ""))
        seen_by_agent.append(r.text)
    async with httpx.AsyncClient(base_url=URL, timeout=30) as anon:
        r = await anon.get("/agent/tools")
        check("http: no token refused", r.status_code == 401, r.json().get("say", ""))

    leaked = [v for v in TEST_SECRETS if any(v in blob for blob in seen_by_agent)]
    check("agent never saw a vault value", not leaked, "leaked!" if leaked else "address + card number absent")
    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed" + (f"; failed: {failed}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
