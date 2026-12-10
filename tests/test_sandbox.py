import os
import stat
import subprocess
import sys
import threading
import time

import pytest

from cross_debate import sandbox
from cross_debate.sandbox import git, partner_copy, relink


def make_repo(path):
    path.mkdir()
    git(path, "init", "--quiet")
    (path / "app.py").write_text("v1\n", "utf-8")
    (path / ".gitignore").write_text(".env\n.cross-debate/\n", "utf-8")
    git(path, "add", "-A")
    git(path, "commit", "--quiet", "-m", "init")
    return path


def test_git_repo_partner_edits_stay_in_the_copy(tmp_path):
    root = make_repo(tmp_path / "repo")
    (root / "app.py").write_text("v2 uncommitted\n", "utf-8")  # user's work in progress
    (root / "new.py").write_text("untracked\n", "utf-8")
    (root / ".env").write_text("SECRET=1\n", "utf-8")
    (root / ".cross-debate").mkdir()
    (root / ".cross-debate" / "debates.md").write_text("## past debate\n", "utf-8")
    status_before = git(root, "status", "--porcelain")

    with partner_copy(root) as (cwd, changes, to_real):
        assert cwd != root
        assert (cwd / "app.py").read_text("utf-8") == "v2 uncommitted\n"  # sees the work in progress
        assert (cwd / "new.py").exists() and not (cwd / ".env").exists()  # untracked yes, ignored secrets no
        assert (cwd / ".cross-debate" / "debates.md").exists()  # shared memory travels along
        (cwd / "app.py").write_text("v3 partner fix\n", "utf-8")
        (cwd / "NOTES.txt").write_text("hello\n", "utf-8")
        patch = changes()

    assert "+v3 partner fix" in patch and "NOTES.txt" in patch and ".cross-debate" not in patch
    assert (root / "app.py").read_text("utf-8") == "v2 uncommitted\n" and not (root / "NOTES.txt").exists()
    assert git(root, "status", "--porcelain") == status_before  # index and files untouched
    assert len(git(root, "worktree", "list").splitlines()) == 1  # copy cleaned up
    assert not cwd.exists()


def test_subfolder_of_repo(tmp_path):
    root = make_repo(tmp_path / "repo")
    (root / "pkg").mkdir()
    (root / "pkg" / "mod.py").write_text("x\n", "utf-8")
    with partner_copy(root / "pkg") as (cwd, changes, to_real):
        assert (cwd / "mod.py").exists()
        (cwd / "mod.py").write_text("y\n", "utf-8")
        assert "pkg/mod.py" in changes()


def test_plain_folder_is_copied_without_secrets_and_heavy_dirs(tmp_path):
    root = tmp_path / "plain"
    (root / "node_modules" / "lib").mkdir(parents=True)
    (root / "venv").mkdir()
    (root / "build").mkdir()
    (root / "build" / "tool.py").write_text("x\n", "utf-8")  # real source: kept, as in a git repo
    (root / "app.py").write_text("v1\n", "utf-8")
    (root / ".env").write_text("SECRET=1\n", "utf-8")
    with partner_copy(root) as (cwd, changes, to_real):
        assert (cwd / "app.py").exists() and not (cwd / ".env").exists() and not (cwd / "node_modules").exists()
        assert (cwd / "build" / "tool.py").exists() and not (cwd / "venv").exists()
        (cwd / "app.py").write_text("v2\n", "utf-8")
        assert "+v2" in changes()
    assert (root / "app.py").read_text("utf-8") == "v1\n" and not (root / ".git").exists()


def test_dependency_folders_stay_out_of_snapshot_and_patch(tmp_path):
    root = make_repo(tmp_path / "repo")
    (root / ".venv" / "lib").mkdir(parents=True)  # not in .gitignore on purpose
    (root / ".venv" / "lib" / "big.py").write_text("x\n", "utf-8")
    with partner_copy(root) as (cwd, changes, to_real):
        assert not (cwd / ".venv").exists()
        (cwd / "node_modules" / "pkg").mkdir(parents=True)  # partner installs dependencies to run tests
        (cwd / "node_modules" / "pkg" / "index.js").write_text("y\n", "utf-8")
        (cwd / "app.py").write_text("v2\n", "utf-8")
        patch = changes()
    assert "+v2" in patch and "node_modules" not in patch


