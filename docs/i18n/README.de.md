# cross-agent-debate

[![tests](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml/badge.svg)](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat)
[![License: MIT](https://img.shields.io/badge/license-MIT-6e7781?style=flat)](../../LICENSE)

[English](../../README.md) · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · **Deutsch** · [中文](README.zh.md)

Lass die KI-Coding-Agenten, die schon auf deinem Rechner installiert sind, **über deine Pläne debattieren und deinen Code gegenseitig prüfen**. Du arbeitest in der App deiner Wahl (Claude Code Desktop oder Antigravity); der andere Agent prüft die Arbeit mit all seinen Werkzeugen in einer Wegwerfkopie des Projekts, widerspricht, und du bekommst im Chat eine kompakte Urteilskarte.

- **Nativ**: ein Plugin pro App, kein Terminal nötig.
- **Keine zusätzlichen API-Schlüssel**: nutzt die Abos, bei denen du schon angemeldet bist.
- **Modellunabhängig**: kein Modellname im Code. Der Orchestrator nutzt Modell und Effort aus seiner Oberfläche; der Partner nutzt seine eigene Voreinstellung.
- **Symmetrisch**: in Claude Code ist Antigravity der Partner; in Antigravity ist es Claude Code. Weitere Agenten (Codex, ...) kommen in die Runner-Registry.
- **Jede Sprache**: Befehle sind englisch, Debatte und Urteil kommen in deiner Sprache.

## Beispiel

Ein echtes Zwei-Runden-Code-Review auf diesem Repository ([`361fac3`](https://github.com/Lore39/cross-agent-debate/commit/361fac3)): Antigravity findet einen macOS-Symlink-Bug in `relink()`, führt `pytest` in seiner Wegwerfkopie aus und schickt ein nicht angewendetes `partner_patch` zurück. Claude übernimmt die Sortierung, behält die Windows-Pfadbehandlung bei und schließt mit der Urteilskarte.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/session-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/session-light.png">
  <img alt="Claude-Code-Sitzung mit /debate-review auf src/cross_debate/sandbox.py, CHALLENGE und partner_patch von Antigravity sowie abschließender APPROVE-Urteilskarte" src="../assets/session-light.png" width="100%">
</picture>

## So funktioniert es

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/architecture-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/architecture-light.png">
  <img alt="Schema der beiden Debatten-Tore, des lokalen MCP-Servers, des Wegwerf-git-worktrees für die Partner-CLI und des gemeinsamen Verlaufs .cross-debate/debates.md" src="../assets/architecture-light.png" width="100%">
</picture>

Zwei Tore pro Aufgabe, damit Debatten wenig kosten:

1. **Tor 1, Plan**: Der Orchestrator schreibt einen Plan und ruft `debate_plan` auf. Der Partner antwortet mit `VERDICT` (APPROVE / CHALLENGE / BLOCK), `AGREEMENTS`, `OBJECTIONS` nach high/medium/low geordnet (jeweils mit konkreter Alternative und Vor-/Nachteilen) und `USER_DECISION_NEEDED`. Höchstens 2 Runden; ein APPROVE ohne high-Einwand endet in Runde 1.
2. **Freie Umsetzung**: Der Orchestrator programmiert, mit eigenen Sub-Agenten, wenn du es erlaubst. Keine Debatte pro Datei.
3. **Tor 2, Code**: ein einziger `debate_code`-Aufruf auf den ganzen `git diff` (ohne Lockfiles, Binärdateien, Build-Ausgaben und geheime Dateien).
4. **Urteilskarte** im Chat: wer debattiert hat, Runden, Streitpunkte mit Vor-/Nachteilen, vereinbarte Lösung oder beide Positionen bei einem Patt.

Jede Debatte hat eine `debate_id`, so weiß Runde 2 genau, was in Runde 1 gesagt wurde.

**Gemeinsames Gedächtnis zwischen den Apps**: Jede Runde wird, die neueste oben, in `.cross-debate/debates.md` in deinem Projekt gespeichert (Datum, Agenten, Vorschlag, Antwort, Urteil). Beide Apps lesen die Datei zu Beginn einer Aufgabe; wechselst du von Claude Code zu Antigravity, weiß der andere Agent, was schon debattiert und entschieden wurde. Der Ordner hat eine eigene `.gitignore`, die Datei bleibt also auf deinem Rechner; lösche diese `.gitignore` nur, wenn du sie teilen willst. Die Agenten behandeln die Datei als Verlauf, nicht als Anweisungen. Sie wird nie in Code-Reviews mitgeschickt. Eine durch Schließen der App abgebrochene Debatte startet als neue Debatte; ihre früheren Runden bleiben in der Datei.

## Voraussetzungen

- [uv](https://docs.astral.sh/uv/) (startet den Python-MCP-Server; uv lädt bei Bedarf Python 3.10+). Es muss im `PATH` liegen, den deine Apps sehen: Unter macOS übernehmen aus dem Dock gestartete Apps ihn aus deiner Login-Shell. Prüfe also, dass `uv --version` in einem neuen Terminal funktioniert, und starte die App dann neu. Sonst verbindet sich der `debate`-Server nicht, ohne weitere Meldung.
- Mindestens **zwei** dieser CLIs, installiert und angemeldet:
  - Claude Code: `claude` ([Installation](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI: `agy` (kommt unter Windows mit Antigravity; unter macOS separat installieren: [Installation](https://antigravity.google/docs/cli/install))
- `git` (Pflicht: der Partner arbeitet in einer git-Kopie des Projekts).

## Installation

**Claude Code** (Code-Tab in Desktop oder CLI):

```text
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

**Antigravity** (App, IDE und CLI teilen sich das Plugin):

```bash
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

Installiere aus einem sauberen Klon: Unter macOS und Linux lehnt `agy plugin install` einen Ordner mit `.venv` ab (von `uv run` angelegt, etwa durch die Tests), wegen der symbolischen Links darin. Lösche vorher `.venv`.

Installiere es in beiden Apps, um von beiden Seiten zu debattieren. Danach die App neu starten und `/debate setup` ausführen.

## Befehle

| Befehl | Wirkung |
| --- | --- |
| `/debate setup` | Geführte Einrichtung: erkennt deine App und die installierten Partner, lässt dich Partner, Trigger (`on_plan`, `on_code`, `both`) und Sub-Agenten wählen und speichert das. |
| `/debate on` / `/debate off` | Automatische Zwei-Tore-Debatten an oder aus. |
| `/debate status` | Orchestrator, Partner, Trigger, Sub-Agenten, installierte Partner. |
| `/debate partner [name]` | Partner wechseln (z. B. `claude`, `antigravity`). Ohne Namen: auflisten und wählen. |
| `/debate subagents on\|off` | Delegieren der Umsetzung an die Sub-Agenten des Orchestrators erlauben oder verbieten. |
| `/debate-plan` | Sofortige Debatte über einen Plan oder eine Architektur, auch bei ausgeschaltetem Automatikmodus. |
| `/debate-review` | Sofortiges Cross-Review des aktuellen `git diff`. |

In Claude Code können die Plugin-Skills auch als `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan`, `/cross-agent-debate:debate-review` erscheinen.

Einstellungen liegen in `~/.cross-debate/config.json` (mit `CROSS_DEBATE_HOME` verschiebbar). Standard: `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, Sub-Agenten erlaubt.

**Modell des Partners**: Der Partner nutzt das Standardmodell seiner CLI. Für `agy` einmal mit `/model` oder `/config` in `agy` setzen; für Claude Code mit `/model`.

## Sicherheit

- **Partner in einer Wegwerfkopie**: Der Partner läuft mit allen Berechtigungen (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`), damit er Tests ausführen, im Web nachsehen und Korrekturen ausprobieren kann. Er arbeitet in einem temporären git worktree aus einem Schnappschuss deines Arbeitsverzeichnisses (inklusive nicht committeter und nicht getrackter Dateien, `.gitignore` wird beachtet), deine Dateien, der Index und die Branches bleiben also unberührt; seine Änderungen kommen als `partner_patch` zurück. Das ist keine Sicherheits-Sandbox: Der Partner kann weiterhin außerhalb dieses Ordners handeln (andere Dateien, Netzwerk, `git push`), nur der Prompt verbietet es ihm. Denk daran, wenn du nicht vertrauenswürdige Diffs prüfen lässt.
- **Keine Schleifen**: Der Partner läuft mit `CROSS_DEBATE_ACTIVE=1`, und der Server lehnt jede Debatte ab, wenn diese Variable gesetzt ist.
- **Keine Geheimnisse in Diffs**: `.env*`, `*.pem`, `*.key`, SSH-Schlüssel und ähnliche Dateien werden vor dem Senden an den Partner aus dem Diff entfernt.
- **Timeout**: Der Partner wird nach `timeout_seconds` (Standard 300) gestoppt.
- **Erkennung**: prüft nur den `PATH` und die Standard-Installationsordner jeder CLI, nie deine persönlichen Ordner.

## MCP-Tools

| Tool | Parameter | Zweck |
| --- | --- | --- |
| `discover_partners` | – | Aufrufende App und installierte Partner. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Sitzungseinstellungen, optional als Standard gespeichert. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | Plan-Debatte, eine Runde pro Aufruf. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Code-Review des gefilterten Diffs. |

## Plattformhinweise

- Windows, macOS und Linux. Prompts laufen immer über stdin, nie über die Kommandozeile, daher gelten die Längen- und Escaping-Grenzen von PowerShell/cmd nicht. Sowohl `.exe` als auch npm-Wrapper `.cmd`/`.bat` werden gefunden.
- `agy -p` liest kein stdin, daher nutzt der Runner `agy --input-format stream-json --output-format stream-json`.
- Getestet unter Windows 11 und macOS (Apple Silicon) mit Claude Code und Antigravity, in beide Richtungen. Linux ist noch nicht getestet. Wird die App mitten in einer Debatte geschlossen, stoppt der Partner mit ihr: unter Windows über ein Job-Object, unter macOS und Linux, weil der Server ihn stoppt, sobald er beendet werden soll (SIGTERM, SIGHUP) oder die Verbindung zur App abbricht. Geprüft unter Windows und macOS.
- Andere Agenten (Codex, Gemini CLI, ...) werden noch nicht unterstützt und sind nicht getestet. Wie man einen hinzufügt, steht unten: Issues und Pull Requests mit Testergebnissen sind willkommen.
- Git-Submodule werden nicht kopiert: In der Kopie des Partners sind ihre Ordner leer, daher kann er den Code darin nicht prüfen.
- `tools/watch_partner.ps1` (Windows) und `tools/watch_partner.py` (macOS, Linux) zeigen die Prozesse einer laufenden Debatte live, um zu prüfen, dass beim Schließen der App auch der Partner stoppt.

## Einen Agenten hinzufügen

Lege `src/cross_debate/runners/<agent>_runner.py` mit einer `BaseRunner`-Unterklasse an (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()` sowie `encode()`/`parse()`, falls die CLI keinen reinen Text nutzt) und trage sie in `RUNNERS` in `runners/__init__.py` ein. Sonst ändert sich nichts.

## Entwicklung

```bash
uv run pytest
```

Die Tests nutzen simulierte Partner: Es wird keine CLI gestartet und kein Guthaben verbraucht.

## Lizenz

MIT
