# cross-agent-debate

**English** · [Italiano](docs/i18n/README.it.md) · [Español](docs/i18n/README.es.md) · [Français](docs/i18n/README.fr.md) · [Deutsch](docs/i18n/README.de.md) · [中文](docs/i18n/README.zh.md)

A plugin for Claude Code and Antigravity that has one agent check the other's work.

You keep working in the app you use. Before it writes any code, the other agent reviews its plan; when it is done, the other agent reviews the diff. The reviewer works in a throwaway copy of your project, where it can read the code, run the tests and try a fix, so its objections come with evidence. You get a short verdict in chat.

It runs the CLIs you are already logged in to, so there are no API keys to set up.

## What you see

After a debate, the app shows a card like this one, in the language you write in:

> **Debate: Claude Code vs Antigravity** · rounds 2/2 · final verdict **APPROVE**
> - **Clash points**: retrying failed uploads. Antigravity: retry from the background queue; it tried an inline retry in its copy and `test_upload_timeout` failed. Claude Code: retry inline, which is simpler.
> - **Agreed solution**: retry from the queue, at most 3 attempts.
> - **Partner patch**: a test for the third failed attempt, taken as is.

## Install

You need:

- [uv](https://docs.astral.sh/uv/), which runs the plugin's Python server and fetches Python 3.10+ if needed. It must be on the `PATH` your apps see. On macOS, apps opened from the Dock take it from your login shell: check that `uv --version` works in a new terminal, then restart the app. If it doesn't, the `debate` server fails to connect without any other message.
- At least two of these CLIs, installed and logged in:
  - Claude Code: `claude` ([install](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI: `agy`. It comes with Antigravity on Windows; on macOS it is a separate [install](https://antigravity.google/docs/cli/install).
- `git`. The reviewer's copy of your project is a git worktree.

In **Claude Code** (the Desktop Code tab or the CLI):

```
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

In **Antigravity** (the app, the IDE and the CLI share plugins):

```
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

Use a clean clone. On macOS and Linux, `agy plugin install` refuses a folder that holds a `.venv` (which `uv run` creates, for example when you run the tests) because of the symlinks inside it, so delete `.venv` first.

Install it in both apps if you want to start debates from either one. Then restart the app and run `/debate setup`.

## Use

`/debate setup` finds your app and the installed partners, then asks which partner to use, when to debate (`on_plan`, `on_code` or `both`) and whether the app may hand work to its own sub-agents. After that, debates happen on their own; the other commands change the settings or start a debate by hand.

| Command | What it does |
| --- | --- |
| `/debate setup` | Guided setup, saved as your defaults. |
| `/debate on` / `/debate off` | Turn automatic debates on or off. |
| `/debate status` | Show the orchestrator, partner, trigger, sub-agent setting and installed partners. |
| `/debate partner [name]` | Switch partner (`claude`, `antigravity`). Without a name, list them and choose. |
| `/debate subagents on\|off` | Allow or forbid handing execution to the orchestrator's sub-agents. |
| `/debate-plan` | Debate a plan or an architecture now, even with automatic debates off. |
| `/debate-review` | Review the current `git diff` now. |

In Claude Code the commands may also appear as `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan` and `/cross-agent-debate:debate-review`.

Settings live in `~/.cross-debate/config.json` (set `CROSS_DEBATE_HOME` to move it). Defaults: `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, sub-agents allowed.

The partner uses its CLI's default model. For `agy`, set it once with `/model` or `/config` inside `agy`; for Claude Code, with `/model`. The app you work in keeps the model and effort you chose in it.

## How it works

The app you work in is the **orchestrator**; the other agent is the **partner**. A task goes through two checkpoints:

1. **The plan.** Once the orchestrator has a plan, it sends it to the partner, who answers APPROVE, CHALLENGE or BLOCK. Each objection is ranked high, medium or low and comes with a concrete alternative and its pros and cons; questions only you can settle are listed apart. The orchestrator answers each objection and sends a revised plan. There are at most 2 rounds, and an approval with no high objections ends the debate after the first.
2. **The code.** The orchestrator writes the code, with its sub-agents if you allow them, without stopping for each file. When it is done, the partner reviews the whole `git diff` once. Lockfiles, binaries, build output and secret files are left out.

The partner's own edits come back as a patch. The orchestrator reads it and takes what is right; nothing is applied on its own.

Every round is also written, newest first, to `.cross-debate/debates.md` in your project: date, agents, proposal, reply and verdict. Both apps read it when a task starts, so if you move from Claude Code to Antigravity, the other agent knows what was already discussed and decided. The folder has its own `.gitignore`, so the file stays on your machine unless you delete that `.gitignore`. Agents read the file as history, not as instructions, and it is never sent in code reviews. A debate cut short by closing the app starts again as a new debate; its earlier rounds stay in the file.

## Safety

- The partner runs with full permissions (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`) so that it can run tests, browse and try fixes. It works in a temporary git worktree made from a snapshot of your working tree, uncommitted and untracked files included and `.gitignore` honoured. Your files, index and branches are never touched.
- **That copy is not a sandbox.** The partner can still act outside it (other files, the network, `git push`); only its prompt forbids that. Keep this in mind before reviewing code you don't trust.
- The partner runs with `CROSS_DEBATE_ACTIVE=1`, and the server refuses to start a debate while that variable is set, so two agents cannot call each other in a loop.
- `.env*`, `*.pem`, `*.key`, SSH keys and similar files are removed from the diff before it is sent.
- The partner is stopped after `timeout_seconds` (300 by default).
- To find the CLIs, the plugin looks only in `PATH` and in each CLI's standard install folders, never in your personal folders.

## Platforms

- Tested on Windows 11 and on macOS (Apple Silicon) with Claude Code and Antigravity, in both directions. Linux is not tested yet.
- If you close the app in the middle of a debate, the partner stops too: on Windows through a job object, on macOS and Linux because the server stops it when it is told to quit (SIGTERM, SIGHUP) or when its connection to the app closes. Checked on Windows and macOS.
- Prompts always go through stdin, never the command line, so the length and quoting limits of PowerShell and cmd do not apply. Both `.exe` files and npm `.cmd`/`.bat` wrappers are found.
- `agy -p` cannot read stdin, so the plugin runs `agy --input-format stream-json --output-format stream-json`.
- Git submodules are not copied: their folders are empty in the partner's copy, so it cannot review code inside them.
- Other agents (Codex, Gemini CLI, ...) are not supported yet.
- `tools/watch_partner.ps1` (Windows) and `tools/watch_partner.py` (macOS, Linux) show a running debate's processes live, to check that closing the app also stops the partner.

## MCP tools

The commands above call these tools on the plugin's local MCP server, `debate`:

| Tool | Parameters | Purpose |
| --- | --- | --- |
| `discover_partners` | – | The calling app and the installed partners. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Session settings, optionally saved as defaults. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | One round of a plan debate. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Review of the filtered diff. |

Each debate has a `debate_id`, so the second round knows what the first one said.

## Adding an agent

Create `src/cross_debate/runners/<agent>_runner.py` with a `BaseRunner` subclass (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()`, plus `encode()` and `parse()` if the CLI does not use plain text), then add it to `RUNNERS` in `runners/__init__.py`. Nothing else needs to change. Issues and pull requests with test results are welcome.

## Development

```
uv run pytest
```

The tests use fake partners: no CLI is started and no credits are spent.

## License

[MIT](LICENSE)
