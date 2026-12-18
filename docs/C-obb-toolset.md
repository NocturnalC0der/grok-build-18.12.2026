# C · Translator and the ÖBB toolset

Owner: Moritz. Status at 15:50: ÖBB tools return **real trains and prices**, tested end to end.

## In one sentence
An agent can search ÖBB trains through our toolbox, because a Chrome extension runs the tools inside the user's own ÖBB tab.

## What we found
1. **ÖBB has a hidden JSON API** on `shop.oebbtickets.at/api/...`. We mapped it from a recording of one booking (search → choose → checkout, stopped before payment). Full flow: [`notes/obb-flow.md`](../notes/obb-flow.md).
2. **No login is needed to search.** ÖBB hands out an anonymous token.
3. **ÖBB blocks calls from servers.** Cloudflare answers `403 – Access temporarily restricted` to plain HTTP from code ([`translator/test_search.py`](../translator/test_search.py)). We respect that block and do not try to get around it.
4. **Calls from inside a real ÖBB tab work.** Tested in the DevTools console: token OK, real stations.

## What we built
A Chrome extension ([`extension/`](../extension/)) that:
- asks the toolbox every 2 seconds whether the agent has a job,
- runs the job inside the user's ÖBB tab, the same way ÖBB's own page calls its API,
- opens an ÖBB tab in the background by itself if none is open,
- sends the result back to the toolbox.

```
Agent (Mazed / Grok / any MCP agent)
   │  tool call over MCP
   ▼
Toolbox (Roland)  ──  GET /tab/next  ◄──  Chrome extension (in the user's browser)
                  ◄── POST /tab/result ──        │
                                                 ▼
                                      shop.oebbtickets.at API (real data)
```

## Tools
| Tool | Kind | What it does | Status |
|---|---|---|---|
| `search_connections({from, to, datetime})` | read | Stations → trains → prices | ✅ Works with real data |
| `select_fare({connection_id})` | read | Fares and classes for one train | Built, not yet tested end to end |
| `prepare_checkout` | act | Puts the ticket in the cart (needs the passenger's name) | Stub. Only after approval on the phone |
| `pay` | act | Never called. Stops at ÖBB's payment page | By design |

Example result (19 Dec, Wien Hbf → Salzburg Hbf, from 09:00):
```
09:13 -> 12:00  ICE 1216  €69.4
09:28 -> 11:53  RJX 562   €69.4
09:57 -> 12:49  IC 548    €69.4
```

## Contract with the toolbox (for Roland)
- `GET {toolbox}/tab/next` → `204` (nothing to do) or `{"id": "...", "tool": "search_connections", "args": {...}}`
- `POST {toolbox}/tab/result` ← `{"id": "...", "ok": true, "result": ...}` or `{"id": "...", "ok": false, "error": "..."}`
- Both send `Authorization: Bearer <token>`.
- [`extension/test_toolbox.py`](../extension/test_toolbox.py) is a working example of both endpoints.

## How to test (5 minutes)
1. Chrome → `chrome://extensions` → **Developer mode** on → **Load unpacked** → pick `extension/`.
2. Pin the extension, click its icon, set URL `http://localhost:8765` and token `test`, Save.
3. In the repo folder: `python extension/test_toolbox.py`.
4. Within 30 seconds the trains print in the terminal. An ÖBB tab opens by itself if none is open.

## Security
- The agent never sees ÖBB tokens or the user's password. The extension gets the token inside the tab.
- The tools only call `shop.oebbtickets.at`. There is no payment tool.
- Booking steps (`act`) need the user's approval on the phone first.
- Recordings (HAR files) contain session tokens. They stay in `recordings/`, which is git-ignored.

## Why it's agentic and not just an extension
The extension is the hands. The agent is the brain: it decides which tool to call, with what, reads the answer and picks the next step (for example "something later than 10?").

## Next steps (after the hackathon)
- **Automatic tool creation:** Grok reads a recording and writes the toolset itself, for any website.
- **Self-repair:** when a tool breaks, re-record that one step and regenerate the tool.
- Publish the extension in the Chrome Web Store, and pair it with the phone app by QR code.
