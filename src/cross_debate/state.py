"""Settings (saved defaults + in-session overrides) and debate memory keyed by debate_id.

One MCP server process lives as long as one client session, so module-level dicts are the session.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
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
LOG_FILE = ".cross-debate/debates.md"  # inside the project: shared by every app that works on it

_session: dict = {}
_debates: dict[str, dict] = {}


def config_path() -> Path:
    home = os.environ.get("CROSS_DEBATE_HOME") or Path.home() / ".cross-debate"
    return Path(home) / "config.json"


def runtime_path() -> Path:
    return config_path().parent / "runtime.json"


def project_key(project_root: Path) -> str:
    norm = os.path.normcase(str(project_root.resolve()))
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def gate_path(project_root: Path) -> Path:
    return config_path().parent / "gates" / f"{project_key(project_root)}.json"


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2), "utf-8")
    os.replace(tmp, path)  # atomic: a crash never leaves a half-written file


def load_saved() -> dict:
    try:
        data = json.loads(config_path().read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if k in DEFAULTS} if isinstance(data, dict) else {}


def settings() -> dict:
    return {**DEFAULTS, **load_saved(), **_session}


def save_runtime(caller: str | None = None) -> None:
    """Expose in-session /debate on|off overrides to short-lived hook scripts while this server lives."""
    path = runtime_path()
    try:
        data = json.loads(path.read_text("utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[caller or "unknown"] = {"pid": os.getpid(), "overrides": dict(_session)}
    try:
        _write_json(path, data)
    except OSError:
        pass


def clear_runtime() -> None:
    """Remove this server PID's live overrides on clean exit."""
    path = runtime_path()
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    pid = os.getpid()
    kept = {k: v for k, v in data.items() if not (isinstance(v, dict) and v.get("pid") == pid)}
    if len(kept) == len(data):
        return
    try:
        if kept:
            _write_json(path, kept)
        else:
            path.unlink(missing_ok=True)
    except OSError:
        pass


def update(changes: dict, save_default: bool = False, caller: str | None = None) -> dict:
    changes = {k: v for k, v in changes.items() if v is not None and k in DEFAULTS}
    _session.update(changes)
    if save_default:
        _write_json(config_path(), {**load_saved(), **changes})
    if _session:
        save_runtime(caller)
    return settings()


def record_gate(
    project_root: Path,
    *,
    kind: str,
    done: bool,
    debate_id: str | None = None,
    round_no: int = 0,
    max_rounds: int = 2,
    verdict: str = "",
    partner_error: bool = False,
) -> None:
    """Update the per-project gate state read by gate_hook.py."""
    path = gate_path(project_root)
    try:
        gate = json.loads(path.read_text("utf-8"))
        if not isinstance(gate, dict):
            gate = {}
    except (OSError, ValueError):
        gate = {}
    if kind == "plan":
        if done or partner_error:
            gate["plan_debated"] = True
            gate["plan_debated_at"] = time.time()
            gate.pop("open_plan", None)
        else:
            gate["plan_debated"] = False
            gate["open_plan"] = {"debate_id": debate_id, "round": round_no, "max_rounds": max_rounds, "verdict": verdict}
    elif kind == "code":
        if done or partner_error:
            gate["code_debated"] = True
            gate["plan_debated"] = True  # allow applying the agreed review fixes without a new Gate 1 block
            gate["plan_debated_at"] = time.time()
            gate.pop("open_code", None)
        else:
            gate["code_debated"] = False
            gate["open_code"] = {"debate_id": debate_id, "round": round_no, "max_rounds": max_rounds, "verdict": verdict}
    try:
        _write_json(path, gate)
    except OSError:
        pass


def append_log(project_root: Path, entry: str) -> Path:
    """Newest entry first: agents read files from the top, so recent decisions must come first."""
    path = project_root / LOG_FILE
    if not path.parent.is_dir():
        path.parent.mkdir()
        # Local by default: diffs and plans stay off GitHub, and a cloned repo does not ship "decisions".
        (path.parent / ".gitignore").write_text("*\n", "utf-8")
    old = path.read_text("utf-8") if path.exists() else ""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(entry + old, "utf-8")
    # shortcut: two apps writing in the same instant can lose one entry; fine for one user, add a lock file if that changes
    os.replace(tmp, path)
    return path


def new_debate(kind: str, partner: str) -> str:
    debate_id = uuid.uuid4().hex[:12]
    _debates[debate_id] = {"kind": kind, "partner": partner, "rounds": []}
    return debate_id


def get_debate(debate_id: str) -> dict | None:
    return _debates.get(debate_id)
