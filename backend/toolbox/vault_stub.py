"""In-memory vault for step A's own tests and the first deploy, until B's real vault lands.

Same interface as contracts.Vault. Test values only.
"""
from __future__ import annotations


class StubVault:
    def __init__(self, entries: dict[str, dict[str, dict[str, str]]] | None = None,
                 hosts: dict[str, str] | None = None):
        # entries[user_id][handle] = {"kind", "label", "mask", "value"}
        self._entries = entries or {
            "demo": {
                "addr:home": {"kind": "addr", "label": "Home", "mask": "Home, Vienna 1xxx",
                              "value": "Testgasse 1, 1010 Wien"},
                "card:visa": {"kind": "card", "label": "Visa", "mask": "Visa •••• 4242",
                              "value": "4242424242424242"},
            }
        }
        # optional: handle -> the only host it may be released to (None = any toolset host)
        self._hosts = hosts or {}

    def list_masks(self, user_id: str) -> list[dict[str, str]]:
        return [{"handle": h, "kind": e["kind"], "label": e["label"], "mask": e["mask"]}
                for h, e in self._entries.get(user_id, {}).items()]

    def secret(self, user_id: str, handle: str, host: str, ticket_id: str | None) -> str:
        entry = self._entries.get(user_id, {}).get(handle)
        if entry is None:
            raise PermissionError(f"unknown handle {handle}")
        allowed = self._hosts.get(handle)
        if allowed and allowed != host:
            raise PermissionError(f"{handle} is not released to {host}")
        if entry["kind"] in ("card", "login") and ticket_id is None:
            raise PermissionError(f"{handle} needs an approved ticket")
        return entry["value"]

    def all_values(self, user_id: str) -> list[str]:
        return [e["value"] for e in self._entries.get(user_id, {}).values()]
