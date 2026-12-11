"""Tests for deterministic Gate 1 (PreToolUse) and Gate 2 (Stop) enforcement."""

from __future__ import annotations

import asyncio
import io
import json
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from cross_debate import gate_hook, server, state
from cross_debate.runners import RunnerError

CTX = SimpleNamespace(session=SimpleNamespace(client_params=SimpleNamespace(clientInfo=SimpleNamespace(name="claude-code"))))


class FakeRunner:
    def __init__(self, answers):
        self.answers = list(answers)

    async def run(self, exe, prompt, cwd, timeout):
        ans = self.answers.pop(0)
        if isinstance(ans, Exception):
            raise ans
        return ans


@pytest.fixture
def partner(monkeypatch):
    def install(answers):
        monkeypatch.setattr(server, "RUNNERS", {"antigravity": FakeRunner(answers)})
        monkeypatch.setattr(server, "available", lambda ctx: ("claude", {"antigravity": "/bin/agy"}))
    return install


def run_gate(monkeypatch, capsys, payload: dict) -> str:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    gate_hook.main()
    return capsys.readouterr().out.strip()


def enable_saved(trigger: str = "both") -> None:
    state.config_path().parent.mkdir(parents=True, exist_ok=True)
    state.config_path().write_text(json.dumps({"enabled": True, "trigger": trigger}), "utf-8")


def test_state_and_gate_hook_share_project_key(tmp_path):
    assert gate_hook.project_key(tmp_path) == state.project_key(tmp_path)
    assert gate_hook.gate_path(tmp_path) == state.gate_path(tmp_path)


def test_disabled_by_default_allows_edits_and_stop(tmp_path, monkeypatch, capsys):
    target = str(tmp_path / "app.py")
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path), "tool_name": "Edit", "tool_input": {"file_path": target},
    }) == ""
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "Stop", "cwd": str(tmp_path), "stop_hook_active": False,
    }) == ""
    # Antigravity gets empty JSON {}
    assert json.loads(run_gate(monkeypatch, capsys, {
        "hookEventName": "PreToolUse", "workspacePaths": [str(tmp_path)],
        "toolCall": {"name": "replace_file_content", "args": {"TargetFile": target}},
    })) == {}


def test_claude_gate1_blocks_edit_until_plan_debate_finishes(tmp_path, partner, monkeypatch, capsys):
    enable_saved("both")
    target = str(tmp_path / "app.py")
    edit_payload = {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path),
        "tool_name": "Edit", "tool_input": {"file_path": target},
    }

    # Before debate_plan -> denied
    out = json.loads(run_gate(monkeypatch, capsys, edit_payload))
    hso = out["hookSpecificOutput"]
    assert hso["hookEventName"] == "PreToolUse"
    assert hso["permissionDecision"] == "deny"
    assert "debate_plan" in hso["permissionDecisionReason"]

    # Round 1 returns CHALLENGE (done=False) -> STILL denied, naming debate_id
    partner(["VERDICT: CHALLENGE\nOBJECTIONS:\n- [high] missing validation", "VERDICT: APPROVE"])
    first = asyncio.run(server.debate_plan(CTX, "Initial plan", project_dir=str(tmp_path)))
    assert first["done"] is False
    out2 = json.loads(run_gate(monkeypatch, capsys, edit_payload))
    assert out2["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert first["debate_id"] in out2["hookSpecificOutput"]["permissionDecisionReason"]

    # Round 2 returns APPROVE (done=True) -> edit is now allowed and marks files_edited
    second = asyncio.run(server.debate_plan(CTX, "Revised plan", project_dir=str(tmp_path), debate_id=first["debate_id"]))
    assert second["done"] is True
    assert run_gate(monkeypatch, capsys, edit_payload) == ""
    assert gate_hook.load_gate(tmp_path)["files_edited"] is True


def test_antigravity_gate1_and_gate2_contracts(tmp_path, partner, monkeypatch, capsys):
    enable_saved("both")
    target = str(tmp_path / "app.py")
    edit_payload = {
        "hookEventName": "PreToolUse", "workspacePaths": [str(tmp_path)],
        "toolCall": {"name": "write_to_file", "args": {"TargetFile": target}},
    }

    # PreInvocation(0) injects reminder; PreInvocation(1) is quiet
    turn0 = json.loads(run_gate(monkeypatch, capsys, {
        "hookEventName": "PreInvocation", "workspacePaths": [str(tmp_path)], "invocationNum": 0,
    }))
    assert "debate_plan" in turn0["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert json.loads(run_gate(monkeypatch, capsys, {
        "hookEventName": "PreInvocation", "workspacePaths": [str(tmp_path)], "invocationNum": 1,
    })) == {}

    # Gate 1 blocks edit with Antigravity {"decision": "deny"}
    denied = json.loads(run_gate(monkeypatch, capsys, edit_payload))
    assert denied["decision"] == "deny" and "debate_plan" in denied["reason"]

    # Complete plan debate -> edit allowed
    partner(["VERDICT: APPROVE", "VERDICT: APPROVE"])
    asyncio.run(server.debate_plan(CTX, "Plan", project_dir=str(tmp_path)))
    assert json.loads(run_gate(monkeypatch, capsys, edit_payload)) == {}

    # Gate 2 blocks Stop with Antigravity {"decision": "continue"}
    stop_payload = {
        "hookEventName": "Stop", "workspacePaths": [str(tmp_path)],
        "continuationActive": False, "terminationReason": "NO_TOOL_CALL",
    }
    cont = json.loads(run_gate(monkeypatch, capsys, stop_payload))
    assert cont["decision"] == "continue" and "debate_code" in cont["reason"]

    # Anti-loop: continuationActive=True or USER_CANCELED always allows stop
    assert json.loads(run_gate(monkeypatch, capsys, {**stop_payload, "continuationActive": True})) == {}
    assert json.loads(run_gate(monkeypatch, capsys, {**stop_payload, "terminationReason": "USER_CANCELED"})) == {}

    # Complete code debate -> Stop allowed, even if agent edits again to apply agreed fixes
    asyncio.run(server.debate_code(CTX, "Summary", project_dir=str(tmp_path), files=["app.py"]))
    assert json.loads(run_gate(monkeypatch, capsys, edit_payload)) == {}
    assert json.loads(run_gate(monkeypatch, capsys, stop_payload)) == {}


