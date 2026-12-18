"""OWNER: orchestrator. Wires the parts together. Run: uvicorn toolbox.app:app

B wires EncryptedVault + phone auth into the same process A already hosted.
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .db import connect
from .vault import EncryptedVault


def _mount_web(app: FastAPI) -> None:
    """Serve the React build with SPA fallback (/vault, /tickets, … → index.html)."""
    dist = config.WEB_DIST
    if not dist.exists():
        return
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/")
    def web_index() -> FileResponse:
        return FileResponse(dist / "index.html")

    @app.get("/{full_path:path}")
    def web_spa(full_path: str) -> FileResponse:
        # Do not shadow MCP or API (those routes are registered first).
        root = dist.resolve()
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_relative_to(root) and candidate.is_file():   # no ../ escapes
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")



def create_app() -> FastAPI:
    from auth.resolve import DigestTokenResolver
    from auth.store import TokenStore

    from .api import build_api_router
    from .auth import ChainResolver, FileTokenResolver
    from .mcp_server import build_mcp
    from .registry import Registry
    from .rules import RulesGate
    from .runner import ToolRunner
    from .users import UserStore

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = connect(config.DB_PATH)
    vault = EncryptedVault(db)
    vault.seed_demo_if_empty("demo")
    users = UserStore(db)
    users.ensure_demo(config.DEMO_PASSWORD)   # no password set -> no web login for demo
    agent_tokens = TokenStore(config.AGENT_TOKEN_DB)
    registry = Registry(config.TOOLSETS_DIR)
    registry.load()
    runner = ToolRunner(vault, browser=config.BROWSER)
    gate = RulesGate(registry, runner, vault, config.DB_PATH, config.TICKET_TTL_S)
    resolver = ChainResolver(
        DigestTokenResolver(agent_tokens),
        FileTokenResolver(config.TOKENS_FILE, os.environ.get("TOOLBOX_TOKENS", "")),
    )
    mcp = build_mcp(gate, registry, vault, resolver)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with mcp.lifespan():
            yield
        await runner.aclose()

    app = FastAPI(
        title="Agent toolbox",
        lifespan=lifespan,
        docs_url="/docs" if config.DOCS else None,
        redoc_url=None,
        openapi_url="/openapi.json" if config.DOCS else None,
    )

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "tools": len(registry.tools_for("demo"))}

    app.include_router(
        build_api_router(gate, vault, users, agent_tokens, config.UI_TOKEN)
    )

    @app.middleware("http")
    async def mcp_no_slash(request, call_next):
        # MCP clients do not follow the 307 that Starlette sends for /mcp -> /mcp/
        if request.scope["path"] == "/mcp":
            request.scope["path"] = "/mcp/"
            request.scope["raw_path"] = b"/mcp/"
        return await call_next(request)

    from .tab_bridge import router as tab_router          # ÖBB Chrome extension (branch C)
    app.include_router(tab_router)
    from .agent_api import build_agent_router              # plain HTTP API with spoken 'say' lines (Mazed)
    app.include_router(build_agent_router(gate, registry, vault, resolver))

    app.mount("/mcp", mcp.app)
    _mount_web(app)                                        # last: SPA catch-all
    return app


app = create_app()
