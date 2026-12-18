"""Issue or revoke an agent token. Prints the raw token once; the store keeps only its SHA-256.

    python -m toolbox.tokens issue <user_id>
    python -m toolbox.tokens revoke <token>
On the server: ssh gateway docker exec toolbox-toolbox-1 python -m toolbox.tokens issue demo
"""
import sys

from auth.store import TokenStore

from . import config


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("issue", "revoke"):
        print(__doc__)
        return 2
    store = TokenStore(config.AGENT_TOKEN_DB)
    if argv[0] == "issue":
        print(store.issue(argv[1]))
    else:
        print("revoked" if store.revoke(argv[1]) else "not found")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
