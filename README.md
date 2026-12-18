# Routa

Routa lets any AI agent use your websites and services. You sign in once; each agent gets its own token and connects
over MCP or plain HTTP. The agent works with handles such as `card:visa` and never sees the real values, and anything
that costs money waits in the web app until you approve it.

Built at the Grok Build Hackathon Vienna, 18 December 2026.

- **Website:** https://routa.rolandvan.com
- **Server and web app:** https://toolbox.rolandvan.com (MCP at `/mcp`, HTTP actions at `/agent/tools/<tool>`)
- **Routa-demo1:** [Routa-demo1.mp4](Routa-demo1.mp4) (85 s, in this repo)
- **Routa-demo2:** https://vimeo.com/1256544715?fl=ip&fe=ec

## Built with

- **Mazed: the voice assistant.** The demo agent is a Mazed voice agent. It calls Routa's HTTP actions to search ÖBB
  trains and asks for approval in the web app before booking.
- **Grok Build: one of the coding agents.** Grok agents in the Grok Build CLI wrote parts of the backend, working next to
  Claude Code.

## Contributors

Roland, Moritz, Adam, Bilal and Grok Build.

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
