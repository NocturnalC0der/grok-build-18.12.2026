"""OWNER: agent G2 (branch a-runner). Runs one tool script. Implements contracts.Runner.

Required API:
    class ToolRunner:
        def __init__(self, vault: Vault, browser: bool = True): ...
        async def run(self, toolset, tool, args, user_id, ticket_id) -> ToolResult
        async def aclose(self) -> None
"""
