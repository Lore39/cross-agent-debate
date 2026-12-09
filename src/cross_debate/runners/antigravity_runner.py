from __future__ import annotations

import json

from .base import BaseRunner, RunnerError


class AntigravityRunner(BaseRunner):
    name = "antigravity"
    binaries = ("agy",)
    known_dirs = ("%LOCALAPPDATA%/agy/bin", "~/.local/bin", "/usr/local/bin", "/opt/homebrew/bin")
    client_markers = ("antigravity", "agy", "jetski")
    env_markers = ("ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID")

    def command(self, exe: str) -> list[str]:
        # `agy -p` takes the prompt only as an argument; stream-json is its only stdin input.
        # Full permissions: it runs in a disposable copy of the project (sandbox.partner_copy).
        return [exe, "--dangerously-skip-permissions", "--input-format", "stream-json", "--output-format", "stream-json"]

    def encode(self, prompt: str) -> str:
        return json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"

    def parse(self, stdout: str) -> str:
        result = None
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict) and event.get("event") == "result":
                result = event.get("result") or {}
        if result is None:
            raise RunnerError("antigravity sent no result event")
        if result.get("status") != "SUCCESS":
            raise RunnerError(f"antigravity failed: {result.get('error') or result.get('status')}")
        return (result.get("response") or "").strip()
