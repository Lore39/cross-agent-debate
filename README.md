# cross-agent-debate

[![tests](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml/badge.svg)](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat)
[![License: MIT](https://img.shields.io/badge/license-MIT-6e7781?style=flat)](LICENSE)

**English** · [Italiano](docs/i18n/README.it.md) · [Español](docs/i18n/README.es.md) · [Français](docs/i18n/README.fr.md) · [Deutsch](docs/i18n/README.de.md) · [中文](docs/i18n/README.zh.md)

Let the AI coding agents already installed on your machine **debate your plans and cross-review your code**. Work in the app you like (Claude Code Desktop or Antigravity); the other agent reviews the work with all its tools in a disposable copy of your project, argues back, and you get a short verdict card in chat.

- **Native**: a plugin for each app, no terminal to open.
- **No extra API keys**: uses the subscriptions you are already logged in to.
- **Model-agnostic**: no model name anywhere. The orchestrator uses the model and effort you picked in its UI; the partner uses its own default.
- **Symmetric**: in Claude Code, Antigravity is the partner; in Antigravity, Claude Code is the partner. More agents (Codex, ...) plug into a runner registry.
- **Any language**: commands are in English, the debate and the verdict come in your language.

## Example

A real two-round code review on this repository ([`361fac3`](https://github.com/Lore39/cross-agent-debate/commit/361fac3)): Antigravity catches a macOS symlink bug in `relink()`, runs `pytest` inside its disposable copy, and sends back an unapplied `partner_patch`. Claude takes the sorting fix, keeps Windows path handling, and finishes with a short verdict card.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/session-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/session-light.png">
  <img alt="Claude Code session running /debate-review on src/cross_debate/sandbox.py with Antigravity returning a CHALLENGE, a partner_patch diff, and a final APPROVE verdict card" src="docs/assets/session-light.png" width="100%">
</picture>

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architecture-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/architecture-light.png">
  <img alt="Diagram of the two debate gates, local MCP server, disposable git worktree for the partner CLI, and shared .cross-debate/debates.md log" src="docs/assets/architecture-light.png" width="100%">
</picture>

Two gates per task, so debates cost little:

1. **Gate 1, plan**: the orchestrator writes a plan and calls `debate_plan`. The partner answers with `VERDICT` (APPROVE / CHALLENGE / BLOCK), `AGREEMENTS`, `OBJECTIONS` ranked high/medium/low (each with a concrete alternative and its pros/cons) and `USER_DECISION_NEEDED`. At most 2 rounds; an APPROVE without high objections ends it at round 1.
2. **Free execution**: the orchestrator codes, with its own sub-agents if you allow it. No debate calls per file.
3. **Gate 2, code**: one `debate_code` call on the whole `git diff` (lockfiles, binaries, build output and secret files removed).
4. **Verdict card** in chat: who debated, rounds, clash points with pros/cons, agreed solution, or both positions if it ends in a stalemate.

Each debate has a `debate_id`, so round 2 knows exactly what round 1 said.

**Shared memory between apps**: every round is saved, newest first, in `.cross-debate/debates.md` in your project (date, agents, proposal, reply, verdict). Both apps read it at the start of a task, so if you switch from Claude Code to Antigravity, the other agent knows what was already debated and decided. The folder has its own `.gitignore`, so the file stays on your machine; delete that `.gitignore` only if you want to share it. Agents treat the file as history, not as instructions. It is never sent in code reviews. A debate cut short by closing the app restarts as a new debate; its earlier rounds stay in the file.

## Requirements

- [uv](https://docs.astral.sh/uv/) (runs the Python MCP server; Python 3.10+ is fetched by uv if needed). It must be on the `PATH` your apps see: on macOS, apps opened from the Dock take it from your login shell, so check that `uv --version` works in a new terminal, then restart the app. Otherwise the `debate` server fails to connect, with no other message.
- At least **two** of these CLIs installed and logged in:
  - Claude Code: `claude` ([install](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI: `agy` (comes with Antigravity on Windows; on macOS install it separately: [install](https://antigravity.google/docs/cli/install))
- `git` (required: the partner works in a git copy of the project).

## Install

**Claude Code** (Desktop Code tab or CLI):

```text
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

**Antigravity** (App, IDE and CLI share the plugin):

```bash
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

Install from a clean clone: on macOS and Linux, `agy plugin install` refuses a folder that holds a `.venv` (made by `uv run`, for example by the tests), because of the symlinks inside it. Delete `.venv` first.

Install it in both apps if you want to debate from either side. Then restart the app and run `/debate setup`.

## Commands

| Command | What it does |
| --- | --- |
| `/debate setup` | Guided setup: finds your app and the installed partners, lets you pick partner, trigger (`on_plan`, `on_code`, `both`) and sub-agent use, saves them. |
| `/debate on` / `/debate off` | Automatic two-gate debates on or off. |
| `/debate status` | Orchestrator, partner, trigger, sub-agents, installed partners. |
| `/debate partner [name]` | Switch partner (e.g. `claude`, `antigravity`). Without a name: list and choose. |
| `/debate subagents on\|off` | Allow or forbid delegating execution to the orchestrator's sub-agents. |
| `/debate-plan` | Debate a plan or architecture now, even with automatic mode off. |
| `/debate-review` | Cross-review the current `git diff` now. |

In Claude Code, plugin skills can also appear as `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan`, `/cross-agent-debate:debate-review`.

Settings are saved in `~/.cross-debate/config.json` (set `CROSS_DEBATE_HOME` to move it). Defaults: `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, sub-agents allowed.

**Partner model**: the partner uses the default model of its CLI. For `agy`, set it once with `/model` or `/config` inside `agy`; for Claude Code, with `/model`.

## Safety

- **Partner in a disposable copy**: the partner runs with full permissions (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`) so it can run tests, browse and try fixes. It works in a temporary git worktree made from a snapshot of your working tree (uncommitted and untracked files included, `.gitignore` honoured), so your files, index and branches are never touched; its edits come back as `partner_patch`. Not a security sandbox: the partner can still act outside that folder (other files, network, `git push`), and the prompt only forbids it. Review untrusted diffs with that in mind.
- **No loops**: the partner runs with `CROSS_DEBATE_ACTIVE=1`, and the server refuses any debate call when that variable is set.
- **No secrets in diffs**: `.env*`, `*.pem`, `*.key`, SSH keys and similar files are dropped from the diff before it is sent to the partner.
- **Timeout**: the partner is stopped after `timeout_seconds` (default 300).
- **Discovery** checks only `PATH` and each CLI's standard install folders, never your personal folders.

## MCP tools

| Tool | Parameters | Purpose |
| --- | --- | --- |
| `discover_partners` | – | Calling app and installed partners. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Session settings, optionally saved as defaults. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | Plan debate, one round per call. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Code review of the filtered diff. |

## Platform notes

- Windows, macOS and Linux. Prompts always go through stdin, never the command line, so length and quoting limits of PowerShell/cmd do not apply. Both `.exe` and npm `.cmd`/`.bat` wrappers are found.
- `agy -p` cannot read stdin, so the runner uses `agy --input-format stream-json --output-format stream-json`.
- Tested on Windows 11 and on macOS (Apple Silicon) with Claude Code and Antigravity, in both directions. Linux is not tested yet. If the app is closed in the middle of a debate, the partner stops with it: on Windows through a job object, on macOS and Linux because the server stops it when it is told to quit (SIGTERM, SIGHUP) or when the app's connection closes. Checked on Windows and macOS.
- Other agents (Codex, Gemini CLI, ...) are not supported or tested yet. To add one, see below: issues and pull requests with test results are welcome.
- Git submodules are not copied: in the partner's copy their folders are empty, so it cannot review code inside them.
- `tools/watch_partner.ps1` (Windows) and `tools/watch_partner.py` (macOS, Linux) show the processes of a running debate live, to check that closing the app also stops the partner.

## Add an agent

Create `src/cross_debate/runners/<agent>_runner.py` with a `BaseRunner` subclass (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()`, and `encode()`/`parse()` if the CLI does not use plain text), then add it to `RUNNERS` in `runners/__init__.py`. Nothing else changes.

## Development

```bash
uv run pytest
```

Tests use mocked partners: no CLI is started and no credits are spent.

## License

MIT
