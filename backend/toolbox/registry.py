"""OWNER: agent G1 (branch a-mcp). Loads toolsets/*/toolset.json. Implements contracts.ToolLookup.

Required API:
    class Registry:
        def __init__(self, toolsets_dir: Path): ...
        def load(self) -> None                       # (re)read every toolset.json
        def toolsets(self) -> list[Toolset]
        def tools_for(self, user_id: str) -> list[ToolSpec]   # today: every tool of every toolset
        def find(self, tool_name: str) -> tuple[Toolset, ToolSpec]   # KeyError if unknown
"""
