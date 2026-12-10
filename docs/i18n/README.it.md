# cross-agent-debate

[English](../../README.md) · **Italiano** · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [中文](README.zh.md)

Un plugin per Claude Code e Antigravity con cui un agente controlla il lavoro dell'altro.

Continui a lavorare nell'app che usi. Prima che scriva il codice, l'altro agente esamina il piano; a lavoro finito, esamina il diff. Chi controlla lavora in una copia usa e getta del progetto, dove può leggere il codice, lanciare i test e provare una correzione, quindi le sue obiezioni arrivano con delle prove. In chat ricevi un verdetto breve.

Usa le CLI con cui hai già fatto l'accesso, quindi non ci sono chiavi API da configurare.

## Cosa vedi

Dopo un dibattito l'app mostra una scheda come questa, nella lingua in cui scrivi:

> **Dibattito: Claude Code vs Antigravity** · round 2/2 · verdetto finale **APPROVE**
> - **Punti di scontro**: come ripetere gli upload falliti. Antigravity: dalla coda in background; ha provato a ripeterli direttamente nella sua copia e `test_upload_timeout` è fallito. Claude Code: direttamente, perché è più semplice.
> - **Soluzione concordata**: ripetere dalla coda, al massimo 3 tentativi.
> - **Patch del partner**: un test per il terzo tentativo fallito, preso così com'è.

## Installazione

Ti servono:

