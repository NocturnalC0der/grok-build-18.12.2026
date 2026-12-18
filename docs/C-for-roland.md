# For Roland: plug the ÖBB tools into the toolbox

Everything you need is in `toolbox/`. It's tested: the bridge passes a job to a fake extension and gets the result back, and the MCP server answers on `/mcp` with the three tools.

## Files
| File | What it is |
|---|---|
| `toolbox/tab_bridge.py` | The queue between the toolbox and the Chrome extension: `GET /tab/next`, `POST /tab/result`, and `await bridge.call_tool(name, args)` |
| `toolbox/mcp_obb_tools.py` | A complete MCP server (Streamable HTTP, what Grok and Mazed need) with `search_connections`, `select_fare`, `prepare_checkout` |
| `toolbox/obb-tools.json` | The tool schemas in Grok's format, with `kind` read/act |
| `toolbox/requirements.txt` | `fastapi`, `uvicorn`, `mcp<2` (mcp 2.x renamed the API, so keep `<2`) |

## Option A: use it as is (fastest)
```bash
cd toolbox
pip install -r requirements.txt
TAB_TOKEN=<secret1> MCP_TOKEN=<secret2> uvicorn mcp_obb_tools:app --port 8000
cloudflared tunnel --url http://localhost:8000
```
On Windows PowerShell set the tokens with `$env:TAB_TOKEN="..."; $env:MCP_TOKEN="..."` first.

Then:
- **Extension popup:** URL = the tunnel URL, token = `TAB_TOKEN`.
- **Agent:** MCP `server_url` = `<tunnel URL>/mcp`, `authorization` = `MCP_TOKEN`.

## Option B: add it to your own server
```python
from tab_bridge import bridge, router
app.include_router(router)          # adds /tab/next and /tab/result
result = await bridge.call_tool("search_connections",
    {"from": "Wien Hbf", "to": "Salzburg Hbf", "datetime": "2026-12-19T09:00"})
```

## What's left for you
- **`prepare_checkout` approval:** in `mcp_obb_tools.py` there's a `TODO`. Create a ticket for the phone page there, wait for Approve, then call `bridge.call_tool("prepare_checkout", ...)`. Until then it never acts.
- **Keep both tokens in `.env`,** never in git.

## Tool result format
`search_connections` returns `{"ok": true, "result": [ {connection_id, departure, arrival, from, to, trains, price_eur}, ... ]}`.
Errors come back as `{"ok": false, "error": "..."}`, for example when Chrome or the extension isn't running (60 s timeout).

## Tested result (real ÖBB, via the extension)
```
09:13 -> 12:00  ICE 1216  €69.4
09:28 -> 11:53  RJX 562   €69.4
09:57 -> 12:49  IC 548    €69.4
```
