"""ÖBB tools as MCP tools, served over Streamable HTTP (what Grok and Mazed need).

Run (Windows PowerShell, from toolbox/):
    pip install -r requirements.txt
    $env:TAB_TOKEN="test"; $env:MCP_TOKEN="dev"; uvicorn mcp_obb_tools:app --host 0.0.0.0 --port 8765
Extension popup: URL http://localhost:8765, token = TAB_TOKEN
Phone approval page: http://<laptop IP or tunnel URL>:8765/phone?k=<TAB_TOKEN>
Agent: python grok_agent.py "Find a train from Wien Hbf to Graz Hbf tomorrow at 9"

read tools run at once. act tools (prepare_checkout) wait for Approve on the phone.
"""
import asyncio
import contextlib
import html
import os
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from tab_bridge import TAB_TOKEN, bridge, router

MCP_TOKEN = os.environ.get("MCP_TOKEN", "")
APPROVAL_TIMEOUT = 120  # seconds the agent waits for the phone
APPROVAL_OFF = os.environ.get("APPROVAL", "") == "off"  # test only: skip the phone

# The public tunnel URL changes, so the host check is off; the MCP_TOKEN check below protects it.
mcp = FastMCP("obb-toolbox", stateless_http=True,
              transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))

# ---------- phone approvals ----------
approvals: dict[str, dict] = {}  # id -> {summary, created, state: pending|approved|declined|expired, future}


@mcp.tool()
async def search_connections(from_station: str, to_station: str, datetime: str,
                             adults: int = 1, children_ages: list[int] | None = None) -> dict:
    """Search ÖBB train connections with departure, arrival, trains and total price for all passengers.
    Stations by name, e.g. "Wien Hbf", "Graz Hbf". datetime is local time like 2026-12-19T09:00.
    adults: number of adults (1-9). children_ages: ages of children under 15, e.g. [7, 10]. Read-only."""
    return await bridge.call_tool("search_connections",
                                  {"from": from_station, "to": to_station, "datetime": datetime,
                                   "passengers": {"adults": adults, "children_ages": children_ages or []}})


@mcp.tool()
async def select_fare(connection_id: str, adults: int = 1, children_ages: list[int] | None = None) -> dict:
    """List the fares and classes for one connection from search_connections.
    Use the same adults / children_ages as in the search. Read-only."""
    return await bridge.call_tool("select_fare", {"connection_id": connection_id,
                                  "passengers": {"adults": adults, "children_ages": children_ages or []}})


@mcp.tool()
async def prepare_checkout(connection_id: str, summary: str, offer_id: str = "") -> dict:
    """Ask the user to approve booking one train. ACT: sends an approval request to the
    user's phone and waits up to 2 minutes. summary is what the user sees, e.g.
    "Wien Hbf 09:13 -> Salzburg Hbf 12:00, ICE 1216, EUR 69.40". Never pays."""
    if APPROVAL_OFF:
        return await _to_cart(connection_id, offer_id, summary)
    aid = uuid.uuid4().hex[:8]
    fut = asyncio.get_running_loop().create_future()
    approvals[aid] = {"summary": summary, "created": time.time(), "state": "pending", "future": fut}
    try:
        decision = await asyncio.wait_for(fut, APPROVAL_TIMEOUT)
    except asyncio.TimeoutError:
        approvals[aid]["state"] = "expired"
        return {"ok": False, "approved": False, "note": "No answer on the phone within 2 minutes. Nothing was booked."}
    if decision != "approved":
        return {"ok": False, "approved": False, "note": "The user declined on the phone. Nothing was booked."}
    return await _to_cart(connection_id, offer_id, summary)


async def _to_cart(connection_id: str, offer_id: str, summary: str) -> dict:
    tab = await bridge.call_tool("prepare_checkout", {"connection_id": connection_id, "offer_id": offer_id,
                                                      "first_name": "Max", "last_name": "Mustermann"})
    return {"approved": True, "summary": summary,
            "note": "Approved. The ticket goes into the ÖBB cart; payment stays with the user.", **tab}


def _check_phone(k: str | None):
    if not TAB_TOKEN or k != TAB_TOKEN:
        raise HTTPException(status_code=401)


PHONE_PAGE = """<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1">
<title>Approve</title><style>
body{font-family:system-ui,sans-serif;background:#0b0d12;color:#f2f2f2;margin:0;padding:24px}
.card{background:#fff;color:#111;border-radius:24px;padding:28px;max-width:420px;margin:40px auto}
.k{color:#666;font-size:15px}.s{font-size:24px;font-weight:700;margin:12px 0 28px}
button{width:100%;border:0;border-radius:16px;padding:20px;font-size:20px;font-weight:700;margin-top:10px}
.y{background:#e2001a;color:#fff}.n{background:#eee;color:#333}.w{text-align:center;color:#8a8f9c;margin-top:80px}
</style></head><body><div id=app><p class=w>Waiting for the agent…</p></div><script>
const k=new URLSearchParams(location.search).get('k');
async function tick(){
  const r=await fetch('/approvals/pending?k='+k); const a=await r.json(); const el=document.getElementById('app');
  if(!a.id){ if(!window.done) el.innerHTML='<p class=w>Waiting for the agent…</p>'; return; }
  window.done=false;
  if(el.dataset.id===a.id) return; el.dataset.id=a.id;
  el.innerHTML=`<div class=card><div class=k>Approval needed</div><div class=s>${a.summary}</div>
  <button class=y onclick="dec('${a.id}','approved')">Approve</button>
  <button class=n onclick="dec('${a.id}','declined')">Decline</button><p class=k style="text-align:center;margin-top:18px">Payment always stays with you.</p></div>`;
}
async function dec(id,d){ await fetch('/approvals/'+id+'/'+d+'?k='+k,{method:'POST'});
  window.done=true; const el=document.getElementById('app'); el.dataset.id='';
  el.innerHTML='<div class=card><div class=s>'+(d==='approved'?'✓ Approved':'Declined')+'</div></div>'; }
setInterval(tick,1500); tick();
</script></body></html>"""


@contextlib.asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield

app = FastAPI(lifespan=lifespan)
app.include_router(router)


@app.get("/phone", response_class=HTMLResponse)
async def phone(k: str | None = None):
    _check_phone(k)
    return PHONE_PAGE


@app.get("/approvals/pending")
async def pending(k: str | None = None):
    _check_phone(k)
    open_ = [(aid, a) for aid, a in approvals.items() if a["state"] == "pending"]
    if not open_:
        return {}
    aid, a = max(open_, key=lambda x: x[1]["created"])
    return {"id": aid, "summary": html.escape(a["summary"])}


@app.post("/approvals/{aid}/{decision}")
async def decide(aid: str, decision: str, k: str | None = None):
    _check_phone(k)
    a = approvals.get(aid)
    if not a or a["state"] != "pending" or decision not in ("approved", "declined"):
        raise HTTPException(status_code=404)
    a["state"] = decision
    if not a["future"].done():
        a["future"].set_result(decision)
    return {"ok": True}


@app.middleware("http")
async def mcp_auth(request: Request, call_next):
    if request.url.path.startswith("/mcp") and MCP_TOKEN:
        if request.headers.get("authorization") != f"Bearer {MCP_TOKEN}":
            return JSONResponse({"error": "unauthorized"}, status_code=401)
    return await call_next(request)

app.mount("/", mcp.streamable_http_app())
