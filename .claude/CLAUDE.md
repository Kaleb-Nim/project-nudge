<!-- GSD:project-start source:PROJECT.md -->

## Project

**Project Nudge**

An accountability agent that watches Kaleb's chosen GitHub projects and sends context-rich Telegram reminders when one goes untouched for ~20–48 hours. It runs as a Hermes Agent cron job on his always-on Alibaba Cloud ECS instance, so nudges arrive reliably regardless of whether his Mac is on. The goal: stop the start-many-finish-none pattern and actually ship the projects he's committed to.

**Core Value:** When a tracked project goes stale, Kaleb gets a timely, context-rich Telegram nudge that makes it easy to resume — detection and delivery must never silently fail.

### Constraints

- **Runtime**: Hermes Agent ("Hermes does everything") — detection, staleness decision, message composition, and Telegram delivery all happen inside a Hermes cron job/skill. No separate always-on service.
- **Infrastructure**: Alibaba ECS instance (2 vCPU / 1 GiB) — modest box; Hermes install must fit in 1 GiB RAM.
- **Tooling preference**: Bun > npm, uv > pip for any helper scripting (Hermes itself is Python).
- **Signal**: GitHub API only for activity detection — works when the Mac is off.
- **Noise budget**: Max one nudge per project per day, quiet hours respected — reminders must stay welcome, not become ignorable spam.

<!-- GSD:project-end -->

<!-- GSD:stack-start source:research/STACK.md -->