def test_edits_outside_project_or_in_cross_debate_are_never_blocked(tmp_path, monkeypatch, capsys):
    enable_saved("both")
    project = tmp_path / "proj"
    project.mkdir()
    plan_file = tmp_path / "claude-plans" / "my-plan.md"

    for path in (str(plan_file), str(project / ".cross-debate" / "debates.md")):
        out = run_gate(monkeypatch, capsys, {
            "hook_event_name": "PreToolUse", "cwd": str(project),
            "tool_name": "Write", "tool_input": {"file_path": path},
        })
        assert out == ""
    assert not gate_hook.load_gate(project).get("files_edited")


def test_claude_gate2_stop_and_anti_loop(tmp_path, partner, monkeypatch, capsys):
    enable_saved("on_code")
    target = str(tmp_path / "app.py")

    # trigger=on_code does NOT block edits, but still records files_edited
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path),
        "tool_name": "Edit", "tool_input": {"file_path": target},
    }) == ""

    # Stop blocks until debate_code runs
    blocked = json.loads(run_gate(monkeypatch, capsys, {
        "hook_event_name": "Stop", "cwd": str(tmp_path), "stop_hook_active": False,
    }))
    assert blocked["decision"] == "block" and "debate_code" in blocked["reason"]

    # Anti-loop: stop_hook_active=True or subagent agent_id allows stop
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "Stop", "cwd": str(tmp_path), "stop_hook_active": True,
    }) == ""
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "Stop", "cwd": str(tmp_path), "stop_hook_active": False, "agent_id": "sub-1",
    }) == ""

    # After debate_code finishes, Stop is allowed
    partner(["VERDICT: APPROVE"])
    asyncio.run(server.debate_code(CTX, "Done", project_dir=str(tmp_path), files=["app.py"]))
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "Stop", "cwd": str(tmp_path), "stop_hook_active": False,
    }) == ""


def test_session_only_configure_overrides_saved_config_live(tmp_path, partner, monkeypatch, capsys):
    partner([])
    target = str(tmp_path / "app.py")
    edit_payload = {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path),
        "tool_name": "Edit", "tool_input": {"file_path": target},
    }

    # /debate on (session-only, save_default=False) activates Gate 1 immediately
    server.configure_debate(CTX, enabled=True, save_default=False)
    out = json.loads(run_gate(monkeypatch, capsys, edit_payload))
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"

    # /debate off (session-only) disables Gate 1 immediately, even when saved config has enabled=True
    enable_saved("both")
    server.configure_debate(CTX, enabled=False, save_default=False)
    assert run_gate(monkeypatch, capsys, edit_payload) == ""

    # Dead PID in runtime.json is ignored and falls back to saved config.json
    state.runtime_path().write_text(json.dumps({"claude": {"pid": 999_999_999, "overrides": {"enabled": False}}}), "utf-8")
    out2 = json.loads(run_gate(monkeypatch, capsys, edit_payload))
    assert out2["hookSpecificOutput"]["permissionDecision"] == "deny"

    # clear_runtime removes current PID cleanly
    server.configure_debate(CTX, enabled=False, save_default=False)
    state.clear_runtime()
    assert not state.runtime_path().exists()


