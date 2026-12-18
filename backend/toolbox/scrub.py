"""Scrub vault secrets out of anything we show to an agent, a log, or a phone."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def scrub(obj: Any, secret_values: list[str]) -> Any:
    """Deep copy of obj. Every secret of length >= 4 is replaced inside strings."""
    secrets = sorted(
        {s for s in secret_values if isinstance(s, str) and len(s) >= 4},
        key=len,
        reverse=True,
    )
    return _scrub(obj, secrets)


def _scrub(obj: Any, secrets: list[str]) -> Any:
    if isinstance(obj, str):
        out = obj
        for secret in secrets:
            if secret in out:
                out = out.replace(secret, "[redacted]")
        return out
    if isinstance(obj, dict):
        return {
            (_scrub(k, secrets) if isinstance(k, str) else k): _scrub(v, secrets)
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_scrub(v, secrets) for v in obj]
    if isinstance(obj, tuple):
        return tuple(_scrub(v, secrets) for v in obj)
    return obj


def args_hash(name: str, args: dict[str, Any]) -> str:
    payload = json.dumps({"tool": name, "args": args}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def _is_handle(value: str) -> bool:
    if value.count(":") != 1 or " " in value:
        return False
    kind, label = value.split(":", 1)
    return bool(kind) and bool(label)


def redact_args(args: Any, masks: list[dict[str, str]]) -> Any:
    """Replace string args that are vault handles ("kind:label") with their mask."""
    by_handle = {
        m["handle"]: m.get("mask", m["handle"])
        for m in masks
        if isinstance(m.get("handle"), str) and _is_handle(m["handle"])
    }
    return _redact(args, by_handle)


def _redact(obj: Any, by_handle: dict[str, str]) -> Any:
    if isinstance(obj, str):
        return by_handle.get(obj, obj)
    if isinstance(obj, dict):
        return {k: _redact(v, by_handle) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact(v, by_handle) for v in obj]
    if isinstance(obj, tuple):
        return tuple(_redact(v, by_handle) for v in obj)
    return obj


def summary_for_phone(app: str, tool_name: str, redacted_args: dict[str, Any]) -> str:
    parts: list[str] = []
    for key, value in redacted_args.items():
        if isinstance(value, (dict, list)):
            shown = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
        else:
            shown = value
        parts.append(f"{key}={shown}")
    return f"{app} · {tool_name} · " + " ".join(parts)
