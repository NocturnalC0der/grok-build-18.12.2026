"""OWNER: agent G2 (branch a-runner). Runs one tool script. Implements contracts.Runner.

Required API:
    class ToolRunner:
        def __init__(self, vault: Vault, browser: bool = True): ...
        async def run(self, toolset, tool, args, user_id, ticket_id) -> ToolResult
        async def aclose(self) -> None
"""
from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
from bs4 import BeautifulSoup

from ..contracts import ToolResult, ToolSpec, Toolset, Vault

_HTTP_RUNNERS = ("http", "html")


class ToolContext:
    """Per-call context passed to a tool script. Implements contracts.ToolContext."""

    def __init__(
        self,
        runner: ToolRunner,
        *,
        user_id: str,
        host: str,
        ticket_id: str | None,
        tool: ToolSpec,
        login: str | None,
    ) -> None:
        self.user_id = user_id
        self.host = host
        self.ticket_id = ticket_id
        self.tool = tool
        self._runner = runner
        self._login = login

    def secret(self, handle: str) -> str:
        kind = handle.split(":", 1)[0]
        if kind not in self.tool.handles and handle != self._login:
            raise PermissionError(f"{handle} is not allowed for {self.tool.name}")
        return self._runner.vault.secret(self.user_id, handle, self.host, self.ticket_id)

    @property
    def http(self) -> httpx.AsyncClient:
        if self.tool.runner not in _HTTP_RUNNERS:
            raise RuntimeError("http is only available for http and html runners")
        return self._runner.http_client()

    def soup(self, html: str) -> BeautifulSoup:
        if self.tool.runner != "html":
            raise RuntimeError("soup is only available for the html runner")
        return BeautifulSoup(html, "html.parser")

    async def page(self) -> Any:
        if not self._runner.browser_enabled:
            raise RuntimeError("browser runner is disabled")
        if self.tool.runner != "browser":
            raise RuntimeError("page() is only available for the browser runner")
        return await self._runner.page_for(self.user_id)


class ToolRunner:
    def __init__(self, vault: Vault, browser: bool = True) -> None:
        self.vault = vault
        self.browser_enabled = browser
        self._modules: dict[tuple[str, str], ModuleType] = {}
        self._http: httpx.AsyncClient | None = None
        self._playwright: Any = None
        self._browser: Any = None
        self._contexts: dict[str, Any] = {}
        self._pages: dict[str, Any] = {}
        self._lock = asyncio.Lock()

    def context(
        self,
        toolset: Toolset,
        tool: ToolSpec,
        user_id: str,
        ticket_id: str | None,
    ) -> ToolContext:
        return ToolContext(
            self,
            user_id=user_id,
            host=toolset.host,
            ticket_id=ticket_id,
            tool=tool,
            login=toolset.login,
        )

    def http_client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=20.0)
        return self._http

    async def page_for(self, user_id: str) -> Any:
        """One Chromium browser per runner, one context and page per user."""
        if not self.browser_enabled:
            raise RuntimeError("browser runner is disabled")
        async with self._lock:
            browser = await self._ensure_browser()
            context = self._contexts.get(user_id)
            if context is None:
                context = await browser.new_context()
                self._contexts[user_id] = context
            page = self._pages.get(user_id)
            if page is None or page.is_closed():
                page = await context.new_page()
                self._pages[user_id] = page
            return page

    async def _ensure_browser(self) -> Any:
        if self._browser is not None:
            return self._browser
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        try:
            self._browser = await self._playwright.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        except Exception:
            await self._playwright.stop()
            self._playwright = None
            raise
        return self._browser

    def _load(self, toolset: Toolset, tool: ToolSpec) -> ModuleType:
        folder = str(Path(toolset.path).resolve())
        key = (folder, tool.script)
        cached = self._modules.get(key)
        if cached is not None:
            return cached
        file_path = Path(toolset.path) / tool.script
        if not file_path.is_file():
            raise RuntimeError(f"{tool.name} failed: script not found: {tool.script}")
        digest = hashlib.sha256(f"{folder}::{tool.script}".encode()).hexdigest()[:20]
        mod_name = f"toolbox_script_{digest}"
        spec = importlib.util.spec_from_file_location(mod_name, file_path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"{tool.name} failed: cannot import {tool.script}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception as exc:
            sys.modules.pop(mod_name, None)
            raise RuntimeError(f"{tool.name} failed: {exc}") from exc
        self._modules[key] = module
        return module

    async def run(
        self,
        toolset: Toolset,
        tool: ToolSpec,
        args: dict[str, Any],
        user_id: str,
        ticket_id: str | None,
    ) -> ToolResult:
        module = self._load(toolset, tool)
        ctx = self.context(toolset, tool, user_id, ticket_id)
        try:
            raw = await module.run(args, ctx)
        except PermissionError:
            raise
        except Exception as exc:
            raise RuntimeError(f"{tool.name} failed: {exc}") from exc
        return _as_result(tool, raw)

    async def aclose(self) -> None:
        async with self._lock:
            self._pages.clear()
            for context in list(self._contexts.values()):
                await context.close()
            self._contexts.clear()
            if self._browser is not None:
                await self._browser.close()
                self._browser = None
            if self._playwright is not None:
                await self._playwright.stop()
                self._playwright = None
        if self._http is not None:
            await self._http.aclose()
            self._http = None


def _as_result(tool: ToolSpec, raw: Any) -> ToolResult:
    if isinstance(raw, ToolResult):
        return raw
    if isinstance(raw, dict) and "data" in raw and "summary" in raw:
        return ToolResult(data=raw["data"], summary=str(raw["summary"]))
    raise RuntimeError(f"{tool.name} failed: result must be a dict with data and summary, or a ToolResult")
