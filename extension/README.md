# Agent Toolbox – ÖBB tools (Chrome extension)

Runs the ÖBB tools inside the user's own open ÖBB tab. ÖBB blocks API calls from servers,
so the tools run where the user already is: their real browser, with them present.

## Install (1 minute)
1. Chrome → `chrome://extensions` → turn on **Developer mode**.
2. **Load unpacked** → pick this folder.
3. Click the extension icon → paste the toolbox URL and token → Save.
4. Keep Chrome open. If no ÖBB tab is open, the extension opens one in the background.

## Contract with the toolbox
- `GET {url}/tab/next` → `204` or `{"id","tool","args"}`
- `POST {url}/tab/result` ← `{"id","ok","result"}` or `{"id","ok":false,"error"}`
- Both with `Authorization: Bearer {token}`.

## Tools
- `search_connections({from, to, datetime})` – read. Example: `{"from":"Wien Hbf","to":"Salzburg Hbf","datetime":"2026-12-19T09:00"}`
- `select_fare({connection_id})` – read.
- `prepare_checkout` – act, stub for now. Payment is never done.