def test_partner_error_fails_open_so_user_is_never_locked_out(tmp_path, partner, monkeypatch, capsys):
    enable_saved("both")
    partner([RunnerError("partner timed out")])
    with pytest.raises(RunnerError):
        asyncio.run(server.debate_plan(CTX, "Plan", project_dir=str(tmp_path)))

    # Edit is unlocked after partner outage
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path),
        "tool_name": "Edit", "tool_input": {"file_path": str(tmp_path / "app.py")},
    }) == ""


def test_turn_reset_preserves_unimplemented_plan_and_resets_after_edits(tmp_path, partner, monkeypatch, capsys):
    enable_saved("both")
    partner(["VERDICT: APPROVE"])
    asyncio.run(server.debate_plan(CTX, "Plan", project_dir=str(tmp_path)))

    # Next user message (e.g. answering USER_DECISION_NEEDED) BEFORE any edit preserves plan_debated
    out = run_gate(monkeypatch, capsys, {"hook_event_name": "UserPromptSubmit", "cwd": str(tmp_path)})
    assert out == ""  # no redundant Gate 1 warning
    assert gate_hook.load_gate(tmp_path)["plan_debated"] is True

    # Edit happens in this turn
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path),
        "tool_name": "Edit", "tool_input": {"file_path": str(tmp_path / "app.py")},
    }) == ""

    # Next user prompt AFTER edits resets the gates for the new task and injects reminder
    reminder = run_gate(monkeypatch, capsys, {"hook_event_name": "UserPromptSubmit", "cwd": str(tmp_path)})
    assert "debate_plan" in reminder
    assert gate_hook.load_gate(tmp_path)["plan_debated"] is False

    # Stale unimplemented plan (> 1h old) also resets on next user prompt
    gate_hook.save_gate(tmp_path, {"plan_debated": True, "plan_debated_at": time.time() - 7200, "files_edited": False})
    reminder2 = run_gate(monkeypatch, capsys, {"hook_event_name": "UserPromptSubmit", "cwd": str(tmp_path)})
    assert "debate_plan" in reminder2
    assert gate_hook.load_gate(tmp_path)["plan_debated"] is False


def test_partner_session_is_never_gated(tmp_path, monkeypatch, capsys):
    enable_saved("both")
    monkeypatch.setenv("CROSS_DEBATE_ACTIVE", "1")
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path),
        "tool_name": "Edit", "tool_input": {"file_path": str(tmp_path / "app.py")},
    }) == ""
    assert json.loads(run_gate(monkeypatch, capsys, {
        "hookEventName": "PreToolUse", "workspacePaths": [str(tmp_path)],
        "toolCall": {"name": "write_to_file", "args": {"TargetFile": str(tmp_path / "app.py")}},
    })) == {}


def test_gate_hook_runs_standalone_without_package_installed(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / "config.json").write_text('{"enabled": true, "trigger": "both"}', "utf-8")
    payload = {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path),
        "tool_name": "Edit", "tool_input": {"file_path": str(tmp_path / "app.py")},
    }
    env = {"PATH": "", "CROSS_DEBATE_HOME": str(home)}
    out = subprocess.run([sys.executable, "-I", gate_hook.__file__], input=json.dumps(payload),
                         capture_output=True, text=True, encoding="utf-8", env=env)
    assert out.returncode == 0
    decision = json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"]
    assert decision == "deny"


def test_post_review_fixes_are_not_blocked_by_gate1_or_gate2(tmp_path, partner, monkeypatch, capsys):
    enable_saved("both")
    partner(["VERDICT: APPROVE"])
    asyncio.run(server.debate_code(CTX, "Manual /debate-review", project_dir=str(tmp_path), files=["app.py"]))

    # User asks to apply the agreed fixes: edit and stop should both pass without looping
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "PreToolUse", "cwd": str(tmp_path),
        "tool_name": "Edit", "tool_input": {"file_path": str(tmp_path / "app.py")},
    }) == ""
    assert run_gate(monkeypatch, capsys, {
        "hook_event_name": "Stop", "cwd": str(tmp_path), "stop_hook_active": False,
    }) == ""
