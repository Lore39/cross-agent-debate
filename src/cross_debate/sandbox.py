"""Disposable copy of the project for the partner.

The partner runs with full permissions so it can run tests, browse and try fixes. It does that in a copy:
the user's files, index and branches are never touched, and its edits come back as a patch to review.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from .diff_filter import NOISY, SECRET
from .state import LOG_FILE

# commit-tree / commit need an identity even when the user never configured one
IDENTITY = {"GIT_AUTHOR_NAME": "cross-debate", "GIT_AUTHOR_EMAIL": "cross-debate@localhost",
            "GIT_COMMITTER_NAME": "cross-debate", "GIT_COMMITTER_EMAIL": "cross-debate@localhost"}
# Dependency folders: thousands of files git would hash on every round, and never part of a review.
# Only these, not dist/build: those names can hold real source.
DEPS = [f":(exclude,glob)**/{d}/**" for d in ("node_modules", ".venv", "venv", "__pycache__")]
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def git(cwd: Path, *args: str, env: dict | None = None) -> str:
    try:
        done = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, *args], cwd=cwd, capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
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
    git(top, "add", "-A", "--", ".", *DEPS, env=env)
    return git(top, "commit-tree", git(top, "write-tree", env=env), "-m", "cross-debate snapshot")


def _skip(_folder: str, names: list[str]) -> list[str]:
    return [n for n in names if n == ".git" or SECRET.search(n) or NOISY.search(n + "/")]


def relink(text: str, copy: Path, real: Path) -> str:
    """Point paths and file:// links into the partner's copy (deleted after the round) at the real project."""
    for c in {copy, copy.resolve()}:
        for old, new in ((c.as_posix(), real.as_posix()), (str(c), str(real))):
            text = re.sub(re.escape(old), lambda _: new, text, flags=re.IGNORECASE)  # lambda: no escapes in Windows paths
    return text


@contextmanager
def partner_copy(root: Path):
    """Yield (folder the partner works in, function returning its edits as a git patch,
    function pointing paths in its text at the real project)."""
    scratch = Path(tempfile.mkdtemp(prefix="cross-debate-"))
    work = scratch / "project"
    top = _toplevel(root)
    try:
        if top:
            git(top, "worktree", "add", "--detach", "--quiet", str(work), _snapshot(top, scratch))
            cwd = work / root.relative_to(top)
        else:  # not a git repo: plain copy without heavy folders and secrets, then a local repo to diff against
            shutil.copytree(root, work, ignore=_skip)
            git(work, "init", "--quiet")
            git(work, "add", "-A", "--", ".", *DEPS)
            git(work, "commit", "--quiet", "--allow-empty", "-m", "cross-debate snapshot")
            cwd = work
        base = git(work, "rev-parse", "HEAD")
        log = root / LOG_FILE
        if log.is_file():  # shared memory is git-ignored, so the copy would not have it
            (cwd / LOG_FILE).parent.mkdir(exist_ok=True)
            shutil.copyfile(log, cwd / LOG_FILE)

        def changes() -> str:
            git(work, "add", "-A", "--", ".", *DEPS)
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
        shutil.rmtree(scratch, ignore_errors=True)
        if top:
            try:
                git(top, "worktree", "prune")
            except (RuntimeError, OSError):
                pass
