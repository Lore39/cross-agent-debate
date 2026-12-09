"""Settings (saved defaults + in-session overrides) and debate memory keyed by debate_id.

One MCP server process lives as long as one client session, so module-level dicts are the session.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

DEFAULTS = {
    "enabled": False,
    "partner": None,
    "trigger": "both",
    "max_rounds": 2,
    "allow_subagents": True,
    "timeout_seconds": 300,
}
TRIGGERS = ("on_plan", "on_code", "both")

_session: dict = {}
_debates: dict[str, dict] = {}


def config_path() -> Path:
    home = os.environ.get("CROSS_DEBATE_HOME") or Path.home() / ".cross-debate"
    return Path(home) / "config.json"


def load_saved() -> dict:
    try:
        data = json.loads(config_path().read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if k in DEFAULTS} if isinstance(data, dict) else {}


def settings() -> dict:
    return {**DEFAULTS, **load_saved(), **_session}


def update(changes: dict, save_default: bool = False) -> dict:
    changes = {k: v for k, v in changes.items() if v is not None and k in DEFAULTS}
    _session.update(changes)
    if save_default:
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({**load_saved(), **changes}, indent=2), "utf-8")
        os.replace(tmp, path)  # atomic: a crash never leaves a half-written config
    return settings()


def new_debate(kind: str, partner: str) -> str:
    debate_id = uuid.uuid4().hex[:12]
    _debates[debate_id] = {"kind": kind, "partner": partner, "rounds": []}
    return debate_id


def get_debate(debate_id: str) -> dict | None:
    return _debates.get(debate_id)
