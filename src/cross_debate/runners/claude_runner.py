from __future__ import annotations

from .base import BaseRunner


class ClaudeRunner(BaseRunner):
    name = "claude"
    binaries = ("claude",)
    known_dirs = ("~/.local/bin", "~/.claude/local", "%APPDATA%/npm", "~/.npm-global/bin", "/usr/local/bin", "/opt/homebrew/bin")
    client_markers = ("claude",)
    env_markers = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")

    def command(self, exe: str) -> list[str]:
        # No --model / --effort: the partner keeps the default the user configured.
        # Full permissions: it runs in a disposable copy of the project (sandbox.partner_copy).
        return [exe, "-p", "--dangerously-skip-permissions"]
