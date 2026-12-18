# Toolbox backend (step A)

Python, FastAPI, MCP (Streamable HTTP), SQLite, Playwright. Plan: `notes/10-build-plan.md`.

```
python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'
uvicorn toolbox.app:app --reload        # http://localhost:8000/health, MCP at /mcp
pytest
```

Layout: `toolbox/contracts.py` (shared interfaces, do not change in a feature branch) · `registry.py`, `auth.py`,
`mcp_server.py` (G1) · `runner/` (G2) · `db.py`, `tickets.py`, `rules.py`, `calllog.py`, `scrub.py`, `api.py` (G3) ·
`Dockerfile`, `../deploy/` (G4) · `app.py` (wiring) · `toolsets/echo/` (test toolset) ·
`vault.py` (B encrypted vault) · `users.py` (B sign-in) · `../web/` (B React phone UI → `web/dist`).

Phone UI demo login: `demo@toolbox.local` / `demo`. Set `TOOLBOX_MASTER_KEY` (urlsafe-base64 32 bytes) on the VPS.
