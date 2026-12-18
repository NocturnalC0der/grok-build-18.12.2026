"""OWNER: agent G1 (branch a-mcp). Loads toolsets/*/toolset.json. Implements contracts.ToolLookup.

Required API:
    class Registry:
        def __init__(self, toolsets_dir: Path): ...
        def load(self) -> None                       # (re)read every toolset.json
        def toolsets(self) -> list[Toolset]
        def tools_for(self, user_id: str) -> list[ToolSpec]   # today: every tool of every toolset
        def find(self, tool_name: str) -> tuple[Toolset, ToolSpec]   # KeyError if unknown
"""
from __future__ import annotations

import json
from pathlib import Path

from .contracts import Toolset, ToolSpec


class Registry:
    def __init__(self, toolsets_dir: Path):
        self._dir = Path(toolsets_dir)
        self._toolsets: list[Toolset] = []
        self._by_name: dict[str, tuple[Toolset, ToolSpec]] = {}
        self.load()

    def load(self) -> None:
        toolsets: list[Toolset] = []
        by_name: dict[str, tuple[Toolset, ToolSpec]] = {}
        if self._dir.is_dir():
            for manifest in sorted(self._dir.glob("*/toolset.json")):
                data = json.loads(manifest.read_text(encoding="utf-8"))
                tools = [_tool_spec(raw) for raw in data.get("tools") or []]
                toolset = Toolset(
                    app=data["app"],
                    host=data["host"],
                    login=data.get("login"),
                    tools=tools,
                    path=manifest.parent,
                )
                for spec in tools:
                    if spec.name in by_name:
                        raise ValueError(f"duplicate tool name {spec.name}")
                    by_name[spec.name] = (toolset, spec)
                toolsets.append(toolset)
        self._toolsets = toolsets
        self._by_name = by_name

    def toolsets(self) -> list[Toolset]:
        return list(self._toolsets)

    def tools_for(self, user_id: str) -> list[ToolSpec]:
        # Per-user installs are not filtered yet: every loaded tool is offered.
        if not isinstance(user_id, str):
            raise TypeError("user_id must be a string")
        return [spec for toolset in self._toolsets for spec in toolset.tools]

    def find(self, tool_name: str) -> tuple[Toolset, ToolSpec]:
        found = self._by_name.get(tool_name)
        if found is None:
            raise KeyError(tool_name)
        return found


def _tool_spec(raw: dict) -> ToolSpec:
    schema = raw.get("input_schema") or {"type": "object", "properties": {}}
    return ToolSpec(
        name=raw["name"],
        description=raw.get("description") or "",
        tool_class=raw["class"],
        runner=raw["runner"],
        script=raw["script"],
        input_schema=schema,
        handles=list(raw.get("handles") or []),
    )
