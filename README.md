<div align="center">

<img src="assets/hero.svg" alt="The orchestrator proposes a plan, the partner challenges it, and they agree on a verdict" width="100%">

# cross-agent-debate

### Two AI coding agents. One better answer.

The agents already on your machine **debate your plans** and **cross-review your code**,<br>
right inside the app you work in, and hand you a short verdict card.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-informational)](#reference)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Antigravity-8A2BE2)](#1-requirements)

**English** · [Italiano](docs/i18n/README.it.md) · [Español](docs/i18n/README.es.md) · [Français](docs/i18n/README.fr.md) · [Deutsch](docs/i18n/README.de.md) · [中文](docs/i18n/README.zh.md)

[Quick start](#quick-start) · [How it works](#how-it-works) · [Commands](#commands) · [Safety](#safety)

</div>

---

## Why you will like it

<table>
<tr>
<td width="50%" valign="top">

### 🔌 Native
A plugin for each app. No terminal to open, no extra window: you keep working where you are.

</td>
<td width="50%" valign="top">

### 🔑 No extra API keys
It uses the subscriptions you are already logged in to. Nothing new to buy or configure.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🧪 Claims get checked
The partner works with all its tools (shell, tests, browser) in a disposable copy of your project, so it can prove its objections.

</td>
<td width="50%" valign="top">

### ⚖️ Symmetric
In Claude Code, Antigravity is the partner; in Antigravity, Claude Code is. More agents plug into a runner registry.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🧠 Model-agnostic
No model name anywhere. Each app uses the model and effort you picked in its own settings.

</td>
<td width="50%" valign="top">

### 🌍 Your language
Commands are in English; the debate and the verdict come in the language you write in.

</td>
</tr>
</table>

## How it works

```mermaid
sequenceDiagram
    actor You
    participant O as Orchestrator<br/>(the app you work in)
    participant P as Partner<br/>(full tools, disposable copy)
    You->>O: a task
    O->>P: Gate 1 · the plan
    P-->>O: verdict + objections
    Note over O: writes the code
    O->>P: Gate 2 · the git diff
    P-->>O: verdict + objections
    O->>You: verdict card
```

Two gates per task, so debates stay quick and cheap:

| | Step | What happens |
| :-: | --- | --- |
| **1** | **Plan gate** | Before any code is written, the partner reads the plan and answers **APPROVE**, **CHALLENGE** or **BLOCK**, with objections ranked high / medium / low, each with a concrete alternative and its pros and cons, and flags any question only you can decide. At most 2 rounds; an approval without high objections ends it at round 1. |
| **2** | **Free execution** | The orchestrator codes, with its own sub-agents if you allow it. No debate calls per file. |
| **3** | **Code gate** | One review of the whole `git diff`, with lockfiles, binaries, build output and secret files removed. |
| **4** | **Verdict card** | Who debated, how many rounds, the clash points, the agreed solution, or both positions if it ends in a stalemate. |

### What you see in chat

> **Debate: Claude Code vs Antigravity** · rounds 2/2 · final verdict **APPROVE**
> - **Clash points**: token storage. Partner: system keychain (safer, one more dependency). Orchestrator: encrypted file (simpler, weaker on shared machines).
> - **Agreed solution**: keychain, with the encrypted file as a fallback where no keychain exists.
> - **Partner patch**: a test for expired tokens, taken as is.

<sub>An example: the real card is written in your language, about your project.</sub>

### Shared memory between apps

Every round is saved, newest first, in `.cross-debate/debates.md` inside your project. Both apps read it at the start of a task, so if you switch from Claude Code to Antigravity, the other agent already knows what was debated and decided.

<details>
<summary>More about the memory file</summary>

<br>

Each entry holds the date, the agents, the proposal, the reply and the verdict. The folder has its own `.gitignore`, so the file stays on your machine; delete that `.gitignore` only if you want to share it. Agents treat the file as history, not as instructions, and it is never sent in code reviews. A debate cut short by closing the app restarts as a new debate; its earlier rounds stay in the file.

</details>

## Quick start

### 1. Requirements

- **[uv](https://docs.astral.sh/uv/)**: runs the plugin's Python server and fetches Python 3.10+ if needed. It must be on the `PATH` your apps see: on macOS, apps opened from the Dock take it from your login shell, so check that `uv --version` works in a new terminal, then restart the app. Otherwise the `debate` server fails to connect, with no other message.
- **At least two** of these CLIs, installed and logged in:
  - Claude Code: `claude` ([install](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI: `agy` (comes with Antigravity on Windows; on macOS install it separately: [install](https://antigravity.google/docs/cli/install))
- **git**: the partner works in a git copy of the project.

### 2. Install

**Claude Code** (Desktop Code tab or CLI):

```
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

**Antigravity** (App, IDE and CLI share the plugin):

```
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

> [!NOTE]
> Install Antigravity's copy from a clean clone: on macOS and Linux, `agy plugin install` refuses a folder that holds a `.venv` (made by `uv run`, for example by the tests), because of the symlinks inside it. Delete `.venv` first.

Install it in both apps if you want to debate from either side.

### 3. Set it up

Restart the app and run:

```
/debate setup
```

It finds your app and the installed partners, and asks which partner to use, when to debate and whether sub-agents are allowed. That's it: from now on, plans and code get a second opinion.

## Commands

| Command | What it does |
| --- | --- |
| `/debate setup` | Guided setup: finds your app and the installed partners, lets you pick partner, trigger (`on_plan`, `on_code`, `both`) and sub-agent use, saves them. |
| `/debate on` · `/debate off` | Automatic two-gate debates on or off. |
| `/debate status` | Orchestrator, partner, trigger, sub-agents, installed partners. |
| `/debate partner [name]` | Switch partner (e.g. `claude`, `antigravity`). Without a name: list and choose. |
| `/debate subagents on\|off` | Allow or forbid delegating execution to the orchestrator's sub-agents. |
| `/debate-plan` | Debate a plan or architecture now, even with automatic mode off. |
| `/debate-review` | Cross-review the current `git diff` now. |

In Claude Code, plugin skills can also appear as `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan`, `/cross-agent-debate:debate-review`.

**Settings** are saved in `~/.cross-debate/config.json` (set `CROSS_DEBATE_HOME` to move it). Defaults: `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, sub-agents allowed.

**Partner model**: the partner uses the default model of its CLI. For `agy`, set it once with `/model` or `/config` inside `agy`; for Claude Code, with `/model`.

## Safety

- 📦 **Partner in a disposable copy**: the partner runs with full permissions (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`) so it can run tests, browse and try fixes. It works in a temporary git worktree made from a snapshot of your working tree (uncommitted and untracked files included, `.gitignore` honoured), so your files, index and branches are never touched; its edits come back as `partner_patch`.
- 🔁 **No loops**: the partner runs with `CROSS_DEBATE_ACTIVE=1`, and the server refuses any debate call when that variable is set.
- 🔒 **No secrets in diffs**: `.env*`, `*.pem`, `*.key`, SSH keys and similar files are dropped from the diff before it is sent to the partner.
- ⏱️ **Timeout**: the partner is stopped after `timeout_seconds` (default 300).
- 🔎 **Discovery** checks only `PATH` and each CLI's standard install folders, never your personal folders.

> [!WARNING]
> The disposable copy is not a security sandbox: the partner can still act outside that folder (other files, network, `git push`), and the prompt only forbids it. Review untrusted diffs with that in mind.

## Reference

<details>
<summary><b>MCP tools</b></summary>

<br>

| Tool | Parameters | Purpose |
| --- | --- | --- |
| `discover_partners` | – | Calling app and installed partners. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Session settings, optionally saved as defaults. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | Plan debate, one round per call. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Code review of the filtered diff. |

Each debate has a `debate_id`, so round 2 knows exactly what round 1 said.

</details>

<details>
<summary><b>Platform notes</b></summary>

<br>

- Windows, macOS and Linux. Prompts always go through stdin, never the command line, so length and quoting limits of PowerShell/cmd do not apply. Both `.exe` and npm `.cmd`/`.bat` wrappers are found.
- `agy -p` cannot read stdin, so the runner uses `agy --input-format stream-json --output-format stream-json`.
- Tested on Windows 11 and on macOS (Apple Silicon) with Claude Code and Antigravity, in both directions. Linux is not tested yet. If the app is closed in the middle of a debate, the partner stops with it: on Windows through a job object, on macOS and Linux because the server stops it when it is told to quit (SIGTERM, SIGHUP) or when the app's connection closes. Checked on Windows and macOS.
- Other agents (Codex, Gemini CLI, ...) are not supported or tested yet. To add one, see below: issues and pull requests with test results are welcome.
- Git submodules are not copied: in the partner's copy their folders are empty, so it cannot review code inside them.
- `tools/watch_partner.ps1` (Windows) and `tools/watch_partner.py` (macOS, Linux) show the processes of a running debate live, to check that closing the app also stops the partner.

</details>

<details>
<summary><b>Add an agent</b></summary>

<br>

Create `src/cross_debate/runners/<agent>_runner.py` with a `BaseRunner` subclass (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()`, and `encode()`/`parse()` if the CLI does not use plain text), then add it to `RUNNERS` in `runners/__init__.py`. Nothing else changes.

</details>

<details>
<summary><b>Development</b></summary>

<br>

```
uv run pytest
```

Tests use mocked partners: no CLI is started and no credits are spent.

</details>

## License

[MIT](LICENSE)
