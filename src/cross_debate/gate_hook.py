"""Lifecycle hook enforcing automatic two-gate debates in Claude Code and Antigravity.

Standard library only, run as a plain script: right after an install the plugin's environment
does not exist yet, so importing the package would fail in the first session.

Events handled:
- UserPromptSubmit (Claude Code) / PreInvocation with invocationNum == 0 (Antigravity):
  reset the per-project gate state when a new task begins after edits, and remind the agent of Gate 1.
- PreToolUse on file-edit tools:
  block edits inside the project until debate_plan finishes (when enabled and trigger is on_plan/both),
  and record that project files were edited in this turn.
- Stop:
  block finishing the turn until debate_code runs (when enabled, trigger is on_code/both, and files were edited).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

DEFAULTS = {
    "enabled": False,
    "partner": None,
    "trigger": "both",
    "max_rounds": 2,
    "allow_subagents": True,
    "timeout_seconds": 300,
}
PLAN_TTL_SECONDS = 3_600  # an unimplemented plan debate older than 1h expires on the next user prompt


def home_dir() -> Path:
    return Path(os.environ.get("CROSS_DEBATE_HOME") or Path.home() / ".cross-debate")


def _pid_alive(pid: int) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == STILL_ACTIVE
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def effective_settings(caller: str) -> dict:
    """Merge defaults -> saved config.json -> live session override in runtime.json (if server PID is alive)."""
    result = dict(DEFAULTS)
    home = home_dir()
    try:
        saved = json.loads((home / "config.json").read_text("utf-8"))
        if isinstance(saved, dict):
            result.update({k: v for k, v in saved.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    try:
        runtime = json.loads((home / "runtime.json").read_text("utf-8"))
    except (OSError, ValueError):
        runtime = None
    if isinstance(runtime, dict):
        # Match the calling app first, else fall back to "unknown" (e.g. generic MCP client)
        for key in (caller, "unknown"):
            entry = runtime.get(key)
            if isinstance(entry, dict) and _pid_alive(entry.get("pid")):
                overrides = entry.get("overrides")
                if isinstance(overrides, dict):
                    result.update({k: v for k, v in overrides.items() if k in DEFAULTS and v is not None})
                break
    return result


def project_dir(payload: dict) -> Path:
    """Claude sends {"cwd"}; Antigravity sends {"workspacePaths": [...], "cwd", "hookEventName"}."""
    paths = payload.get("workspacePaths")
    if isinstance(paths, list) and paths and isinstance(paths[0], str):
        return Path(paths[0])
    if isinstance(payload.get("cwd"), str) and payload["cwd"]:
        return Path(payload["cwd"])
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def project_key(root: Path) -> str:
    norm = os.path.normcase(str(root.resolve()))
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def gate_path(root: Path) -> Path:
    return home_dir() / "gates" / f"{project_key(root)}.json"


def load_gate(root: Path) -> dict:
    try:
        data = json.loads(gate_path(root).read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_gate(root: Path, data: dict) -> None:
    path = gate_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2), "utf-8")
    os.replace(tmp, path)


def _target_file(payload: dict, antigravity: bool) -> str | None:
    if antigravity:
        args = (payload.get("toolCall") or {}).get("args") or {}
        if isinstance(args, dict):
            for key in ("TargetFile", "target_file", "path", "file_path"):
                if isinstance(args.get(key), str) and args[key]:
                    return args[key]
        return None
    tool_input = payload.get("tool_input") or {}
    if isinstance(tool_input, dict):
        for key in ("file_path", "notebook_path", "path"):
            if isinstance(tool_input.get(key), str) and tool_input[key]:
                return tool_input[key]
    return None


def _is_project_file(target: str | None, root: Path) -> bool:
    """Only gate edits inside the project workspace (not ~/.claude/plans, artifacts, or .cross-debate/)."""
    if not target:
        return True  # unknown target on a file-edit tool: apply gate conservatively
    try:
        resolved_root = root.resolve()
        p = Path(target)
        resolved = (p if p.is_absolute() else resolved_root / p).resolve()
        rel = resolved.relative_to(resolved_root)
    except (OSError, ValueError):
        return False
    return not (rel.parts and rel.parts[0] == ".cross-debate")


def _emit(antigravity: bool, data: dict | str | None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if antigravity:
        print(json.dumps(data if isinstance(data, dict) else {}))
    elif isinstance(data, dict):
        print(json.dumps(data))
    elif isinstance(data, str) and data:
        print(data)


def handle_turn_start(payload: dict, antigravity: bool, root: Path, settings: dict) -> None:
    if antigravity and payload.get("invocationNum", 0) != 0:
        _emit(True, {})
        return

    gate = load_gate(root)
    now = time.time()
    plan_stale = gate.get("plan_debated") and (now - float(gate.get("plan_debated_at") or 0)) > PLAN_TTL_SECONDS
    if gate.get("files_edited") or plan_stale:
        gate = {"plan_debated": False, "files_edited": False, "code_debated": False}
        try:
            save_gate(root, gate)
        except OSError:
            pass

    trigger = settings.get("trigger", "both")
    if trigger in ("on_plan", "both") and not gate.get("plan_debated"):
        note = (
            "Cross-agent debate Gate 1 is ON: for any task that changes code, propose your plan to the partner "
            "with debate_plan BEFORE editing project files (edits are blocked until debate_plan finishes)."
        )
        if trigger == "both":
            note += " When done implementing, call debate_code once on the full git diff before finishing."
        if antigravity:
            _emit(True, {"injectSteps": [{"systemMessage": {"systemMessage": note}}]})
        else:
            _emit(False, note)
        return
    if antigravity:
        _emit(True, {})


def handle_pre_tool_use(payload: dict, antigravity: bool, root: Path, settings: dict) -> None:
    target = _target_file(payload, antigravity)
    if not _is_project_file(target, root):
        _emit(antigravity, {} if antigravity else None)
        return

    gate = load_gate(root)
    trigger = settings.get("trigger", "both")
    if trigger in ("on_plan", "both") and not gate.get("plan_debated"):
        open_plan = gate.get("open_plan")
        if isinstance(open_plan, dict) and open_plan.get("debate_id"):
            did = open_plan["debate_id"]
            r = open_plan.get("round", 1)
            mr = open_plan.get("max_rounds", settings.get("max_rounds", 2))
            v = open_plan.get("verdict", "CHALLENGE")
            reason = (
                f"Blocked by cross-agent-debate (Gate 1): plan debate `{did}` is still open "
                f"(round {r}/{mr}, verdict {v}). Address the partner's objections with "
                f"debate_plan(proposal=..., debate_id=\"{did}\", project_dir=\"{root.resolve()}\") "
                "before editing project files."
            )
        else:
            reason = (
                f"Blocked by cross-agent-debate (Gate 1): automatic debate mode is ON (trigger: {trigger}). "
                "Before editing any file in this project, propose your plan to the partner by calling "
                f"debate_plan(proposal=..., context=..., files=..., project_dir=\"{root.resolve()}\") "
                "and finish the debate rounds first."
            )
        if antigravity:
            _emit(True, {"decision": "deny", "reason": reason})
        else:
            _emit(False, {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            })
        return

    # Edit is allowed: record that project files were edited in this turn so Gate 2 (Stop) knows
    if not gate.get("files_edited"):
        gate["files_edited"] = True
        try:
            save_gate(root, gate)
        except OSError:
            pass
    _emit(antigravity, {} if antigravity else None)


def handle_stop(payload: dict, antigravity: bool, root: Path, settings: dict) -> None:
    # Anti-loop guards: never ask the agent to continue twice in the same turn
    if antigravity:
        if payload.get("continuationActive") or payload.get("terminationReason") not in (None, "", "NO_TOOL_CALL"):
            _emit(True, {})
            return
    else:
        if payload.get("stop_hook_active") or payload.get("agent_id"):
            return

    trigger = settings.get("trigger", "both")
    gate = load_gate(root)
    if trigger in ("on_code", "both") and gate.get("files_edited") and not gate.get("code_debated"):
        open_code = gate.get("open_code")
        if isinstance(open_code, dict) and open_code.get("debate_id"):
            did = open_code["debate_id"]
            r = open_code.get("round", 1)
            mr = open_code.get("max_rounds", settings.get("max_rounds", 2))
            v = open_code.get("verdict", "CHALLENGE")
            reason = (
                f"Cross-agent debate Gate 2: code review `{did}` is still open (round {r}/{mr}, verdict {v}). "
                f"Finish it with debate_code(..., debate_id=\"{did}\", project_dir=\"{root.resolve()}\") "
                "and show the Verdict Card before finishing."
            )
        else:
            reason = (
                "Cross-agent debate Gate 2: you edited project files in this turn without running debate_code. "
                "Run `git diff HEAD` (plus `git status --porcelain` for new untracked files), call "
                f"debate_code(summary=..., git_diff=..., files=..., project_dir=\"{root.resolve()}\") once, "
                "fix any agreed issues, and show the Verdict Card before finishing."
            )
        if antigravity:
            _emit(True, {"decision": "continue", "reason": reason})
        else:
            _emit(False, {"decision": "block", "reason": reason})
        return
    if antigravity:
        _emit(True, {})


def main() -> None:
    raw = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
    try:
        payload = json.loads(raw.lstrip("\ufeff")) if raw.strip() else {}
    except ValueError:
        payload = {}
    payload = payload if isinstance(payload, dict) else {}
    antigravity = "hookEventName" in payload
    caller = "antigravity" if antigravity else "claude"

    # Never gate the partner running inside a disposable copy
    if os.environ.get("CROSS_DEBATE_ACTIVE") == "1":
        _emit(antigravity, {} if antigravity else None)
        return

    settings = effective_settings(caller)
    if settings.get("enabled") is not True:
        _emit(antigravity, {} if antigravity else None)
        return

    event = payload.get("hookEventName") if antigravity else payload.get("hook_event_name")
    root = project_dir(payload)

    if event in ("UserPromptSubmit", "PreInvocation"):
        handle_turn_start(payload, antigravity, root, settings)
    elif event == "PreToolUse":
        handle_pre_tool_use(payload, antigravity, root, settings)
    elif event == "Stop":
        handle_stop(payload, antigravity, root, settings)
    elif antigravity:
        _emit(True, {})


if __name__ == "__main__":
    main()
