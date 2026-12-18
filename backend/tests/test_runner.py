"""Tool runner: echo toolset, handle checks, and a local browser page."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from toolbox.contracts import ToolResult, ToolSpec, Toolset
from toolbox.runner import ToolRunner
from toolbox.vault_stub import StubVault

ECHO_DIR = Path(__file__).resolve().parents[1] / "toolsets" / "echo"


def echo_toolset() -> tuple[Toolset, dict[str, ToolSpec]]:
    raw = json.loads((ECHO_DIR / "toolset.json").read_text())
    tools = [
        ToolSpec(
            name=item["name"],
            description=item["description"],
            tool_class=item["class"],
            runner=item["runner"],
            script=item["script"],
            input_schema=item["input_schema"],
            handles=list(item.get("handles", [])),
        )
        for item in raw["tools"]
    ]
    toolset = Toolset(
        app=raw["app"],
        host=raw["host"],
        login=raw.get("login"),
        tools=tools,
        path=ECHO_DIR,
    )
    return toolset, {tool.name: tool for tool in tools}


def _tool(name: str, runner: str, script: str, handles: list[str] | None = None) -> ToolSpec:
    return ToolSpec(
        name=name,
        description="",
        tool_class="read",
        runner=runner,  # type: ignore[arg-type]
        script=script,
        input_schema={},
        handles=handles or [],
    )


@pytest.fixture
async def runner():
    instance = ToolRunner(StubVault(), browser=False)
    try:
        yield instance
    finally:
        await instance.aclose()


async def test_echo_read_returns_message(runner: ToolRunner):
    toolset, tools = echo_toolset()
    result = await runner.run(toolset, tools["echo_read"], {"message": "hi"}, "demo", None)
    assert isinstance(result, ToolResult)
    assert result.data == {"echo": "hi"}
    assert result.summary == "echoed 2 chars"


async def test_echo_pay_with_ticket_returns_card_number(runner: ToolRunner):
    toolset, tools = echo_toolset()
    result = await runner.run(
        toolset,
        tools["echo_pay"],
        {"amount_eur": 12.5, "card": "card:visa"},
        "demo",
        "t1",
    )
    assert result.data == {"paid_eur": 12.5, "card_used": "4242424242424242"}
    assert result.summary == "paid 12.5 EUR"


async def test_echo_pay_without_ticket_raises(runner: ToolRunner):
    toolset, tools = echo_toolset()
    with pytest.raises(PermissionError):
        await runner.run(
            toolset,
            tools["echo_pay"],
            {"amount_eur": 1, "card": "card:visa"},
            "demo",
            None,
        )


async def test_handle_kind_not_on_tool_raises(runner: ToolRunner):
    toolset, tools = echo_toolset()
    with pytest.raises(PermissionError):
        await runner.run(
            toolset,
            tools["echo_pay"],
            {"amount_eur": 1, "card": "addr:home"},
            "demo",
            "t1",
        )


async def test_script_error_is_wrapped(tmp_path: Path):
    (tmp_path / "boom.py").write_text("async def run(args, ctx):\n    raise ValueError('nope')\n")
    toolset = Toolset(app="t", host="example.org", login=None, tools=[], path=tmp_path)
    instance = ToolRunner(StubVault(), browser=False)
    try:
        with pytest.raises(RuntimeError, match="boom failed: nope"):
            await instance.run(toolset, _tool("boom", "python", "boom.py"), {}, "demo", None)
    finally:
        await instance.aclose()


async def test_toolresult_passes_through(tmp_path: Path):
    (tmp_path / "ok.py").write_text(
        "from toolbox.contracts import ToolResult\n"
        "async def run(args, ctx):\n"
        "    return ToolResult(data={'ok': True}, summary='done')\n"
    )
    toolset = Toolset(app="t", host="example.org", login=None, tools=[], path=tmp_path)
    instance = ToolRunner(StubVault(), browser=False)
    try:
        result = await instance.run(toolset, _tool("ok", "python", "ok.py"), {}, "demo", None)
    finally:
        await instance.aclose()
    assert result == ToolResult(data={"ok": True}, summary="done")


async def test_html_soup(tmp_path: Path):
    (tmp_path / "parse.py").write_text(
        "async def run(args, ctx):\n"
        "    doc = ctx.soup(\"<html><p id='a'>hi</p></html>\")\n"
        "    return {'data': {'text': doc.select_one('#a').get_text()}, 'summary': 'parsed'}\n"
    )
    toolset = Toolset(app="t", host="example.org", login=None, tools=[], path=tmp_path)
    instance = ToolRunner(StubVault(), browser=False)
    try:
        result = await instance.run(toolset, _tool("parse", "html", "parse.py"), {}, "demo", None)
    finally:
        await instance.aclose()
    assert result.data == {"text": "hi"}


async def test_http_client_timeout_is_20s(tmp_path: Path):
    (tmp_path / "probe.py").write_text(
        "async def run(args, ctx):\n"
        "    return {'data': {'read': ctx.http.timeout.read}, 'summary': 'http'}\n"
    )
    toolset = Toolset(app="t", host="example.org", login=None, tools=[], path=tmp_path)
    instance = ToolRunner(StubVault(), browser=False)
    try:
        result = await instance.run(toolset, _tool("probe", "http", "probe.py"), {}, "demo", None)
    finally:
        await instance.aclose()
    assert result.data["read"] == 20.0


async def test_login_handle_allowed_without_kind(tmp_path: Path):
    (tmp_path / "login.py").write_text(
        "async def run(args, ctx):\n"
        "    return {'data': {'token': ctx.secret('login:echo')}, 'summary': 'login'}\n"
    )
    vault = StubVault(entries={
        "demo": {
            "login:echo": {
                "kind": "login",
                "label": "Echo",
                "mask": "signed in",
                "value": "secret-token",
            },
        }
    })
    toolset = Toolset(app="echo", host="example.org", login="login:echo", tools=[], path=tmp_path)
    instance = ToolRunner(vault, browser=False)
    try:
        result = await instance.run(toolset, _tool("login", "python", "login.py"), {}, "demo", "t1")
    finally:
        await instance.aclose()
    assert result.data == {"token": "secret-token"}


async def test_browser_reads_local_title(tmp_path: Path):
    html_path = tmp_path / "page.html"
    html_path.write_text(
        "<!doctype html><html><head><title>Hello Toolbox</title></head><body>ok</body></html>",
        encoding="utf-8",
    )
    toolset = Toolset(app="local", host="localhost", login=None, tools=[], path=tmp_path)
    tool = _tool("read_title", "browser", "unused.py")
    instance = ToolRunner(StubVault(), browser=True)
    try:
        ctx = instance.context(toolset, tool, "demo", None)
        try:
            page = await ctx.page()
        except Exception as exc:
            pytest.skip(f"Chromium cannot start: {exc}")
        await page.goto(html_path.as_uri())
        assert await page.title() == "Hello Toolbox"
    finally:
        await instance.aclose()