def test_missing_git_gives_a_clear_error(tmp_path, monkeypatch):
    def no_git(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(sandbox.subprocess, "run", no_git)
    with pytest.raises(RuntimeError, match="git is required"):
        with partner_copy(tmp_path):
            pass


def test_relink_points_copy_paths_at_the_real_project(tmp_path):
    copy, real = tmp_path / "cross-debate-x" / "project", tmp_path / "My Repo"
    text = (f"see [a.py](file:///{copy.as_posix()}/a.py#L2) and {copy / 'b.py'} "
            f"and {copy.as_posix().upper()}/c.py")
    out = relink(text, copy, real)
    assert "cross-debate-x" not in out.lower()
    assert f"file:///{real.as_posix()}/a.py#L2" in out and str(real / "b.py") in out


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX symlinked temp folder, as on macOS")
def test_relink_with_a_symlinked_temp_folder_leaves_no_stray_prefix(monkeypatch):
    """macOS: the copy lives in /var/folders/..., which resolves to /private/var/folders/...; the partner may
    report either form. Several copies, so the order of the paths inside relink cannot hide the bug by luck."""
    real_resolve = type(sandbox.Path("/")).resolve
    monkeypatch.setattr(type(sandbox.Path("/")), "resolve",
                        lambda self, *a, **k: sandbox.Path("/private" + self.as_posix())
                        if self.as_posix().startswith("/var/") else real_resolve(self, *a, **k))
    real = sandbox.Path("/Users/me/My Repo")
    for i in range(20):
        copy = sandbox.Path(f"/var/folders/ab/T/cross-debate-{i}/project")
        text = f"see [a.py](file:///private{copy.as_posix()}/a.py) and {copy}/b.py"
        assert relink(text, copy, real) == f"see [a.py](file://{real}/a.py) and {real}/b.py"


def test_links_from_a_subfolder_project_point_at_the_real_repo(tmp_path):
    root = make_repo(tmp_path / "repo")
    (root / "pkg").mkdir()
    with partner_copy(root / "pkg") as (cwd, changes, to_real):
        text = f"[r](file:///{(cwd.parent / 'app.py').as_posix()}) {cwd / 'mod.py'}"
        out = to_real(text)
    assert f"file:///{(root / 'app.py').as_posix()}" in out and str(root / "pkg" / "mod.py") in out


def test_secret_files_not_ignored_by_git_stay_out_of_the_copy(tmp_path):
    root = make_repo(tmp_path / "repo")
    (root / "config").mkdir()
    (root / "config" / "server.KEY").write_text("k\n", "utf-8")  # not in .gitignore
    (root / ".env.local").write_text("TOKEN=1\n", "utf-8")
    with partner_copy(root) as (cwd, changes, _):
        assert not (cwd / "config" / "server.KEY").exists() and not (cwd / ".env.local").exists()
        assert (cwd / "app.py").exists()


def test_old_abandoned_copies_are_swept_and_ours_is_deleted(tmp_path, monkeypatch):
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(sandbox.tempfile, "tempdir", str(temp))
    old, fresh = temp / "cross-debate-old", temp / "cross-debate-fresh"
    for d in (old, fresh):
        (d / "project").mkdir(parents=True)
        locked = d / "project" / "obj"
        locked.write_text("x", "utf-8")
        os.chmod(locked, stat.S_IREAD)  # like git objects on Windows
    os.utime(old, (time.time() - 2 * sandbox.STALE_SECONDS,) * 2)
    plain = tmp_path / "plain"  # not a git repo: its copy has a read-only .git of its own
    plain.mkdir()
    (plain / "a.py").write_text("x\n", "utf-8")
    with partner_copy(plain):
        pass
    assert sorted(p.name for p in temp.iterdir()) == ["cross-debate-fresh"]


def test_copy_works_while_the_server_is_reading_its_stdin(tmp_path):
    """The MCP server always has a thread blocked reading stdin: git must not inherit it (it hung on Windows)."""
    root = make_repo(tmp_path / "repo")
    code = ("import sys, threading, time; from pathlib import Path; from cross_debate.sandbox import partner_copy\n"
            "threading.Thread(target=sys.stdin.buffer.read, daemon=True).start(); time.sleep(0.5)\n"
            f"with partner_copy(Path({str(root)!r})): pass\n"
            "print('done', flush=True)\nimport os; os._exit(0)")
    proc = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                            env={**os.environ, "PYTHONPATH": "src"})
    watchdog = threading.Timer(60, proc.kill)  # stdin stays open, like the real server's: a hang must not hang pytest
    watchdog.start()
    try:
        assert proc.stdout.readline().strip() == "done"
    finally:
        watchdog.cancel()
        proc.kill()
