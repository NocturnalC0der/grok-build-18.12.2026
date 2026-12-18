"""Settings from environment variables. Secrets come from the env file on the server, never from git."""
from __future__ import annotations

import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent          # backend/

TOOLSETS_DIR = Path(os.environ.get("TOOLBOX_TOOLSETS_DIR", BASE / "toolsets"))
DATA_DIR = Path(os.environ.get("TOOLBOX_DATA_DIR", BASE / "data"))
DB_PATH = DATA_DIR / "toolbox.sqlite"
TOKENS_FILE = DATA_DIR / "tokens.json"                 # {"<agent token>": "<user_id>"} until D's auth lands
PUBLIC_URL = os.environ.get("TOOLBOX_PUBLIC_URL", "http://localhost:8000")
UI_TOKEN = os.environ.get("TOOLBOX_UI_TOKEN", "")
PUBLIC_MODE = bool(UI_TOKEN)                               # set on gateway; strict defaults below
SIGNUP = os.environ.get("TOOLBOX_SIGNUP", "0" if PUBLIC_MODE else "1") == "1"
DEMO_PASSWORD = os.environ.get("TOOLBOX_DEMO_PASSWORD", "" if PUBLIC_MODE else "demo")
SECURE_COOKIE = PUBLIC_URL.startswith("https://")      # bearer for the phone API until B's sign-in lands
BROWSER = os.environ.get("TOOLBOX_BROWSER", "1") == "1"
TICKET_TTL_S = int(os.environ.get("TOOLBOX_TICKET_TTL_S", "600"))
WEB_DIST = Path(os.environ.get("TOOLBOX_WEB_DIST", BASE.parent / "web" / "dist"))
DOCS = os.environ.get("TOOLBOX_DOCS", "1") == "1"       # /docs + /openapi.json: on locally, off on the public server
AGENT_TOKEN_DB = Path(os.environ.get("AUTH_TOKEN_DB", DATA_DIR / "agent_tokens.sqlite"))   # D's digest store