## Technology Stack

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Hermes Agent | v0.17.0 (pin: `requires-python = ">=3.11,<3.14"`) | Cron scheduler, Telegram gateway, LLM message composition — the whole runtime | Locked decision; confirmed it genuinely covers all four needs (scheduling, GitHub-signal script hook, LLM composition, Telegram delivery) with zero custom service code |
| Python 3.11 (managed by `uv`, not system python) | 3.11.14 (installer target `PYTHON_VERSION="3.11"`) | Hermes' own interpreter | `install.sh` downloads and pins its own `uv`-managed CPython 3.11 into `$HERMES_HOME` — it does **not** depend on Ubuntu's system Python. On the ECS box (likely Ubuntu 22.04/24.04 with system Python 3.10/3.12) this sidesteps version-mismatch entirely |
| `uv` (Astral) | installer-managed, `HERMES_HOME/bin/uv` | Python + venv management for Hermes itself | Installed automatically by `install.sh`, not a manual choice — but matches the user's own uv > pip preference, so no fight with the installer |
| `python-telegram-bot` | `22.6` (pinned exact in `pyproject.toml`'s `messaging` extra) | Underlying Telegram Bot API client Hermes' gateway uses | Confirmed via `pyproject.toml`; this is what actually talks to Telegram — you never touch it directly, only its Hermes wrapper |
| systemd (Linux boot service) | Ubuntu default | Keeps `hermes gateway run` alive across reboots on the ECS box | `hermes gateway install --system` generates the unit itself (`Restart=always`, `RestartSec=5`, `WantedBy=multi-user.target`) — inspected the exact template in `hermes_cli/gateway.py`; this is the only viable "always-on" mechanism for a headless VPS (no launchd there) |
| GitHub REST API v3 (`api.github.com`) | current (no versioning header needed for this use case) | Activity/staleness signal | `GET /repos/{owner}/{repo}` returning `pushed_at` is the cheapest correct signal — see Architecture note below |

### Supporting Libraries (for the cron job's helper script only)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `requests` (Python, via `uv run --with requests` or a tiny inline script) OR plain `curl` | latest | Call the GitHub REST API from the cron script | Use `curl` if the script is trivial (one repo, one endpoint) — zero extra dependency, works even if `uv` isn't warmed up. Use a `uv`-managed one-off Python script (`--script`) if you need to loop over multiple tracked repos and do date-math (SGT quiet hours, 20h threshold) — much less brittle than bash date arithmetic |
| `jq` | any recent (Ubuntu apt) | Parse GitHub API JSON from a bash script | Only if you go the `curl` + bash route instead of Python |
| Nothing beyond stdlib `json`, `datetime`, `zoneinfo` | Python 3.11 stdlib | State read/write, SGT time math, ISO 8601 parsing | `zoneinfo` (stdlib since 3.9) covers Asia/Singapore correctly without `pytz` |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| `hermes cron create --script <path> --deliver telegram --workdir <dir>` | Registers the scheduled job | Default (agent) mode: script stdout is injected into the agent's prompt each run, and the LLM composes the nudge from it — this is exactly the "context-rich, LLM-written nudge" requirement, for free |
| `hermes cron tick` | Manually fire all due jobs once, synchronously, for local testing | Use this to iterate on the script/prompt without waiting for the real schedule |
| `hermes send --to telegram "..."` | Fire-and-forget message delivery from any shell script, no LLM/gateway loop needed | Useful for a smoke-test ("is Telegram wired up") independent of cron, and as an escape hatch for `--no-agent` no-LLM jobs |
| `hermes pairing` / `hermes gateway setup` | One-time Telegram bot ↔ chat authorization | Do this once interactively before scripting anything |
| `hermes doctor`, `hermes gateway status`, `hermes cron status`, `hermes logs -f` | Diagnostics on the ECS box | `hermes cron status` explicitly warns "Gateway is not running — cron jobs will NOT fire" if the systemd service isn't up — check this after every deploy |

## Installation

# On the Alibaba ECS box (Ubuntu). Do NOT use --include-desktop (Electron/TUI —

# irrelevant on a headless box and adds ~1GB via node_modules) and skip the

# browser toolchain (Playwright) since this project never automates a browser.

# Configure credentials (bot token, GitHub token, allowed Telegram user id)

#   TELEGRAM_BOT_TOKEN=<from @BotFather>

#   TELEGRAM_ALLOWED_USERS=<Kaleb's numeric Telegram user id>

#   TELEGRAM_HOME_CHANNEL=<Kaleb's chat id, set after pairing>

#   NUDGE_GITHUB_TOKEN=<fine-grained PAT, see below — do NOT reuse Hermes' own

#     GITHUB_TOKEN var, which Hermes reserves for its Skills Hub search/install>

# One-time interactive pairing + telegram wiring

# Install as a boot-time system service (survives reboot, auto-restarts)

# Register the cron job (example — 30 min tick, agent composes the nudge)

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| `hermes cron create --script ... ` (script output → LLM prompt, default agent mode) | `--no-agent` (script IS the job, stdout delivered verbatim, no LLM) | Only if you decide LLM-composed "suggested next step" isn't worth the extra latency/cost — but that's a named requirement (context-rich nudges), so default agent mode is correct here |
| `GET /repos/{owner}/{repo}` → `pushed_at` for staleness | `GET /repos/{owner}/{repo}/commits` (list) or `GET /users/{user}/events` | `commits` costs more (needs a `since`/branch param, paginates); `/events` only surfaces **public** events unless you're polling your *own* authenticated feed, is capped to the last ~300 events/90 days, and is noisier (includes non-push events). `pushed_at` is one field, one call, and is exactly "last time anything was pushed" — the precise "touched" signal the PROJECT.md requirement wants |
| Fine-grained GitHub PAT, scoped per-repo, `Contents: Read-only` + `Metadata: Read-only` | Classic PAT with `repo` scope | Classic `repo` scope grants read+write across *all* private repos on the account — far broader than needed for a read-only staleness poll of a handful of named repos. Fine-grained, repo-scoped, read-only is the correct least-privilege choice for a token that will live in `.env` on a cloud VPS |
| systemd `--system` service (`sudo hermes gateway install --system`) | `hermes gateway run` in a `screen`/`tmux`/`nohup` foreground session, or `--user` (per-user, not boot-time) service | Never for this project — an ECS box will reboot (maintenance, OOM, provider action) and a bare foreground process or user-lingering session won't survive that reliably. `--system` is the only option that's boot-time by default with `Restart=always` |
| Long polling (Telegram default) | Webhook mode (`TELEGRAM_WEBHOOK_URL` + `TELEGRAM_WEBHOOK_PORT=8443`) | Only if you later want inbound interactive bot commands and want to avoid an open outbound long-poll connection. Out of scope per PROJECT.md ("no interactive Telegram bot commands in v1") — long polling needs zero inbound firewall rules, which is simpler and more secure on a public-IP ECS box |
| Built-in in-process cron ticker (`cron.provider` unset) | Chronos hosted/managed cron (`cron.provider: chronos`, scale-to-zero via Nous Portal) | Chronos requires a Nous Portal login and a publicly-reachable `agent_callback_url` for NAS to relay fires to — it's designed for hosted/serverless Hermes deployments that scale to zero. This is a **self-hosted, always-on** ECS box (the whole point of the deployment), so the built-in ticker is correct and Chronos would add an unnecessary external dependency (NAS/Portal availability becomes a single point of failure for every nudge) |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| A standalone Bun/TypeScript service polling GitHub + calling Telegram Bot API directly | Explicitly superseded by the "Hermes does everything" decision in PROJECT.md; duplicates scheduling, delivery, and LLM plumbing Hermes already has | `hermes cron` + `--deliver telegram` |
| `hermes send` as the **only** delivery mechanism for the nudge itself | It bypasses the LLM entirely ("no LLM, no agent loop") — you'd lose the "LLM-written suggested next step" requirement | `hermes cron create` in default (agent) mode; reserve `hermes send` for smoke tests / `--no-agent` watchdog-style jobs only |
| `hermes gateway run` left in a bare foreground shell / `nohup` on the ECS box | No boot-time restart, no crash supervision beyond your terminal session; will silently stop nudging after any reboot or SSH disconnect if not properly daemonized | `sudo hermes gateway install --system` |
| `--include-desktop` / installing the Electron desktop app or the TUI's Node toolchain on the ECS box | Adds ~1GB of `node_modules` (Electron packaging + TUI build) for a UI that will never be opened on a headless server; wastes disk and install time on a 1 GiB RAM box where every MB matters | Default CLI-only install (`INCLUDE_DESKTOP=false` is already the installer default — just don't opt in) |
| A classic PAT with the broad `repo` scope, or embedding the token in the tracked-repos config file | Overly broad blast radius if the ECS box or repo is ever compromised; classic PATs also don't expire by default unless you set that manually | Fine-grained PAT, repo-scoped to only the tracked repos, `Contents: Read-only`, with an explicit expiration date, stored only in `~/.hermes/.env` (0600 perms) |
| Polling `GET /users/Kaleb-Nim/events` for private-repo activity | Public events endpoint does not reliably include private-repo push events even when authenticated as the token owner in all cases, is rate-limited more aggressively for caching (Etag 60s), and mixes in noise (stars, forks, issue comments) that complicates "last push" detection | `GET /repos/{owner}/{repo}` → `pushed_at`, one call per tracked repo |
| Assuming GitHub Actions / webhooks are available for the trigger | PROJECT.md requires detection to work "regardless of whether his Mac is on" and to run from the always-on ECS box, not from GitHub's infra; a webhook receiver would also need a public HTTPS endpoint with signature verification — unnecessary complexity for a polling-tolerant use case (20-48h thresholds, not real-time) | Simple polling on a `hermes cron` schedule (e.g. every 30–60 min) is more than sufficient given the multi-hour staleness thresholds |

