"""Runner Registry. To add an agent (e.g. Codex): write a BaseRunner subclass and list it here."""

from .antigravity_runner import AntigravityRunner
from .base import BaseRunner, RunnerError
from .claude_runner import ClaudeRunner

# Antigravity first: its env markers are set only by agy itself, while CLAUDECODE can be inherited from a parent terminal.
RUNNERS: dict[str, BaseRunner] = {r.name: r for r in (AntigravityRunner(), ClaudeRunner())}

__all__ = ["RUNNERS", "BaseRunner", "RunnerError"]
