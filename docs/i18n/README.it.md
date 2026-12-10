# cross-agent-debate

[![tests](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml/badge.svg)](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat)
[![License: MIT](https://img.shields.io/badge/license-MIT-6e7781?style=flat)](../../LICENSE)

[English](../../README.md) · **Italiano** · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [中文](README.zh.md)

Fai **dibattere i tuoi piani e revisionare il tuo codice** dagli agenti AI già installati sul tuo PC. Lavori nell'app che preferisci (Claude Code Desktop o Antigravity); l'altro agente rivede il lavoro con tutti i suoi strumenti in una copia usa e getta del progetto, controbatte, e in chat ricevi una scheda verdetto compatta.

- **Nativo**: un plugin per ogni app, nessun terminale da aprire.
- **Nessuna chiave API extra**: usa gli abbonamenti con cui hai già fatto l'accesso.
- **Indipendente dal modello**: nessun nome di modello nel codice. L'orchestratore usa modello ed effort scelti nella sua interfaccia; il partner usa il proprio default.
- **Simmetrico**: in Claude Code il partner è Antigravity; in Antigravity il partner è Claude Code. Altri agenti (Codex, ...) si aggiungono al registro dei runner.
- **Ogni lingua**: i comandi sono in inglese, dibattito e verdetto arrivano nella tua lingua.

## Esempio

Una vera revisione in due round su questo stesso repository ([`361fac3`](https://github.com/Lore39/cross-agent-debate/commit/361fac3)): Antigravity individua un bug dei symlink su macOS in `relink()`, esegue `pytest` nella sua copia usa e getta e propone una `partner_patch` non applicata. Claude prende l'ordinamento, mantiene la gestione dei path Windows e chiude con la scheda verdetto.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/session-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/session-light.png">
  <img alt="Sessione Claude Code con /debate-review su src/cross_debate/sandbox.py: Antigravity risponde con CHALLENGE e una partner_patch, poi APPROVE nella scheda verdetto" src="../assets/session-light.png" width="100%">
</picture>

## Come funziona

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/architecture-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/architecture-light.png">
  <img alt="Schema dei due cancelli di dibattito, del server MCP locale, del git worktree usa e getta per la CLI partner e del log condiviso .cross-debate/debates.md" src="../assets/architecture-light.png" width="100%">
</picture>

Due cancelli per task, così i dibattiti costano poco:

1. **Gate 1, piano**: l'orchestratore scrive un piano e chiama `debate_plan`. Il partner risponde con `VERDICT` (APPROVE / CHALLENGE / BLOCK), `AGREEMENTS`, `OBJECTIONS` ordinate high/medium/low (ognuna con un'alternativa concreta e i suoi pro/contro) e `USER_DECISION_NEEDED`. Massimo 2 round; un APPROVE senza obiezioni high chiude al round 1.
2. **Esecuzione libera**: l'orchestratore scrive il codice, con i propri sub-agenti se lo consenti. Nessun dibattito per singolo file.
3. **Gate 2, codice**: una sola chiamata `debate_code` sull'intero `git diff` (senza lockfile, binari, build e file segreti).
4. **Scheda verdetto** in chat: chi ha dibattuto, round, punti di scontro con pro/contro, soluzione concordata, o le due posizioni se resta uno stallo.

Ogni dibattito ha un `debate_id`, così il round 2 sa esattamente cosa si è detto nel round 1.

**Memoria condivisa tra le app**: ogni round viene salvato, il più recente in cima, in `.cross-debate/debates.md` nel tuo progetto (data, agenti, proposta, risposta, verdetto). Entrambe le app lo leggono all'inizio di un task, quindi se passi da Claude Code ad Antigravity l'altro agente sa cosa è già stato discusso e deciso. La cartella ha un suo `.gitignore`, quindi il file resta sul tuo computer; cancella quel `.gitignore` solo se vuoi condividerlo. Gli agenti trattano il file come storico, non come istruzioni. Non viene mai inviato nelle code review. Un dibattito interrotto chiudendo l'app riparte come dibattito nuovo; i round precedenti restano nel file.

## Requisiti

- [uv](https://docs.astral.sh/uv/) (avvia il server MCP Python; se serve, uv scarica Python 3.10+). Deve essere nel `PATH` che vedono le app: su macOS le app aperte dal Dock lo prendono dalla shell di login, quindi controlla che `uv --version` funzioni in un terminale nuovo, poi riavvia l'app. Altrimenti il server `debate` non si collega, senza altri messaggi.
- Almeno **due** di queste CLI installate e con accesso effettuato:
  - Claude Code: `claude` ([installazione](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI: `agy` (inclusa in Antigravity su Windows; su macOS va installata a parte: [installazione](https://antigravity.google/docs/cli/install))
- `git` (obbligatorio: il partner lavora in una copia git del progetto).

## Installazione

**Claude Code** (scheda Code di Desktop o CLI):

```text
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

**Antigravity** (App, IDE e CLI condividono il plugin):

```bash
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

Installa da un clone pulito: su macOS e Linux `agy plugin install` rifiuta una cartella che contiene una `.venv` (creata da `uv run`, per esempio dai test), per via dei link simbolici al suo interno. Cancella prima `.venv`.

Installalo in entrambe le app per dibattere da tutti e due i lati. Poi riavvia l'app ed esegui `/debate setup`.

## Comandi

| Comando | Cosa fa |
| --- | --- |
| `/debate setup` | Configurazione guidata: trova la tua app e i partner installati, ti fa scegliere partner, trigger (`on_plan`, `on_code`, `both`) e uso dei sub-agenti, e li salva. |
| `/debate on` / `/debate off` | Attiva o disattiva i dibattiti automatici a due cancelli. |
| `/debate status` | Orchestratore, partner, trigger, sub-agenti, partner installati. |
| `/debate partner [nome]` | Cambia partner (es. `claude`, `antigravity`). Senza nome: elenca e fa scegliere. |
| `/debate subagents on\|off` | Consente o vieta di delegare l'esecuzione ai sub-agenti dell'orchestratore. |
| `/debate-plan` | Dibattito immediato su un piano o un'architettura, anche con modalità automatica spenta. |
| `/debate-review` | Revisione incrociata immediata del `git diff` corrente. |

In Claude Code le skill del plugin possono apparire anche come `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan`, `/cross-agent-debate:debate-review`.

Le impostazioni sono salvate in `~/.cross-debate/config.json` (imposta `CROSS_DEBATE_HOME` per spostarlo). Default: `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, sub-agenti consentiti.

**Modello del partner**: il partner usa il modello di default della sua CLI. Per `agy` impostalo una volta con `/model` o `/config` dentro `agy`; per Claude Code con `/model`.

## Sicurezza

- **Partner in una copia usa e getta**: il partner gira con tutti i permessi (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`), così può eseguire test, navigare e provare correzioni. Lavora in un git worktree temporaneo creato da un'istantanea della tua cartella di lavoro (inclusi file non committati e non tracciati, rispettando `.gitignore`), quindi i tuoi file, l'indice e i branch non vengono mai toccati; le sue modifiche tornano come `partner_patch`. Non è una sandbox di sicurezza: il partner può comunque agire fuori da quella cartella (altri file, rete, `git push`), e solo il prompt glielo vieta. Tienilo presente quando fai rivedere diff non fidati.
- **Niente loop**: il partner gira con `CROSS_DEBATE_ACTIVE=1` e il server rifiuta ogni dibattito quando la variabile è impostata.
- **Niente segreti nei diff**: `.env*`, `*.pem`, `*.key`, chiavi SSH e file simili vengono tolti dal diff prima dell'invio al partner.
- **Timeout**: il partner viene fermato dopo `timeout_seconds` (default 300).
- **Rilevamento**: controlla solo il `PATH` e le cartelle di installazione standard di ogni CLI, mai le tue cartelle personali.

## Tool MCP

| Tool | Parametri | Scopo |
| --- | --- | --- |
| `discover_partners` | – | App chiamante e partner installati. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Impostazioni di sessione, salvabili come default. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | Dibattito sul piano, un round per chiamata. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Code review del diff filtrato. |

## Note sulle piattaforme

- Windows, macOS e Linux. I prompt passano sempre via stdin, mai dalla riga di comando, quindi i limiti di lunghezza ed escaping di PowerShell/cmd non si applicano. Vengono trovati sia `.exe` sia i wrapper npm `.cmd`/`.bat`.
- `agy -p` non legge stdin, quindi il runner usa `agy --input-format stream-json --output-format stream-json`.
- Provato su Windows 11 e su macOS (Apple Silicon) con Claude Code e Antigravity, in entrambe le direzioni. Linux non è ancora provato. Se l'app viene chiusa a metà dibattito, il partner si ferma con lei: su Windows tramite un job object, su macOS e Linux perché il server lo ferma quando riceve l'ordine di chiudersi (SIGTERM, SIGHUP) o quando il collegamento con l'app si chiude. Verificato su Windows e macOS.
- Altri agenti (Codex, Gemini CLI, ...) non sono ancora supportati né provati. Per aggiungerne uno vedi sotto: segnalazioni e pull request con i risultati dei test sono benvenute.
- I sottomoduli git non vengono copiati: nella copia del partner le loro cartelle sono vuote, quindi non può rivedere il codice che contengono.
- `tools/watch_partner.ps1` (Windows) e `tools/watch_partner.py` (macOS, Linux) mostrano dal vivo i processi di un dibattito, per verificare che chiudendo l'app si fermi anche il partner.

## Aggiungere un agente

Crea `src/cross_debate/runners/<agente>_runner.py` con una sottoclasse di `BaseRunner` (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()`, e `encode()`/`parse()` se la CLI non usa testo semplice), poi aggiungila a `RUNNERS` in `runners/__init__.py`. Nient'altro cambia.

## Sviluppo

```bash
uv run pytest
```

I test usano partner simulati: nessuna CLI viene avviata e nessun credito viene speso.

## Licenza

MIT
