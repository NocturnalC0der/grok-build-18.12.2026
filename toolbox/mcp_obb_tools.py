"""ÖBB tools as MCP tools, served over Streamable HTTP (what Grok and Mazed need).

Run:   pip install "mcp<2" fastapi uvicorn
       TAB_TOKEN=... MCP_TOKEN=... uvicorn mcp_obb_tools:app --port 8000
Tunnel: cloudflared tunnel --url http://localhost:8000
Then:  extension popup URL = the tunnel URL, token = TAB_TOKEN
       agent MCP server_url = <tunnel URL>/mcp, authorization = MCP_TOKEN

read tools run at once. act tools must go through Roland's ticket/approval flow first.
"""
import contextlib
import os

from fastapi import FastAPI, HTTPException, Request
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from tab_bridge import bridge, router

MCP_TOKEN = os.environ.get("MCP_TOKEN", "")
# The public tunnel URL changes, so the host check is off; the MCP_TOKEN check below protects it.
mcp = FastMCP("obb-toolbox", stateless_http=True,
              transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))


@mcp.tool()
async def search_connections(from_station: str, to_station: str, datetime: str) -> dict:
    """Search ÖBB train connections with departure, arrival, trains and price.
    datetime is local time like 2026-12-19T09:00. Read-only."""
    return await bridge.call_tool("search_connections",
                                  {"from": from_station, "to": to_station, "datetime": datetime})


@mcp.tool()
async def select_fare(connection_id: str) -> dict:
    """List the fares and classes for one connection from search_connections. Read-only."""
    return await bridge.call_tool("select_fare", {"connection_id": connection_id})


@mcp.tool()
async def prepare_checkout(connection_id: str, offer_id: str) -> dict:
    """Put the chosen ticket in the ÖBB cart. ACT: needs the user's approval on the phone.
    Never pays. Stops before payment."""
    # TODO Roland: create a ticket for the phone page here and wait for approval
    # before calling the extension. Until then this returns without acting.
    return {"ok": False, "stopped": True, "note": "Waiting for the user's approval on the phone."}


@contextlib.asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield

app = FastAPI(lifespan=lifespan)
app.include_router(router)


@app.middleware("http")
async def mcp_auth(request: Request, call_next):
    if request.url.path.startswith("/mcp") and MCP_TOKEN:
        if request.headers.get("authorization") != f"Bearer {MCP_TOKEN}":
            from fastapi.responses import JSONResponse
            return JSONResponse({"error": "unauthorized"}, status_code=401)
    return await call_next(request)

app.mount("/", mcp.streamable_http_app())
