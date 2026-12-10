import os
import stat

from cross_debate import discovery
from cross_debate.diff_filter import filter_diff
from cross_debate.prompts import build_prompt, has_high_objection, parse_verdict
from cross_debate.runners import RUNNERS


def make_exe(folder, name):
    """A runnable stub: npm-style .cmd wrapper on Windows, executable script elsewhere."""
    path = folder / (f"{name}.cmd" if os.name == "nt" else name)
    path.write_text("@echo off\n" if os.name == "nt" else "#!/bin/sh\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def test_find_binary_on_path_and_known_dir(tmp_path, monkeypatch):
    on_path, known = tmp_path / "p", tmp_path / "k"
    on_path.mkdir(), known.mkdir()
    make_exe(on_path, "claude")
    agy = make_exe(known, "agy")
    monkeypatch.setenv("PATH", str(on_path))
    assert discovery.find_binary(["claude"]).lower().startswith(str(on_path).lower())
    assert discovery.find_binary(["agy"]) is None
    assert os.path.samefile(discovery.find_binary(["agy"], [str(known)]), agy)
    assert discovery.find_binary(["agy"], ["%NOT_SET_VAR%/bin", str(tmp_path / "missing")]) is None


def test_find_partners_excludes_caller(tmp_path, monkeypatch):
    make_exe(tmp_path, "claude"), make_exe(tmp_path, "agy")
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(RUNNERS["claude"], "known_dirs", ())
    monkeypatch.setattr(RUNNERS["antigravity"], "known_dirs", ())
    assert set(discovery.find_partners("claude", RUNNERS)) == {"antigravity"}
    assert set(discovery.find_partners("antigravity", RUNNERS)) == {"claude"}
    assert set(discovery.find_partners(None, RUNNERS)) == {"claude", "antigravity"}


def test_detect_caller():
    assert discovery.detect_caller("claude-code", RUNNERS, env={}) == "claude"
    assert discovery.detect_caller("Antigravity", RUNNERS, env={}) == "antigravity"
    assert discovery.detect_caller("generic-client", RUNNERS, env={"CLAUDECODE": "1"}) == "claude"
    assert discovery.detect_caller("generic-client", RUNNERS, env={}) is None
    # agy launched from a Claude Code terminal inherits CLAUDECODE: its own marker must win
    assert discovery.detect_caller("generic-client", RUNNERS, env={"CLAUDECODE": "1", "ANTIGRAVITY_AGENT": "1"}) == "antigravity"
    assert discovery.detect_caller("claude-code", RUNNERS, env={"CROSS_DEBATE_CALLER": "antigravity"}) == "antigravity"


def test_filter_diff_drops_noise_and_truncates():
    diff = (
        "diff --git a/src/a.py b/src/a.py\n+x = 1\n"
        "diff --git a/package-lock.json b/package-lock.json\n+{}\n"
        "diff --git a/dist/app.js b/dist/app.js\n+bundle\n"
        "diff --git a/.cross-debate/debates.md b/.cross-debate/debates.md\n+old debate\n"
        "diff --git a/logo.png b/logo.png\nBinary files a/logo.png and b/logo.png differ\n"
        "diff --git a/big.py b/big.py\n" + "+y\n" * 5000
    )
    out = filter_diff(diff, max_file_chars=1000)
    assert "+x = 1" in out
    assert "+{}" not in out and "bundle" not in out and "Binary files" not in out and "old debate" not in out
    assert "omitted from review: package-lock.json, dist/app.js, .cross-debate/debates.md, logo.png" in out
    assert "truncated" in out and len(out) < 2000


def test_filter_diff_drops_secrets():
    diff = "diff --git a/.env.local b/.env.local\n+API_KEY=abc\ndiff --git a/certs/server.pem b/certs/server.pem\n+KEY\n"
    out = filter_diff(diff)
    assert "API_KEY" not in out and "+KEY" not in out and "possible secret" in out


def test_filter_diff_total_budget():
    diff = "".join(f"diff --git a/f{i}.py b/f{i}.py\n" + "+z\n" * 100 for i in range(10))
    out = filter_diff(diff, max_total_chars=1000)
    assert "(size limit)" in out


def test_prompt_and_verdict():
    p = build_prompt("plan", "MATERIAL", partner="antigravity", orchestrator="claude", round_no=1, max_rounds=2,
                     files=["src/a.py"], context="user wants X")
    assert "DISPOSABLE COPY" in p and "MATERIAL" in p and "- src/a.py" in p and "user wants X" in p
    assert parse_verdict("**VERDICT:** challenge") == "CHALLENGE"
    assert parse_verdict("no verdict here") == "UNKNOWN"
    assert has_high_objection("- [HIGH] x") and not has_high_objection("- [medium] x")
    fixed = "VERDICT: APPROVE\nAGREEMENTS:\n- fixes my [high] objection\nOBJECTIONS:\n- [low] naming"
    assert not has_high_objection(fixed)  # a [high] quoted among the agreements is not an open objection
