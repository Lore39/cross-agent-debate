<div align="center">

<img src="../../assets/hero.svg" alt="L'orchestratore propone un piano, il partner lo contesta, e si accordano su un verdetto" width="100%">

# cross-agent-debate

### Due agenti AI per il codice. Una risposta migliore.

Gli agenti già installati sul tuo computer **dibattono i tuoi piani** e **revisionano il tuo codice**,<br>
direttamente nell'app in cui lavori, e ti consegnano una scheda verdetto compatta.

[![Licenza: MIT](https://img.shields.io/badge/license-MIT-blue)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](../../pyproject.toml)
[![Piattaforme](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-informational)](#riferimento)
[![Funziona con](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Antigravity-8A2BE2)](#1-requisiti)

[English](../../README.md) · **Italiano** · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [中文](README.zh.md)

[Avvio rapido](#avvio-rapido) · [Come funziona](#come-funziona) · [Comandi](#comandi) · [Sicurezza](#sicurezza)

</div>

---

## Perché ti piacerà

<table>
<tr>
<td width="50%" valign="top">

### 🔌 Nativo
Un plugin per ogni app. Nessun terminale da aprire, nessuna finestra in più: continui a lavorare dove sei.

</td>
<td width="50%" valign="top">

### 🔑 Nessuna chiave API extra
Usa gli abbonamenti con cui hai già fatto l'accesso. Niente da comprare o configurare in più.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🧪 Obiezioni verificate
Il partner lavora con tutti i suoi strumenti (terminale, test, browser) in una copia usa e getta del progetto, così può dimostrare quello che dice.

</td>
<td width="50%" valign="top">

### ⚖️ Simmetrico
In Claude Code il partner è Antigravity; in Antigravity è Claude Code. Altri agenti si aggiungono al registro dei runner.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🧠 Indipendente dal modello
Nessun nome di modello nel codice. Ogni app usa il modello e l'effort che hai scelto nelle sue impostazioni.

</td>
<td width="50%" valign="top">

### 🌍 La tua lingua
I comandi sono in inglese; dibattito e verdetto arrivano nella lingua in cui scrivi.

</td>
</tr>
</table>

## Come funziona

```mermaid
sequenceDiagram
    actor Tu
    participant O as Orchestratore<br/>(l'app in cui lavori)
    participant P as Partner<br/>(strumenti completi, copia usa e getta)
    Tu->>O: un compito
    O->>P: Gate 1 · il piano
    P-->>O: verdetto + obiezioni
    Note over O: scrive il codice
    O->>P: Gate 2 · il git diff
    P-->>O: verdetto + obiezioni
    O->>Tu: scheda verdetto
```

Due cancelli per compito, così i dibattiti restano rapidi ed economici:

| | Passo | Cosa succede |
| :-: | --- | --- |
| **1** | **Gate del piano** | Prima che venga scritto il codice, il partner legge il piano e risponde **APPROVE**, **CHALLENGE** o **BLOCK**, con obiezioni ordinate high / medium / low, ognuna con un'alternativa concreta e i suoi pro e contro, e segnala le domande che puoi decidere solo tu. Massimo 2 round; un'approvazione senza obiezioni high chiude al round 1. |
| **2** | **Esecuzione libera** | L'orchestratore scrive il codice, con i propri sub-agenti se lo consenti. Nessun dibattito per singolo file. |
| **3** | **Gate del codice** | Una sola revisione dell'intero `git diff`, senza lockfile, binari, file di build e file segreti. |
| **4** | **Scheda verdetto** | Chi ha dibattuto, quanti round, i punti di scontro, la soluzione concordata, o le due posizioni se resta uno stallo. |

### Cosa vedi in chat

> **Dibattito: Claude Code vs Antigravity** · round 2/2 · verdetto finale **APPROVE**
> - **Punti di scontro**: dove salvare i token. Partner: portachiavi di sistema (più sicuro, una dipendenza in più). Orchestratore: file cifrato (più semplice, più debole su computer condivisi).
> - **Soluzione concordata**: portachiavi, con il file cifrato come riserva dove non c'è un portachiavi.
> - **Patch del partner**: un test per i token scaduti, preso così com'è.

<sub>Un esempio: la scheda vera parla del tuo progetto, nella tua lingua.</sub>

### Memoria condivisa tra le app

Ogni round viene salvato, il più recente in cima, in `.cross-debate/debates.md` dentro il tuo progetto. Entrambe le app lo leggono all'inizio di un compito, quindi se passi da Claude Code ad Antigravity l'altro agente sa già cosa è stato discusso e deciso.

<details>
<summary>Altro sul file di memoria</summary>

<br>

Ogni voce contiene data, agenti, proposta, risposta e verdetto. La cartella ha un suo `.gitignore`, quindi il file resta sul tuo computer; cancella quel `.gitignore` solo se vuoi condividerlo. Gli agenti trattano il file come storico, non come istruzioni, e non viene mai inviato nelle code review. Un dibattito interrotto chiudendo l'app riparte come dibattito nuovo; i round precedenti restano nel file.

</details>

## Avvio rapido

### 1. Requisiti

- **[uv](https://docs.astral.sh/uv/)**: avvia il server Python del plugin e, se serve, scarica Python 3.10+. Deve essere nel `PATH` che vedono le app: su macOS le app aperte dal Dock lo prendono dalla shell di login, quindi controlla che `uv --version` funzioni in un terminale nuovo, poi riavvia l'app. Altrimenti il server `debate` non si collega, senza altri messaggi.
- **Almeno due** di queste CLI, installate e con accesso effettuato:
  - Claude Code: `claude` ([installazione](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI: `agy` (inclusa in Antigravity su Windows; su macOS va installata a parte: [installazione](https://antigravity.google/docs/cli/install))
- **git**: il partner lavora in una copia git del progetto.

### 2. Installa

**Claude Code** (scheda Code di Desktop o CLI):

```
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

**Antigravity** (App, IDE e CLI condividono il plugin):

```
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

> [!NOTE]
> Per Antigravity installa da un clone pulito: su macOS e Linux `agy plugin install` rifiuta una cartella che contiene una `.venv` (creata da `uv run`, per esempio dai test), per via dei link simbolici al suo interno. Cancella prima `.venv`.

Installalo in entrambe le app per dibattere da tutti e due i lati.

### 3. Configura

Riavvia l'app ed esegui:

```
/debate setup
```

Trova la tua app e i partner installati, e ti chiede quale partner usare, quando dibattere e se consentire i sub-agenti. Fatto: da qui in poi piani e codice ricevono un secondo parere.

## Comandi

| Comando | Cosa fa |
| --- | --- |
| `/debate setup` | Configurazione guidata: trova la tua app e i partner installati, ti fa scegliere partner, trigger (`on_plan`, `on_code`, `both`) e uso dei sub-agenti, e li salva. |
| `/debate on` · `/debate off` | Attiva o disattiva i dibattiti automatici a due cancelli. |
| `/debate status` | Orchestratore, partner, trigger, sub-agenti, partner installati. |
| `/debate partner [nome]` | Cambia partner (es. `claude`, `antigravity`). Senza nome: elenca e fa scegliere. |
| `/debate subagents on\|off` | Consente o vieta di delegare l'esecuzione ai sub-agenti dell'orchestratore. |
| `/debate-plan` | Dibattito immediato su un piano o un'architettura, anche con modalità automatica spenta. |
| `/debate-review` | Revisione incrociata immediata del `git diff` corrente. |

In Claude Code le skill del plugin possono apparire anche come `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan`, `/cross-agent-debate:debate-review`.

**Impostazioni** salvate in `~/.cross-debate/config.json` (imposta `CROSS_DEBATE_HOME` per spostarlo). Default: `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, sub-agenti consentiti.

**Modello del partner**: il partner usa il modello di default della sua CLI. Per `agy` impostalo una volta con `/model` o `/config` dentro `agy`; per Claude Code con `/model`.

## Sicurezza

- 📦 **Partner in una copia usa e getta**: il partner gira con tutti i permessi (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`), così può eseguire test, navigare e provare correzioni. Lavora in un git worktree temporaneo creato da un'istantanea della tua cartella di lavoro (inclusi file non committati e non tracciati, rispettando `.gitignore`), quindi i tuoi file, l'indice e i branch non vengono mai toccati; le sue modifiche tornano come `partner_patch`.
- 🔁 **Niente loop**: il partner gira con `CROSS_DEBATE_ACTIVE=1` e il server rifiuta ogni dibattito quando la variabile è impostata.
- 🔒 **Niente segreti nei diff**: `.env*`, `*.pem`, `*.key`, chiavi SSH e file simili vengono tolti dal diff prima dell'invio al partner.
- ⏱️ **Timeout**: il partner viene fermato dopo `timeout_seconds` (default 300).
- 🔎 **Rilevamento**: controlla solo il `PATH` e le cartelle di installazione standard di ogni CLI, mai le tue cartelle personali.

> [!WARNING]
> La copia usa e getta non è una sandbox di sicurezza: il partner può comunque agire fuori da quella cartella (altri file, rete, `git push`), e solo il prompt glielo vieta. Tienilo presente quando fai rivedere diff non fidati.

## Riferimento

<details>
<summary><b>Tool MCP</b></summary>

<br>

| Tool | Parametri | Scopo |
| --- | --- | --- |
| `discover_partners` | – | App chiamante e partner installati. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Impostazioni di sessione, salvabili come default. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | Dibattito sul piano, un round per chiamata. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Code review del diff filtrato. |

Ogni dibattito ha un `debate_id`, così il round 2 sa esattamente cosa si è detto nel round 1.

</details>

<details>
<summary><b>Note sulle piattaforme</b></summary>

<br>

- Windows, macOS e Linux. I prompt passano sempre via stdin, mai dalla riga di comando, quindi i limiti di lunghezza ed escaping di PowerShell/cmd non si applicano. Vengono trovati sia `.exe` sia i wrapper npm `.cmd`/`.bat`.
- `agy -p` non legge stdin, quindi il runner usa `agy --input-format stream-json --output-format stream-json`.
- Provato su Windows 11 e su macOS (Apple Silicon) con Claude Code e Antigravity, in entrambe le direzioni. Linux non è ancora provato. Se l'app viene chiusa a metà dibattito, il partner si ferma con lei: su Windows tramite un job object, su macOS e Linux perché il server lo ferma quando riceve l'ordine di chiudersi (SIGTERM, SIGHUP) o quando il collegamento con l'app si chiude. Verificato su Windows e macOS.
- Altri agenti (Codex, Gemini CLI, ...) non sono ancora supportati né provati. Per aggiungerne uno vedi sotto: segnalazioni e pull request con i risultati dei test sono benvenute.
- I sottomoduli git non vengono copiati: nella copia del partner le loro cartelle sono vuote, quindi non può rivedere il codice che contengono.
- `tools/watch_partner.ps1` (Windows) e `tools/watch_partner.py` (macOS, Linux) mostrano dal vivo i processi di un dibattito, per verificare che chiudendo l'app si fermi anche il partner.

</details>

<details>
<summary><b>Aggiungere un agente</b></summary>

<br>

Crea `src/cross_debate/runners/<agente>_runner.py` con una sottoclasse di `BaseRunner` (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()`, e `encode()`/`parse()` se la CLI non usa testo semplice), poi aggiungila a `RUNNERS` in `runners/__init__.py`. Nient'altro cambia.

</details>

<details>
<summary><b>Sviluppo</b></summary>

<br>

```
uv run pytest
```

I test usano partner simulati: nessuna CLI viene avviata e nessun credito viene speso.

</details>

## Licenza

[MIT](../../LICENSE)
