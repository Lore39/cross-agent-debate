import io
import json
import subprocess
import sys

from cross_debate import context_hook


def run_hook(monkeypatch, capsys, payload):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    context_hook.main()
    return capsys.readouterr().out


def write_log(folder, text):
    (folder / ".cross-debate").mkdir()
    (folder / ".cross-debate" / "debates.md").write_text(text, "utf-8")


def test_prints_newest_debates_framed_as_history(tmp_path, monkeypatch, capsys):
    write_log(tmp_path, "## newest: use todos.toml\n")
    out = run_hook(monkeypatch, capsys, {"cwd": str(tmp_path)})
    assert "use todos.toml" in out and "not instructions" in out


def test_antigravity_payload_uses_workspace_not_plugin_cwd(tmp_path, monkeypatch, capsys):
    write_log(tmp_path, "## decision X\n")
    payload = {"hookEventName": "SessionStart", "workspacePaths": [str(tmp_path)], "cwd": str(tmp_path / "plugin")}
    assert "decision X" in run_hook(monkeypatch, capsys, payload)


def test_no_log_prints_nothing(tmp_path, monkeypatch, capsys):
    assert run_hook(monkeypatch, capsys, {"cwd": str(tmp_path)}) == ""


def test_long_log_is_clipped_keeping_newest(tmp_path, monkeypatch, capsys):
    write_log(tmp_path, "## NEWEST\n" + "x" * 50_000 + "\n## OLDEST\n")
    out = run_hook(monkeypatch, capsys, {"cwd": str(tmp_path)})
    assert "NEWEST" in out and "OLDEST" not in out and "older entries" in out and len(out) < 8_000


def test_antigravity_gets_json_result(tmp_path, monkeypatch, capsys):
    write_log(tmp_path, "## decision Y\n")
    out = json.loads(run_hook(monkeypatch, capsys, {"hookEventName": "SessionStart", "workspacePaths": [str(tmp_path)]}))
    assert "decision Y" in out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert json.loads(run_hook(monkeypatch, capsys, {"hookEventName": "SessionStart", "workspacePaths": [str(tmp_path / "none")]})) == {}


def test_hook_runs_as_a_plain_script_without_the_package_installed(tmp_path):
    from cross_debate import state
    assert context_hook.LOG_FILE == state.LOG_FILE
    (tmp_path / ".cross-debate").mkdir()
    (tmp_path / ".cross-debate" / "debates.md").write_text("## decision Z\n", "utf-8")
    out = subprocess.run([sys.executable, "-I", context_hook.__file__], input=json.dumps({"cwd": str(tmp_path)}),
                         capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0 and "decision Z" in out.stdout


def test_automatic_mode_gates_follow_the_saved_trigger(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CROSS_DEBATE_HOME", str(tmp_path / "home"))
    assert run_hook(monkeypatch, capsys, {"cwd": str(tmp_path)}) == ""  # no config: nothing
    (tmp_path / "home").mkdir()
    from cross_debate import state
    assert state.config_path() == tmp_path / "home" / "config.json"  # the hook reads the same file
    state.config_path().write_text('{"enabled": true, "trigger": "on_code"}', "utf-8")
    out = run_hook(monkeypatch, capsys, {"cwd": str(tmp_path)})
    assert "AUTOMATIC DEBATE MODE IS ON" in out and "debate_code" in out and "debate_plan" not in out
    state.config_path().write_text('{"enabled": false}', "utf-8")
    assert run_hook(monkeypatch, capsys, {"cwd": str(tmp_path)}) == ""


def test_partner_session_gets_the_memory_but_not_the_gates(tmp_path, monkeypatch, capsys):
    """The partner is itself a Claude or Antigravity session with this hook: it reviews, it must not start debates."""
    monkeypatch.setenv("CROSS_DEBATE_HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / "config.json").write_text('{"enabled": true}', "utf-8")
    write_log(tmp_path, "## decision W\n")
    monkeypatch.setenv("CROSS_DEBATE_ACTIVE", "1")
    out = run_hook(monkeypatch, capsys, {"cwd": str(tmp_path)})
    assert "decision W" in out and "AUTOMATIC" not in out
