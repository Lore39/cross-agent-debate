# cross-agent-debate

[![tests](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml/badge.svg)](https://github.com/Lore39/cross-agent-debate/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat)
[![License: MIT](https://img.shields.io/badge/license-MIT-6e7781?style=flat)](../../LICENSE)

[English](../../README.md) · [Italiano](README.it.md) · **Español** · [Français](README.fr.md) · [Deutsch](README.de.md) · [中文](README.zh.md)

Haz que los agentes de IA que ya tienes instalados **debatan tus planes y revisen tu código entre sí**. Trabaja en la app que prefieras (Claude Code Desktop o Antigravity); el otro agente revisa el trabajo con todas sus herramientas en una copia desechable del proyecto, replica, y recibes en el chat una tarjeta de veredicto compacta.

- **Nativo**: un plugin para cada app, sin abrir terminales.
- **Sin claves API extra**: usa las suscripciones en las que ya has iniciado sesión.
- **Independiente del modelo**: ningún nombre de modelo en el código. El orquestador usa el modelo y el esfuerzo elegidos en su interfaz; el partner usa su propio valor por defecto.
- **Simétrico**: en Claude Code el partner es Antigravity; en Antigravity el partner es Claude Code. Más agentes (Codex, ...) se añaden al registro de runners.
- **Cualquier idioma**: los comandos están en inglés; el debate y el veredicto llegan en tu idioma.

## Ejemplo

Una revisión real en dos rondas sobre este mismo repositorio ([`361fac3`](https://github.com/Lore39/cross-agent-debate/commit/361fac3)): Antigravity detecta un fallo de enlaces simbólicos en macOS en `relink()`, ejecuta `pytest` dentro de su copia desechable y devuelve una `partner_patch` sin aplicar. Claude adopta el ordenamiento, conserva las rutas de Windows y cierra con la tarjeta de veredicto.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/session-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/session-light.png">
  <img alt="Sesión de Claude Code ejecutando /debate-review en src/cross_debate/sandbox.py con Antigravity devolviendo CHALLENGE, partner_patch y tarjeta final APPROVE" src="../assets/session-light.png" width="100%">
</picture>

## Cómo funciona

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/architecture-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="../assets/architecture-light.png">
  <img alt="Diagrama de las dos puertas de debate, servidor MCP local, git worktree desechable para la CLI partner y registro compartido .cross-debate/debates.md" src="../assets/architecture-light.png" width="100%">
</picture>

Dos puertas por tarea, para que los debates cuesten poco:

1. **Puerta 1, plan**: el orquestador escribe un plan y llama a `debate_plan`. El partner responde con `VERDICT` (APPROVE / CHALLENGE / BLOCK), `AGREEMENTS`, `OBJECTIONS` ordenadas high/medium/low (cada una con una alternativa concreta y sus pros/contras) y `USER_DECISION_NEEDED`. Máximo 2 rondas; un APPROVE sin objeciones high termina en la ronda 1.
2. **Ejecución libre**: el orquestador programa, con sus propios sub-agentes si lo permites. Ningún debate por archivo.
3. **Puerta 2, código**: una sola llamada a `debate_code` sobre todo el `git diff` (sin lockfiles, binarios, salida de build ni archivos secretos).
4. **Tarjeta de veredicto** en el chat: quién debatió, rondas, puntos de choque con pros/contras, solución acordada, o ambas posturas si queda un empate.

Cada debate tiene un `debate_id`, así la ronda 2 sabe exactamente qué se dijo en la ronda 1.

**Memoria compartida entre apps**: cada ronda se guarda, la más reciente arriba, en `.cross-debate/debates.md` en tu proyecto (fecha, agentes, propuesta, respuesta, veredicto). Ambas apps lo leen al empezar una tarea, así que si pasas de Claude Code a Antigravity, el otro agente sabe qué se ha debatido y decidido. La carpeta tiene su propio `.gitignore`, así que el archivo se queda en tu equipo; borra ese `.gitignore` solo si quieres compartirlo. Los agentes tratan el archivo como historial, no como instrucciones. Nunca se envía en las revisiones de código. Un debate cortado al cerrar la app vuelve a empezar como debate nuevo; sus rondas anteriores siguen en el archivo.

## Requisitos

- [uv](https://docs.astral.sh/uv/) (ejecuta el servidor MCP en Python; uv descarga Python 3.10+ si hace falta). Debe estar en el `PATH` que ven tus apps: en macOS, las apps abiertas desde el Dock lo toman de tu shell de inicio de sesión, así que comprueba que `uv --version` funciona en una terminal nueva y luego reinicia la app. Si no, el servidor `debate` no se conecta, sin ningún otro mensaje.
- Al menos **dos** de estas CLI instaladas y con sesión iniciada:
  - Claude Code: `claude` ([instalación](https://docs.claude.com/en/docs/claude-code/setup))
  - Antigravity CLI: `agy` (incluida en Antigravity en Windows; en macOS se instala aparte: [instalación](https://antigravity.google/docs/cli/install))
- `git` (obligatorio: el partner trabaja en una copia git del proyecto).

## Instalación

**Claude Code** (pestaña Code de Desktop o CLI):

```text
/plugin marketplace add Lore39/cross-agent-debate
/plugin install cross-agent-debate@cross-agent-debate
```

**Antigravity** (App, IDE y CLI comparten el plugin):

```bash
git clone https://github.com/Lore39/cross-agent-debate
agy plugin install ./cross-agent-debate
```

Instala desde un clon limpio: en macOS y Linux, `agy plugin install` rechaza una carpeta que contiene un `.venv` (creado por `uv run`, por ejemplo por los tests), por los enlaces simbólicos que hay dentro. Borra `.venv` antes.

Instálalo en ambas apps para debatir desde cualquiera de los dos lados. Luego reinicia la app y ejecuta `/debate setup`.

## Comandos

| Comando | Qué hace |
| --- | --- |
| `/debate setup` | Configuración guiada: detecta tu app y los partners instalados, te deja elegir partner, trigger (`on_plan`, `on_code`, `both`) y uso de sub-agentes, y lo guarda. |
| `/debate on` / `/debate off` | Activa o desactiva los debates automáticos de dos puertas. |
| `/debate status` | Orquestador, partner, trigger, sub-agentes, partners instalados. |
| `/debate partner [nombre]` | Cambia de partner (p. ej. `claude`, `antigravity`). Sin nombre: lista y elige. |
| `/debate subagents on\|off` | Permite o prohíbe delegar la ejecución a los sub-agentes del orquestador. |
| `/debate-plan` | Debate inmediato sobre un plan o una arquitectura, incluso con el modo automático apagado. |
| `/debate-review` | Revisión cruzada inmediata del `git diff` actual. |

En Claude Code las skills del plugin también pueden aparecer como `/cross-agent-debate:debate`, `/cross-agent-debate:debate-plan`, `/cross-agent-debate:debate-review`.

La configuración se guarda en `~/.cross-debate/config.json` (usa `CROSS_DEBATE_HOME` para moverla). Valores por defecto: `trigger=both`, `max_rounds=2`, `timeout_seconds=300`, sub-agentes permitidos.

**Modelo del partner**: el partner usa el modelo por defecto de su CLI. Para `agy`, fíjalo una vez con `/model` o `/config` dentro de `agy`; para Claude Code, con `/model`.

## Seguridad

- **Partner en una copia desechable**: el partner se ejecuta con todos los permisos (`claude -p --dangerously-skip-permissions`, `agy --dangerously-skip-permissions`) para poder ejecutar tests, navegar y probar correcciones. Trabaja en un git worktree temporal creado a partir de una instantánea de tu directorio de trabajo (incluidos archivos sin commit y sin seguimiento, respetando `.gitignore`), así que tus archivos, el índice y las ramas nunca se tocan; sus cambios vuelven como `partner_patch`. No es un sandbox de seguridad: el partner aún puede actuar fuera de esa carpeta (otros archivos, red, `git push`) y solo el prompt se lo prohíbe. Tenlo en cuenta al revisar diffs no confiables.
- **Sin bucles**: el partner se ejecuta con `CROSS_DEBATE_ACTIVE=1` y el servidor rechaza cualquier debate cuando esa variable está definida.
- **Sin secretos en los diffs**: `.env*`, `*.pem`, `*.key`, claves SSH y archivos similares se quitan del diff antes de enviarlo al partner.
- **Timeout**: el partner se detiene tras `timeout_seconds` (300 por defecto).
- **Detección**: solo revisa el `PATH` y las carpetas de instalación estándar de cada CLI, nunca tus carpetas personales.

## Herramientas MCP

| Herramienta | Parámetros | Función |
| --- | --- | --- |
| `discover_partners` | – | App llamante y partners instalados. |
| `configure_debate` | `enabled, partner, trigger, max_rounds, allow_subagents, timeout_seconds, save_default` | Ajustes de sesión, opcionalmente guardados por defecto. |
| `debate_plan` | `proposal, project_dir, files, context, debate_id` | Debate sobre el plan, una ronda por llamada. |
| `debate_code` | `summary, project_dir, git_diff, files, debate_id` | Revisión de código del diff filtrado. |

## Notas de plataforma

- Windows, macOS y Linux. Los prompts siempre van por stdin, nunca por la línea de comandos, así que no aplican los límites de longitud ni de escape de PowerShell/cmd. Se detectan tanto `.exe` como los wrappers npm `.cmd`/`.bat`.
- `agy -p` no lee stdin, así que el runner usa `agy --input-format stream-json --output-format stream-json`.
- Probado en Windows 11 y en macOS (Apple Silicon) con Claude Code y Antigravity, en ambas direcciones. Linux aún no está probado. Si la app se cierra a mitad de un debate, el partner se detiene con ella: en Windows mediante un job object, en macOS y Linux porque el servidor lo detiene cuando recibe la orden de cerrarse (SIGTERM, SIGHUP) o cuando se cierra la conexión con la app. Comprobado en Windows y macOS.
- Otros agentes (Codex, Gemini CLI, ...) aún no están soportados ni probados. Para añadir uno, ver abajo: los issues y pull requests con resultados de pruebas son bienvenidos.
- Los submódulos de git no se copian: en la copia del partner sus carpetas están vacías, así que no puede revisar el código que contienen.
- `tools/watch_partner.ps1` (Windows) y `tools/watch_partner.py` (macOS, Linux) muestran en vivo los procesos de un debate, para comprobar que al cerrar la app también se detiene el partner.

## Añadir un agente

Crea `src/cross_debate/runners/<agente>_runner.py` con una subclase de `BaseRunner` (`name`, `binaries`, `known_dirs`, `client_markers`, `env_markers`, `command()`, y `encode()`/`parse()` si la CLI no usa texto plano), y añádela a `RUNNERS` en `runners/__init__.py`. Nada más cambia.

## Desarrollo

```bash
uv run pytest
```

Los tests usan partners simulados: no se inicia ninguna CLI ni se gastan créditos.

## Licencia

MIT
