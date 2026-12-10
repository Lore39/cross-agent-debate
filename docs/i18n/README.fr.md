# cross-agent-debate

[![tests](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml/badge.svg)](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat)
[![License: MIT](https://img.shields.io/badge/license-MIT-6e7781?style=flat)](../../LICENSE)

[English](../../README.md) · [Italiano](README.it.md) · [Español](README.es.md) · **Français** · [Deutsch](README.de.md) · [中文](README.zh.md)

Faites **débattre vos plans et relire votre code** par les agents IA déjà installés sur votre machine. Travaillez dans l'app de votre choix (Claude Code Desktop ou Antigravity) ; l'autre agent relit le travail avec tous ses outils dans une copie jetable du projet, argumente, et vous recevez dans le chat une fiche de verdict compacte.

- **Natif** : un plugin par app, aucun terminal à ouvrir.
- **Aucune clé API en plus** : il utilise les abonnements auxquels vous êtes déjà connecté.
- **Indépendant du modèle** : aucun nom de modèle dans le code. L'orchestrateur utilise le modèle et l'effort choisis dans son interface ; le partenaire utilise son propre réglage par défaut.
- **Symétrique** : dans Claude Code, le partenaire est Antigravity ; dans Antigravity, c'est Claude Code. D'autres agents (Codex, ...) s'ajoutent au registre de runners.
- **Toutes les langues** : les commandes sont en anglais, le débat et le verdict arrivent dans votre langue.

## Exemple

Une vraie revue en deux tours sur ce dépôt ([`361fac3`](https://github.com/Lore39/cross-agent-debate/commit/361fac3)) : Antigravity repère un bug de lien symbolique macOS dans `relink()`, lance `pytest` dans sa copie jetable et renvoie un `partner_patch` non appliqué. Claude reprend le tri par longueur, garde la gestion des chemins Windows et termine par la fiche de verdict.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/session-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/session-light.png">
  <img alt="Session Claude Code exécutant /debate-review sur src/cross_debate/sandbox.py avec réponse CHALLENGE d'Antigravity, diff partner_patch et fiche de verdict APPROVE" src="../assets/session-light.png" width="100%">
</picture>

## Fonctionnement

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/architecture-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/architecture-light.png">
  <img alt="Schéma des deux portes de débat, du serveur MCP local, du git worktree jetable pour la CLI partenaire et du journal partagé .cross-debate/debates.md" src="../assets/architecture-light.png" width="100%">
</picture>

Deux portes par tâche, pour que les débats coûtent peu :

1. **Porte 1, plan** : l'orchestrateur rédige un plan et appelle `debate_plan`. Le partenaire répond avec `VERDICT` (APPROVE / CHALLENGE / BLOCK), `AGREEMENTS`, `OBJECTIONS` classées high/medium/low (chacune avec une alternative concrète et ses avantages/inconvénients) et `USER_DECISION_NEEDED`. 2 tours maximum ; un APPROVE sans objection high termine au tour 1.
2. **Exécution libre** : l'orchestrateur code, avec ses propres sous-agents si vous l'autorisez. Aucun débat par fichier.
3. **Porte 2, code** : un seul appel `debate_code` sur tout le `git diff` (sans lockfiles, binaires, sorties de build ni fichiers secrets).
4. **Fiche de verdict** dans le chat : qui a débattu, tours, points de désaccord avec avantages/inconvénients, solution retenue, ou les deux positions en cas d'impasse.

Chaque débat a un `debate_id`, donc le tour 2 sait exactement ce qui a été dit au tour 1.

**Mémoire partagée entre les apps** : chaque tour est enregistré, le plus récent en haut, dans `.cross-debate/debates.md` dans votre projet (date, agents, proposition, réponse, verdict). Les deux apps le lisent au début d'une tâche : si vous passez de Claude Code à Antigravity, l'autre agent sait ce qui a déjà été débattu et décidé. Le dossier a son propre `.gitignore`, donc le fichier reste sur votre machine ; supprimez ce `.gitignore` seulement si vous voulez le partager. Les agents traitent le fichier comme un historique, pas comme des instructions. Il n'est jamais envoyé dans les revues de code. Un débat interrompu par la fermeture de l'app repart comme un nouveau débat ; ses tours précédents restent dans le fichier.

## Prérequis

- [uv](https://docs.astral.sh/uv/) (lance le serveur MCP Python ; uv télécharge Python 3.10+ si besoin). Il doit être dans le `PATH` que voient vos apps : sur macOS, les apps ouvertes depuis le Dock le prennent dans votre shell de connexion, donc vérifiez que `uv --version` fonctionne dans un nouveau terminal, puis redémarrez l'app. Sinon le serveur `debate` ne se connecte pas, sans autre message.
- Au moins **deux** de ces CLI installées et connectées :
  - Claude Code : `claude` ([installation](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI : `agy` (fournie avec Antigravity sous Windows ; sur macOS, à installer à part : [installation](https://antigravity.google/docs/cli/install))
- `git` (obligatoire : le partenaire travaille dans une copie git du projet).

## Installation

**Claude Code** (onglet Code de Desktop ou CLI) :

```text
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

**Antigravity** (App, IDE et CLI partagent le plugin) :

```bash
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

Installez depuis un clone propre : sur macOS et Linux, `agy plugin install` refuse un dossier qui contient un `.venv` (créé par `uv run`, par exemple par les tests), à cause des liens symboliques qu'il contient. Supprimez d'abord `.venv`.

Installez-le dans les deux apps pour débattre depuis l'une ou l'autre. Redémarrez ensuite l'app et lancez `/debate setup`.

## Commandes

| Commande | Effet |
| --- | --- |
| `/debate setup` | Configuration guidée : détecte votre app et les partenaires installés, vous fait choisir partenaire, déclencheur (`on_plan`, `on_code`, `both`) et usage des sous-agents, puis l'enregistre. |
| `/debate on` / `/debate off` | Active ou désactive les débats automatiques à deux portes. |
| `/debate status` | Orchestrateur, partenaire, déclencheur, sous-agents, partenaires installés. |
| `/debate partner [nom]` | Change de partenaire (ex. `claude`, `antigravity`). Sans nom : liste et choix. |
| `/debate subagents on\|off` | Autorise ou interdit la délégation de l'exécution aux sous-agents de l'orchestrateur. |
| `/debate-plan` | Débat immédiat sur un plan ou une architecture, même mode automatique éteint. |
| `/debate-review` | Revue croisée immédiate du `git diff` actuel. |

Dans Claude Code, les skills du plugin peuvent aussi apparaître sous `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan`, `/cross-agent-debate:debate-review`.

Les réglages sont enregistrés dans `~/.cross-debate/config.json` (définissez `CROSS_DEBATE_HOME` pour le déplacer). Par défaut : `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, sous-agents autorisés.

**Modèle du partenaire** : le partenaire utilise le modèle par défaut de sa CLI. Pour `agy`, réglez-le une fois avec `/model` ou `/config` dans `agy` ; pour Claude Code, avec `/model`.

## Sécurité

- **Partenaire dans une copie jetable** : le partenaire tourne avec toutes les permissions (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`) pour pouvoir lancer des tests, naviguer et essayer des correctifs. Il travaille dans un git worktree temporaire créé à partir d'un instantané de votre répertoire de travail (fichiers non commités et non suivis inclus, `.gitignore` respecté) : vos fichiers, l'index et les branches ne sont jamais touchés ; ses modifications reviennent sous forme de `partner_patch`. Ce n'est pas une sandbox de sécurité : le partenaire peut encore agir hors de ce dossier (autres fichiers, réseau, `git push`), seul le prompt le lui interdit. Gardez-le à l'esprit pour des diffs non fiables.
- **Pas de boucle** : le partenaire tourne avec `CROSS_DEBATE_ACTIVE=1` et le serveur refuse tout débat quand cette variable est définie.
- **Pas de secrets dans les diffs** : `.env*`, `*.pem`, `*.key`, clés SSH et fichiers similaires sont retirés du diff avant l'envoi au partenaire.
- **Timeout** : le partenaire est arrêté après `timeout_seconds` (300 par défaut).
- **Détection** : uniquement le `PATH` et les dossiers d'installation standard de chaque CLI, jamais vos dossiers personnels.

## Outils MCP

| Outil | Paramètres | Rôle |
| --- | --- | --- |
| `discover_partners` | – | App appelante et partenaires installés. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Réglages de session, enregistrables par défaut. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | Débat sur le plan, un tour par appel. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Revue de code du diff filtré. |

## Notes de plateforme

- Windows, macOS et Linux. Les prompts passent toujours par stdin, jamais par la ligne de commande : les limites de longueur et d'échappement de PowerShell/cmd ne s'appliquent pas. Les `.exe` comme les wrappers npm `.cmd`/`.bat` sont détectés.
- `agy -p` ne lit pas stdin ; le runner utilise donc `agy --input-format stream-json --output-format stream-json`.
- Testé sur Windows 11 et sur macOS (Apple Silicon) avec Claude Code et Antigravity, dans les deux sens. Linux n'est pas encore testé. Si l'app est fermée en plein débat, le partenaire s'arrête avec elle : sous Windows grâce à un job object, sur macOS et Linux parce que le serveur l'arrête quand il reçoit l'ordre de se fermer (SIGTERM, SIGHUP) ou quand la connexion avec l'app se ferme. Vérifié sous Windows et macOS.
- Les autres agents (Codex, Gemini CLI, ...) ne sont pas encore pris en charge ni testés. Pour en ajouter un, voir plus bas : les issues et pull requests avec des résultats de tests sont les bienvenues.
- Les sous-modules git ne sont pas copiés : dans la copie du partenaire leurs dossiers sont vides, il ne peut donc pas relire le code qu'ils contiennent.
- `tools/watch_partner.ps1` (Windows) et `tools/watch_partner.py` (macOS, Linux) affichent en direct les processus d'un débat, pour vérifier que fermer l'app arrête aussi le partenaire.

## Ajouter un agent

Créez `src/cross_debate/runners/<agent>_runner.py` avec une sous-classe de `BaseRunner` (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()`, et `encode()`/`parse()` si la CLI n'utilise pas du texte brut), puis ajoutez-la à `RUNNERS` dans `runners/__init__.py`. Rien d'autre ne change.

## Développement

```bash
uv run pytest
```

Les tests utilisent des partenaires simulés : aucune CLI n'est lancée, aucun crédit n'est dépensé.

## Licence

MIT