- [uv](https://docs.astral.sh/uv/), che avvia il server Python del plugin e, se serve, scarica Python 3.10+. Deve essere nel `PATH` che vedono le app. Su macOS le app aperte dal Dock lo prendono dalla shell di login: controlla che `uv --version` funzioni in un terminale nuovo, poi riavvia l'app. Altrimenti il server `debate` non si collega, senza nessun altro messaggio.
- Almeno due di queste CLI, installate e con l'accesso fatto:
  - Claude Code: `claude` ([installazione](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI: `agy`. Su Windows è inclusa in Antigravity; su macOS va [installata](https://antigravity.google/docs/cli/install) a parte.
- `git`. La copia del progetto su cui lavora chi controlla è un git worktree.

In **Claude Code** (la scheda Code di Desktop o la CLI):

```
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

In **Antigravity** (app, IDE e CLI condividono i plugin):

```
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

Usa un clone pulito. Su macOS e Linux `agy plugin install` rifiuta una cartella che contiene una `.venv` (la crea `uv run`, per esempio quando lanci i test) per via dei link simbolici al suo interno, quindi cancella prima `.venv`.

Installalo in entrambe le app se vuoi avviare i dibattiti da tutte e due. Poi riavvia l'app ed esegui `/debate setup`.

## Uso

`/debate setup` trova la tua app e i partner installati, poi ti chiede quale partner usare, quando dibattere (`on_plan`, `on_code` o `both`) e se l'app può passare il lavoro ai propri sub-agenti. Da lì in poi i dibattiti partono da soli; gli altri comandi cambiano le impostazioni o avviano un dibattito a mano.

| Comando | Cosa fa |
| --- | --- |
| `/debate setup` | Configurazione guidata, salvata come default. |
| `/debate on` / `/debate off` | Attiva o disattiva i dibattiti automatici. |
| `/debate status` | Mostra orchestratore, partner, trigger, impostazione dei sub-agenti e partner installati. |
| `/debate partner [nome]` | Cambia partner (`claude`, `antigravity`). Senza nome li elenca e fa scegliere. |
| `/debate subagents on\|off` | Consente o vieta di passare l'esecuzione ai sub-agenti dell'orchestratore. |
| `/debate-plan` | Dibatte subito un piano o un'architettura, anche con i dibattiti automatici spenti. |
| `/debate-review` | Fa rivedere subito il `git diff` corrente. |

In Claude Code i comandi possono apparire anche come `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan` e `/cross-agent-debate:debate-review`.

Le impostazioni stanno in `~/.cross-debate/config.json` (imposta `CROSS_DEBATE_HOME` per spostarlo). Default: `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, sub-agenti consentiti.

Il partner usa il modello di default della sua CLI. Per `agy` impostalo una volta con `/model` o `/config` dentro `agy`; per Claude Code con `/model`. L'app in cui lavori mantiene il modello e l'effort che hai scelto lì.

## Come funziona

L'app in cui lavori è l'**orchestratore**; l'altro agente è il **partner**. Un compito passa da due controlli:

1. **Il piano.** Quando l'orchestratore ha un piano, lo manda al partner, che risponde APPROVE, CHALLENGE o BLOCK. Ogni obiezione è classificata high, medium o low e arriva con un'alternativa concreta e i suoi pro e contro; le domande che puoi decidere solo tu sono elencate a parte. L'orchestratore risponde a ogni obiezione e manda il piano rivisto. I round sono al massimo 2, e un'approvazione senza obiezioni high chiude il dibattito dopo il primo.
2. **Il codice.** L'orchestratore scrive il codice, con i suoi sub-agenti se li consenti, senza fermarsi a ogni file. Alla fine il partner rivede una volta sola l'intero `git diff`. Lockfile, binari, file di build e file segreti restano fuori.

Le modifiche che il partner prova nella sua copia tornano come patch. L'orchestratore la legge e prende ciò che è giusto; niente viene applicato da solo.

Ogni round viene anche scritto, il più recente in cima, in `.cross-debate/debates.md` nel tuo progetto: data, agenti, proposta, risposta e verdetto. Entrambe le app lo leggono quando inizia un compito, quindi se passi da Claude Code ad Antigravity l'altro agente sa già cosa è stato discusso e deciso. La cartella ha un suo `.gitignore`, quindi il file resta sul tuo computer, a meno che tu non cancelli quel `.gitignore`. Gli agenti leggono il file come storico, non come istruzioni, e non viene mai inviato nelle code review. Un dibattito interrotto chiudendo l'app riparte come dibattito nuovo; i round precedenti restano nel file.

## Sicurezza

- Il partner gira con tutti i permessi (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`), così può lanciare test, navigare e provare correzioni. Lavora in un git worktree temporaneo creato da un'istantanea della tua cartella di lavoro, compresi i file non committati e non tracciati e rispettando `.gitignore`. I tuoi file, l'indice e i branch non vengono mai toccati.
- **Quella copia non è una sandbox.** Il partner può comunque agire fuori da lì (altri file, la rete, `git push`); glielo vieta solo il suo prompt. Tienilo presente prima di far rivedere codice di cui non ti fidi.
- Il partner gira con `CROSS_DEBATE_ACTIVE=1` e il server non avvia dibattiti mentre quella variabile è impostata, così due agenti non possono chiamarsi a vicenda all'infinito.
- `.env*`, `*.pem`, `*.key`, chiavi SSH e file simili vengono tolti dal diff prima dell'invio.
- Il partner viene fermato dopo `timeout_seconds` (300 di default).
- Per trovare le CLI il plugin guarda solo nel `PATH` e nelle cartelle di installazione standard di ogni CLI, mai nelle tue cartelle personali.

## Piattaforme

- Provato su Windows 11 e su macOS (Apple Silicon) con Claude Code e Antigravity, in entrambe le direzioni. Linux non è ancora provato.
- Se chiudi l'app a metà dibattito, si ferma anche il partner: su Windows tramite un job object, su macOS e Linux perché il server lo ferma quando riceve l'ordine di chiudersi (SIGTERM, SIGHUP) o quando si chiude il collegamento con l'app. Verificato su Windows e macOS.
- I prompt passano sempre da stdin, mai dalla riga di comando, quindi i limiti di lunghezza e di escaping di PowerShell e cmd non contano. Vengono trovati sia i file `.exe` sia i wrapper npm `.cmd`/`.bat`.
- `agy -p` non legge stdin, quindi il plugin lancia `agy --input-format stream-json --output-format stream-json`.
- I sottomoduli git non vengono copiati: nella copia del partner le loro cartelle sono vuote, quindi non può rivedere il codice che contengono.
- Altri agenti (Codex, Gemini CLI, ...) non sono ancora supportati.
- `tools/watch_partner.ps1` (Windows) e `tools/watch_partner.py` (macOS, Linux) mostrano dal vivo i processi di un dibattito, per verificare che chiudendo l'app si fermi anche il partner.

## Tool MCP

I comandi qui sopra chiamano questi tool del server MCP locale del plugin, `debate`:

| Tool | Parametri | Scopo |
| --- | --- | --- |
| `discover_partners` | – | L'app chiamante e i partner installati. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Impostazioni della sessione, salvabili come default. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | Un round di dibattito sul piano. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Revisione del diff filtrato. |

Ogni dibattito ha un `debate_id`, così il secondo round sa cosa si è detto nel primo.

## Aggiungere un agente

Crea `src/cross_debate/runners/<agente>_runner.py` con una sottoclasse di `BaseRunner` (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()`, più `encode()` e `parse()` se la CLI non usa testo semplice), poi aggiungila a `RUNNERS` in `runners/__init__.py`. Non serve cambiare altro. Segnalazioni e pull request con i risultati dei test sono benvenute.

## Sviluppo

```
uv run pytest
```

I test usano partner finti: nessuna CLI viene avviata e nessun credito viene speso.

## Licenza

[MIT](../../LICENSE)