## Stack Patterns by Variant

- `hermes cron create "every 30m" --script ~/.hermes/scripts/github_nudge_check.py --deliver telegram`
- The script's stdout (JSON: per-tracked-repo `pushed_at`, hours-since, last commit message, "already nudged today" flag) is injected into the agent's prompt each tick.
- The cron prompt/skill instructs the agent: only compose+send a Telegram message when a repo crosses the threshold AND the quiet-hours/once-per-day gate (computed by the script, not re-derived by the LLM) says it's OK — keep the *decision* deterministic in the script, and let the LLM own only *message composition* (last commit context → suggested next step). This avoids LLM non-determinism breaking the "never double-fire" requirement.
- `hermes cron create "every 30m" --script ~/.hermes/scripts/github_nudge_check.py --no-agent --deliver telegram`
- Script itself must format the final message text (no "suggested next step" from an LLM) — conflicts with the "context-rich... LLM-written suggested next step" requirement, so only use this as a temporary v0 smoke test before wiring the agent-mode job.
- Hermes' own `cron` job store (`~/.hermes/cron/`) only tracks *schedule* metadata (next run, lock files, heartbeat) — it has no notion of your app-level "last activity seen / last nudge sent per repo."
- Persist that yourself: a small JSON (or SQLite, given `uv`'s stdlib `sqlite3` needs no dependency) file such as `~/.hermes/scripts/state/nudge_state.json`, read+written by the script every tick. This is what makes "reminders survive restarts and never double-fire" actually true — it's file-based, not in-memory, so a gateway restart (systemd `Restart=always` after an OOM kill, a reboot, etc.) loses nothing.

## Version Compatibility

| Package A | Compatible With | Notes |
|-----------|-----------------|-------|
| Hermes Agent v0.17.0 | Python `>=3.11,<3.14` (installer pins 3.11.14 via managed `uv`) | Confirmed in `pyproject.toml`; do not force a different interpreter via `HERMES_PYTHON` unless you've verified 3.12+ compat yourself — the installer's own default is 3.11 |
| `python-telegram-bot==22.6` | aiohttp `3.13.4` (pinned in the same `messaging` extra) | Both pinned exactly in `pyproject.toml` — don't hand-install a different `python-telegram-bot` version alongside Hermes; let the installer manage its own venv |
| systemd unit generated by `hermes gateway install --system` | Ubuntu 22.04+ / any systemd-based distro | No `MemoryMax=` is set in the generated unit by default (inspected the template) — given the 1 GiB RAM ceiling, manually add `MemoryMax=700M` (and consider a small swap file, e.g. 1 GiB, via `fallocate`/`mkswap`) as a safety net so an unexpected spike gets OOM-killed-and-restarted (`Restart=always` already handles that) rather than taking down the whole box |
| GitHub REST API | No API version header required for `repos`/`commits` endpoints used here | If you later add other endpoints, GitHub recommends sending `X-GitHub-Api-Version: 2022-11-28` for forward compatibility — cheap to add now to avoid surprise behavior changes later |

## Measured Resource Footprint (directly measured on this machine, HIGH confidence)

- `hermes gateway run` (no Telegram/messaging platform yet configured) idles at **~163 MB RSS** (measured: `ps -o rss` = 162832 KB) — this is the Python process baseline the ECS box needs to sustain continuously.
- Full `~/.hermes` install directory is ~2.3 GB on disk, but the bulk is disk-only and irrelevant to *runtime RAM*: `hermes-agent/node_modules` (~1.0 GB, TUI/Electron — skip via default `INCLUDE_DESKTOP=false`), `.git` (~60 MB), `venv` (~260 MB), `tests/` (~27 MB, not needed on a deploy target — can be excluded from an rsync/scp-based deploy if disk is tight).
- On a 1 GiB RAM ECS instance, a ~163 MB idle gateway plus periodic short-lived LLM API calls (network I/O bound, not local inference — no local model weights loaded) leaves comfortable headroom, provided you don't also run heavy unrelated services on the same box. Recommend: add the `MemoryMax=` systemd guard above and a small swap file purely as a safety margin, not because steady-state usage is expected to approach 1 GiB.

## Sources

- Direct inspection (HIGH confidence — primary/ground-truth): `hermes --version`, `hermes --help`, `hermes cron/gateway/pairing/send/skills --help`, `~/.hermes/config.yaml` (comments + `platform_toolsets`/`cron.chronos.*` sections), `~/.hermes/hermes-agent/.env.example` (Telegram/GitHub env var names), `~/.hermes/hermes-agent/pyproject.toml` (Python/package version pins), `~/.hermes/hermes-agent/scripts/install.sh` (install flags, `uv`/Python provisioning, node_modules triggers), `~/.hermes/hermes-agent/hermes_cli/gateway.py` (systemd unit template), `~/.hermes/hermes-agent/docs/chronos-managed-cron-contract.md` (cron provider architecture), live measurement of `hermes gateway run` RSS via `ps`.
- WebSearch, verified/cross-checked against known-stable GitHub docs facts (MEDIUM confidence): GitHub REST API rate limits — [Rate limits for the REST API](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) (5,000 requests/hour for authenticated personal-token requests, shared across auth methods for the same user).

<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->

## Conventions

Conventions not yet established. Will populate as patterns emerge during development.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->

## Architecture

Architecture not yet mapped. Follow existing patterns found in the codebase.
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->

## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, `.github/skills/`, or `.codex/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->

## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:

- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->

<!-- GSD:profile-start -->

## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->
