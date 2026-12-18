"""Grok agent that uses the ÖBB toolbox over MCP.

    $env:XAI_API_KEY="..."            # your own key, never commit it
    python grok_agent.py "Find a train from Wien Hbf to Graz Hbf tomorrow around 9 and book the cheapest"

Without a key, test the chain directly (toolbox -> extension -> ÖBB):
    python grok_agent.py --direct "Wien Hbf" "Graz Hbf" 2026-12-19T09:00
"""
import asyncio
import datetime as dt
import json
import os
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

MCP_URL = os.environ.get("MCP_URL", "http://localhost:8765/mcp")
MCP_TOKEN = os.environ.get("MCP_TOKEN", "dev")
MODEL = os.environ.get("GROK_MODEL", "grok-4")


def text_of(result) -> str:
    return "\n".join(getattr(c, "text", "") for c in result.content)


async def with_session(fn):
    headers = {"Authorization": f"Bearer {MCP_TOKEN}"}
    async with streamablehttp_client(MCP_URL, headers=headers, timeout=180, sse_read_timeout=300) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            return await fn(s)


async def direct(frm, to, when, adults=1):
    async def go(s):
        res = await s.call_tool("search_connections", {"from_station": frm, "to_station": to,
                                                       "datetime": when, "adults": adults})
        print(text_of(res))
    await with_session(go)


async def agent(prompt):
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["XAI_API_KEY"], base_url="https://api.x.ai/v1")

    async def go(s):
        tools = [{"type": "function", "function": {"name": t.name, "description": t.description or "",
                                                     "parameters": t.inputSchema}}
                 for t in (await s.list_tools()).tools]
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        msgs = [{"role": "system", "content":
                 f"You book Austrian trains with the ÖBB tools. Now is {now} (Vienna). Use full station names "
                 "like 'Wien Hbf'. Before booking, call prepare_checkout with a short summary; it waits for "
                 "the user's approval on their phone. Never claim a ticket was paid. Answer briefly."},
                {"role": "user", "content": prompt}]
        for _ in range(8):
            r = client.chat.completions.create(model=MODEL, messages=msgs, tools=tools)
            m = r.choices[0].message
            msgs.append(m.model_dump(exclude_none=True))
            if not m.tool_calls:
                print("\nGrok:", m.content)
                return
            for tc in m.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                print(f"-> {tc.function.name}({args})")
                if tc.function.name == "prepare_checkout":
                    print("   waiting for approval on the phone...")
                res = await s.call_tool(tc.function.name, args)
                out = text_of(res)
                print("   " + out[:400].replace("\n", " "))
                msgs.append({"role": "tool", "tool_call_id": tc.id, "content": out})
    await with_session(go)


async def cart_test(frm, to, when):
    async def go(s):
        res = await s.call_tool("search_connections", {"from_station": frm, "to_station": to, "datetime": when})
        data = json.loads(text_of(res))
        conns = data.get("result") or []
        if not conns:
            print("Search failed:", text_of(res)); return
        c = conns[0]
        print("Train:", c["departure"], c["trains"], c["price_eur"], "-> putting in cart (approve on the phone if asked)")
        r = await s.call_tool("prepare_checkout", {"connection_id": c["connection_id"],
                                                   "summary": f'{c["from"]} {c["departure"][11:16]} -> {c["to"]}, {c["trains"]}, EUR {c["price_eur"]}'})
        print(text_of(r))
    await with_session(go)


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--cart":
        a = sys.argv[2:] + [None] * 3
        when = a[2] or (dt.datetime.now() + dt.timedelta(days=1)).strftime("%Y-%m-%dT09:00")
        asyncio.run(cart_test(a[0] or "Wien Hbf", a[1] or "Salzburg Hbf", when))
        sys.exit()
    if len(sys.argv) >= 2 and sys.argv[1] in ("--direct", "--direct2"):
        a = sys.argv[2:] + [None] * 3
        when = a[2] or (dt.datetime.now() + dt.timedelta(days=1)).strftime("%Y-%m-%dT09:00")
        asyncio.run(direct(a[0] or "Wien Hbf", a[1] or "Salzburg Hbf", when,
                           adults=2 if sys.argv[1] == "--direct2" else 1))
    else:
        asyncio.run(agent(" ".join(sys.argv[1:]) or "Find a train from Wien Hbf to Salzburg Hbf tomorrow at 9"))
