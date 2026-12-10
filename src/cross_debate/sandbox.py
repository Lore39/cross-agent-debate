"""Disposable copy of the project for the partner.

The partner runs with full permissions so it can run tests, browse and try fixes. It does that in a copy:
the user's files, index and branches are never touched, and its edits come back as a patch to review.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from .diff_filter import SECRET
from .state import LOG_FILE

# commit-tree / commit need an identity even when the user never configured one
IDENTITY = {"GIT_AUTHOR_NAME": "cross-debate", "GIT_AUTHOR_EMAIL": "cross-debate@localhost",
            "GIT_COMMITTER_NAME": "cross-debate", "GIT_COMMITTER_EMAIL": "cross-debate@localhost"}
# Kept out of the copy and the patch. Dependency folders: thousands of files git would hash every round, never
# part of a review (not dist/build: those names can hold real source). Secrets: same list as diff_filter.SECRET,
# for files that exist but are not git-ignored.
DEPS = ("node_modules", ".venv", "venv", "__pycache__")
EXCLUDE = [f":(exclude,glob,icase){p}" for p in (
    *(f"**/{d}/**" for d in DEPS),
    "**/.env", "**/.env.*", "**/id_rsa*", "**/id_ed25519*", "**/*.pem", "**/*.key", "**/*.p12", "**/*.pfx",
    "**/.aws/credentials")]
STALE_SECONDS = 86_400  # a copy older than this belongs to a server that was killed mid-debate
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def git(cwd: Path, *args: str, env: dict | None = None) -> str:
    try:
        # stdin=DEVNULL: on Windows git blocks on the MCP server's stdin while the server is reading it
        done = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, *args], cwd=cwd, capture_output=True,
                              stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                              env={**os.environ, **IDENTITY, **(env or {})}, **NO_WINDOW)
    except FileNotFoundError as exc:
        raise RuntimeError("git is required for debates: the partner works in a git copy of the project") from exc
    if done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.strip()[-500:]}")
    return done.stdout.strip()


def _toplevel(root: Path) -> Path | None:
    try:
        return Path(git(root, "rev-parse", "--show-toplevel")).resolve()
    except (RuntimeError, OSError):
        return None


def _snapshot(top: Path, scratch: Path) -> str:
    """Commit of the working tree as it is now (tracked and untracked files, .gitignore honoured).

    It goes through a throwaway index, so the user's index, branches and stash are left alone."""
    index = scratch / "index"
    real = Path(git(top, "rev-parse", "--absolute-git-dir")) / "index"
    if real.exists():
        shutil.copyfile(real, index)  # reuse git's stat cache: no rehash of every file
    env = {"GIT_INDEX_FILE": str(index)}
    git(top, "add", "-A", "--", ".", *EXCLUDE, env=env)
    return git(top, "commit-tree", git(top, "write-tree", env=env), "-m", "cross-debate snapshot")


def _rmtree(path: Path) -> None:
    """Delete a folder, read-only files included (git marks its objects read-only on Windows)."""
    def force(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            pass
    shutil.rmtree(path, **({"onexc": force} if sys.version_info >= (3, 12) else {"onerror": force}))


def _sweep_stale(tmp_root: Path) -> None:
    """Copies left when the app was closed mid-debate: the server was killed, so its cleanup never ran."""
    cutoff = time.time() - STALE_SECONDS
    for old in tmp_root.glob("cross-debate-*"):
        try:
            if old.is_dir() and old.stat().st_mtime < cutoff:
                _rmtree(old)
        except OSError:
            pass


def _skip(_folder: str, names: list[str]) -> list[str]:
    return [n for n in names if n == ".git" or n.lower() in DEPS or SECRET.search(n)]  # same as EXCLUDE


def relink(text: str, copy: Path, real: Path) -> str:
    """Point paths and file:// links into the partner's copy (deleted after the round) at the real project."""
    pairs = {(c.as_posix(), real.as_posix()) for c in (copy, copy.resolve())}
    pairs |= {(str(c), str(real)) for c in (copy, copy.resolve())}
    # Longest first: on macOS /var/folders/... is a symlink to /private/var/folders/..., so the short path
    # is part of the long one, and replacing it first would leave a stray "/private" before the real path.
    for old, new in sorted(pairs, key=lambda p: len(p[0]), reverse=True):
        text = re.sub(re.escape(old), lambda _: new, text, flags=re.IGNORECASE)  # lambda: no escapes in Windows paths
    return text


@contextmanager
def partner_copy(root: Path):
    """Yield (folder the partner works in, function returning its edits as a git patch,
    function pointing paths in its text at the real project)."""
    _sweep_stale(Path(tempfile.gettempdir()))
    scratch = Path(tempfile.mkdtemp(prefix="cross-debate-"))
    work = scratch / "project"
    top = _toplevel(root)
    try:
        if top:
            git(top, "worktree", "prune")  # forget copies swept above
            git(top, "worktree", "add", "--detach", "--quiet", str(work), _snapshot(top, scratch))
            cwd = work / root.relative_to(top)
        else:  # not a git repo: plain copy without heavy folders and secrets, then a local repo to diff against
            shutil.copytree(root, work, ignore=_skip)
            git(work, "init", "--quiet")
            git(work, "add", "-A", "--", ".", *EXCLUDE)
            git(work, "commit", "--quiet", "--allow-empty", "-m", "cross-debate snapshot")
            cwd = work
        base = git(work, "rev-parse", "HEAD")
        log = root / LOG_FILE
        if log.is_file():  # shared memory is git-ignored, so the copy would not have it
            (cwd / LOG_FILE).parent.mkdir(exist_ok=True)
            shutil.copyfile(log, cwd / LOG_FILE)

        def changes() -> str:
            git(work, "add", "-A", "--", ".", *EXCLUDE)
            return git(work, "diff", "--cached", base, "--", ".", ":(exclude).cross-debate")

        yield cwd, changes, lambda text: relink(text, work, top or root)  # from the copy's root: links outside cwd too
    finally:
        if top:
            for _ in range(2):
                try:
                    git(top, "worktree", "remove", "--force", str(work))
                    break
                except (RuntimeError, OSError):
                    time.sleep(1)  # Windows: the killed partner may hold a file for a moment
        _rmtree(scratch)
        if top:
            try:
                git(top, "worktree", "prune")
            except (RuntimeError, OSError):
                pass
