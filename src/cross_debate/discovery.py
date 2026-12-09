"""Find the calling app and the partner agents installed on this machine.

Only PATH and each agent's standard install folders are checked: no scan of the user's personal folders.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def find_binary(names, known_dirs=()) -> str | None:
    """PATH first, then known install dirs. shutil.which honours PATHEXT, so .exe and npm .cmd/.bat wrappers both resolve."""
    for name in names:
        if hit := shutil.which(name):
            return hit
    for raw in known_dirs:
        folder = os.path.expandvars(os.path.expanduser(raw))
        if "%" in folder or "$" in folder or not Path(folder).is_dir():
            continue  # unset env var or missing folder
        for name in names:
            if hit := shutil.which(name, path=folder):
                return hit
    return None


def detect_caller(client_name: str | None, runners: dict, env=None) -> str | None:
    """Name of the runner the calling app belongs to, from the MCP handshake, else from env markers."""
    env = os.environ if env is None else env
    forced = env.get("CROSS_DEBATE_CALLER")
    if forced:
        return forced if forced in runners else None
    name = (client_name or "").lower()
    for runner in runners.values():
        if any(marker in name for marker in runner.client_markers):
            return runner.name
    for runner in runners.values():
        if any(env.get(var) for var in runner.env_markers):
            return runner.name
    return None


def find_partners(caller: str | None, runners: dict) -> dict[str, str]:
    """{runner name: executable path} for every installed agent except the caller."""
    found = {}
    for name, runner in runners.items():
        if name == caller:
            continue
        if path := find_binary(runner.binaries, runner.known_dirs):
            found[name] = path
    return found
