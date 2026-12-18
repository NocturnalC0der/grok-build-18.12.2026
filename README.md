# Routa

Routa lets any AI agent use your websites and services. You sign in once; each agent gets its own token and connects
over MCP or plain HTTP. The agent works with handles such as `card:visa` and never sees the real values, and anything
that costs money waits in the web app until you approve it.

Built at the Grok Build Hackathon Vienna, 18 December 2026, by Roland, Moritz, Adam and Bilal.

- **Website:** https://routa.rolandvan.com
- **Server and web app:** https://toolbox.rolandvan.com (MCP at `/mcp`, HTTP actions at `/agent/tools/<tool>`)

## How it works

1. An agent (Mazed, Grok, any MCP client) calls a tool, for example `oebb_search_connections`.
2. Read tools run at once. Tools that act (buy, book) create a ticket in the web app and wait.
3. You approve. The approval covers a hash of the exact arguments, so a changed request is refused.
4. Routa fills in the real address or card inside the server, calls the site, and logs what the agent sent next to what
   the site received. Every answer carries a short `say` sentence for voice agents.

ÖBB blocks servers, so the ÖBB tools run in the user's own Chrome through the Routa extension, in their own ÖBB tab.
We respect the bot protection and do not bypass it. The extension never pays.

## Repository

| Folder | What |
|---|---|
| `backend/` | Python server: FastAPI, official MCP SDK (Streamable HTTP), rules and tickets, encrypted vault, runner, toolsets (`shop`, `oebb`, `echo` for tests) |
| `web/` | React web app: tickets (approve/reject), vault, agent tokens, log |
| `extension/` | Chrome extension (MV3) that runs the ÖBB tools in the user's tab; setup in `extension/SETUP.md` |
| `site/` | Static website for routa.rolandvan.com |
| `deploy/` | Docker Compose and `gateway.sh` (deploy to the VPS behind Traefik); see `deploy/README.md` |
| `notes/` | Design notes, architecture, build plan, Mazed and ÖBB notes |

## Run locally

```bash
cd backend && python -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m pytest -q
.venv/bin/uvicorn toolbox.app:app --port 8000
```

```bash
cd web && npm ci --ignore-scripts && npm run build
```

End-to-end check against a running server: `python -m toolbox.smoke` (env `TOOLBOX_URL`, `AGENT_TOKEN`, `UI_TOKEN`).
