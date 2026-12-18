"""OWNER: agent G1 (branch a-mcp). The MCP endpoint (Streamable HTTP).

Required API:
    class McpMount:
        app: ASGI app            # mounted by app.py at /mcp
        def lifespan(self) -> AsyncContextManager   # app.py enters it in its own lifespan

    def build_mcp(gate: Gate, lookup: ToolLookup, vault: Vault, resolver: TokenResolver) -> McpMount
"""
