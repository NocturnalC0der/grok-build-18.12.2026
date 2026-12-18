"""OWNER: agent G1 (branch a-mcp). Default agent-token resolver until D's auth layer replaces it.

Required API:
    class FileTokenResolver:                       # implements contracts.TokenResolver
        def __init__(self, tokens_file: Path, env_tokens: str = ""): ...
            # tokens_file: JSON {"<token>": "<user_id>"}; env_tokens: "tok1:user1,tok2:user2" (TOOLBOX_TOKENS)
        def resolve(self, bearer_token: str) -> str | None
        def issue(self, user_id: str) -> str         # new random token, saved to tokens_file
"""
