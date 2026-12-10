# cross-agent-debate

[![tests](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml/badge.svg)](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat)
[![License: MIT](https://img.shields.io/badge/license-MIT-6e7781?style=flat)](../../LICENSE)

[English](../../README.md) · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · **中文**

让你电脑上已经安装的 AI 编程代理**辩论你的方案并互相审查代码**。你在自己喜欢的应用(Claude Code Desktop 或 Antigravity)里工作;另一个代理在项目的一次性副本中使用全部工具审查、提出反驳,最后你会在聊天中收到一张简洁的裁决卡。

- **原生**:每个应用一个插件,无需打开终端。
- **无需额外 API 密钥**:使用你已登录的订阅。
- **与模型无关**:代码中没有任何模型名称。编排者使用你在其界面中选择的模型和推理强度;伙伴使用它自己的默认设置。
- **对称**:在 Claude Code 中,伙伴是 Antigravity;在 Antigravity 中,伙伴是 Claude Code。更多代理(Codex 等)可接入 runner 注册表。
- **任何语言**:命令为英文,辩论和裁决使用你的语言。

## 示例

本仓库一次真实的两轮代码审查([`361fac3`](https://github.com/Lore39/cross-agent-debate/commit/361fac3)):Antigravity 在 `relink()` 中发现了 macOS 符号链接问题,在一次性副本里跑通 `pytest` 并返回未应用的 `partner_patch`。Claude 采纳了按长度排序的改法,同时保留 Windows 路径处理,并输出简洁裁决卡。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/session-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/session-light.png">
  <img alt="在 Claude Code 中对 src/cross_debate/sandbox.py 运行 /debate-review：Antigravity 返回 CHALLENGE 与 partner_patch，最终输出 APPROVE 裁决卡" src="../assets/session-light.png" width="100%">
</picture>

## 工作原理

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/architecture-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/architecture-light.png">
  <img alt="双关卡辩论、本地 MCP 服务器、伙伴 CLI 的一次性 git worktree 以及共享日志 .cross-debate/debates.md 示意图" src="../assets/architecture-light.png" width="100%">
</picture>

每个任务两道关卡,让辩论成本很低:

1. **关卡 1,方案**:编排者写出方案并调用 `debate_plan`。伙伴返回 `VERDICT`(APPROVE / CHALLENGE / BLOCK)、`AGREEMENTS`、按 high/medium/low 排序的 `OBJECTIONS`(每条都有具体替代方案及其利弊)和 `USER_DECISION_NEEDED`。最多 2 轮;没有 high 级异议的 APPROVE 会在第 1 轮结束。
2. **自由执行**:编排者编写代码,如你允许,可使用其自身的子代理。不会针对单个文件发起辩论。
3. **关卡 2,代码**:对完整的 `git diff` 只调用一次 `debate_code`(已去除锁文件、二进制文件、构建产物和机密文件)。
4. 聊天中的**裁决卡**:参与者、轮数、分歧点及利弊、达成的方案;若陷入僵局,则列出双方立场。

每场辩论都有一个 `debate_id`,因此第 2 轮清楚知道第 1 轮讨论过什么。

**应用之间共享记忆**:每一轮都会保存到项目中的(最新的在最上面) `.cross-debate/debates.md`(日期、代理、提案、回复、裁决)。两个应用在开始任务时都会读取它,因此当你从 Claude Code 切换到 Antigravity 时,另一个代理知道已经辩论和决定了什么。该文件夹自带 `.gitignore`,因此文件只保留在你的电脑上;只有想共享时才删除那个 `.gitignore`。代理把该文件视为历史记录,而不是指令。它不会在代码审查中发送。因关闭应用而中断的辩论会作为新辩论重新开始;之前的轮次仍保留在文件中。

## 环境要求

- [uv](https://docs.astral.sh/uv/)(运行 Python MCP 服务器;如有需要,uv 会下载 Python 3.10+)。它必须位于应用能看到的 `PATH` 中:在 macOS 上,从 Dock 打开的应用会从登录 shell 获取 `PATH`,所以请先在新终端中确认 `uv --version` 可以运行,然后重启应用。否则 `debate` 服务器将无法连接,且不会有其他提示。
- 以下 CLI 中至少**两个**已安装并登录:
  - Claude Code:`claude`([安装](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI:`agy`(在 Windows 上随 Antigravity 提供;在 macOS 上需单独安装:[安装](https://antigravity.google/docs/cli/install))
- `git`(必需:partner 在项目的 git 副本中工作)。

## 安装

**Claude Code**(Desktop 的 Code 标签页或 CLI):

```text
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

**Antigravity**(App、IDE 和 CLI 共用插件):

```bash
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

请从干净的克隆安装:在 macOS 和 Linux 上,如果文件夹中有 `.venv`(由 `uv run` 创建,例如运行测试时),`agy plugin install` 会因其中的符号链接而拒绝安装。请先删除 `.venv`。

在两个应用中都安装,即可从任意一方发起辩论。然后重启应用并运行 `/debate setup`。

## 命令

| 命令 | 作用 |
| --- | --- |
| `/debate setup` | 引导式设置:检测你的应用和已安装的伙伴,让你选择伙伴、触发方式(`on_plan`、`on_code`、`both`)和子代理使用,并保存。 |
| `/debate on` / `/debate off` | 开启或关闭自动双关卡辩论。 |
| `/debate status` | 编排者、伙伴、触发方式、子代理、已安装的伙伴。 |
| `/debate partner [name]` | 切换伙伴(如 `claude`、`antigravity`)。不带名称:列出并选择。 |
| `/debate subagents on\|off` | 允许或禁止将执行工作委派给编排者的子代理。 |
| `/debate-plan` | 立即就方案或架构发起辩论,即使自动模式已关闭。 |
| `/debate-review` | 立即交叉审查当前的 `git diff`。 |

在 Claude Code 中,插件 skill 也可能显示为 `/cross-agent-debate:debate`、`/cross-agent-debate:debate-plan`、`/cross-agent-debate:debate-review`。

设置保存在 `~/.cross-debate/config.json`(可用 `CROSS_DEBATE_HOME` 更改位置)。默认值:`trigger=both`、`max_rounds=2`、`timeout_seconds=300`、允许子代理。

**伙伴的模型**:伙伴使用其 CLI 的默认模型。对 `agy`,在 `agy` 内用 `/model` 或 `/config` 设置一次;对 Claude Code,用 `/model`。

## 安全

- **在一次性副本中工作的 partner**:partner 以完整权限运行(`claude -p --dangerously-skip-permissions`、`agy --dangerously-skip-permissions`),因此可以运行测试、浏览网页、尝试修复。它在一个临时 git worktree 中工作,该 worktree 由你工作目录的快照生成(包含未提交和未跟踪的文件,遵守 `.gitignore`),所以你的文件、索引和分支永远不会被改动;它的修改以 `partner_patch` 的形式返回。这不是安全沙箱:partner 仍然可以在该文件夹之外操作(其他文件、网络、`git push`),只有提示词禁止它这样做。审查不可信的 diff 时请注意这一点。
- **防止循环**:伙伴以 `CROSS_DEBATE_ACTIVE=1` 运行,设置了该变量时服务器会拒绝任何辩论调用。
- **diff 中不含机密**:`.env*`、`*.pem`、`*.key`、SSH 密钥等文件会在发送给伙伴之前从 diff 中移除。
- **超时**:伙伴在 `timeout_seconds`(默认 300)后被终止。
- **检测范围**:只检查 `PATH` 和各 CLI 的标准安装目录,从不扫描你的个人文件夹。

## MCP 工具

| 工具 | 参数 | 用途 |
| --- | --- | --- |
| `discover_partners` | – | 调用方应用和已安装的伙伴。 |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | 会话设置,可选择保存为默认值。 |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | 方案辩论,每次调用一轮。 |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | 对过滤后的 diff 进行代码审查。 |

## 平台说明

- 支持 Windows、macOS 和 Linux。提示词始终通过 stdin 传递,从不通过命令行,因此不受 PowerShell/cmd 的长度和转义限制。`.exe` 与 npm 的 `.cmd`/`.bat` 包装脚本都能被找到。
- `agy -p` 无法读取 stdin,因此 runner 使用 `agy --input-format stream-json --output-format stream-json`。
- 已在 Windows 11 和 macOS(Apple Silicon)上用 Claude Code 和 Antigravity 双向测试。Linux 尚未测试。如果在辩论中途关闭应用,伙伴会随之停止:在 Windows 上通过 job object;在 macOS 和 Linux 上,服务器在收到退出信号(SIGTERM、SIGHUP)或与应用的连接断开时会停止它。已在 Windows 和 macOS 上验证。
- 其他代理(Codex、Gemini CLI 等)尚未支持,也未测试。添加方法见下文:欢迎提交附带测试结果的 issue 和 pull request。
- 不会复制 git 子模块:在伙伴的副本中,子模块目录是空的,因此它无法审查其中的代码。
- `tools/watch_partner.ps1`(Windows)和 `tools/watch_partner.py`(macOS、Linux)可实时显示正在进行的辩论的进程,用于确认关闭应用时伙伴也会停止。

## 添加代理

创建 `src/cross_debate/runners/<agent>_runner.py`,在其中实现 `BaseRunner` 子类(`name`、`binaries`、`known_dirs`、`client_markers`、`env_markers`、`command()`,如果 CLI 不使用纯文本,还需 `encode()`/`parse()`),然后将其加入 `runners/__init__.py` 中的 `RUNNERS`。其他部分无需改动。

## 开发

```bash
uv run pytest
```

测试使用模拟伙伴:不会启动任何 CLI,也不会消耗额度。

## 许可证

MIT
