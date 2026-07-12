# RUNBOOK: project-nudge (Phase 1 — local Hermes cron)

How to deploy `check.py`, register it as a Hermes cron job, and verify it
delivers a real Telegram nudge. Everything below runs on the local Mac
(Phase 1 scope) — ECS deployment is Phase 4.

Repo: https://github.com/Kaleb-Nim/project-nudge

## Prerequisites

Before registering the cron job, both of these must be true:

1. **`NUDGE_GITHUB_TOKEN` is set in `~/.hermes/.env`, chmod 600.**
   - **The variable name MUST be `NUDGE_GITHUB_TOKEN`, never `GITHUB_TOKEN`.**
     Hermes strips its own `GITHUB_TOKEN` from every subprocess it spawns
     (including `--script`/`--no-agent` cron jobs) — it's reserved for
     Hermes' own Skills Hub. A script reading `GITHUB_TOKEN` will silently
     never see a value once it's registered as a cron job, even though it
     works fine when run by hand from a dev shell.
   - Create a fine-grained PAT at `github.com/settings/tokens?type=beta`,
     scoped to only the tracked repo(s), permissions `Contents: Read-only`
     + `Metadata: Read-only`, with an explicit expiration.
   - Add it as a line in `~/.hermes/.env`: `NUDGE_GITHUB_TOKEN=github_pat_...`
   - `chmod 600 ~/.hermes/.env`
2. **Telegram pairing confirmed.** Run
   `hermes send --to telegram "project-nudge pairing smoke test"` and
   confirm the message arrives in your chat. If it doesn't, run
   `hermes gateway setup` / `hermes pairing` first.

## Known deployment quirk: config/state path resolution

`src/check.py` resolves its default config/state paths as
`Path(__file__).resolve().parent.parent` — correct for this repo's
`src/check.py -> repo root` layout, but the deployed copy at
`~/.hermes/scripts/project-nudge/check.py` has no `src/` subdirectory, so
that same computation lands one level too high
(`~/.hermes/scripts/` instead of `~/.hermes/scripts/project-nudge/`).

`check.py` already supports two env var overrides for exactly this case:
`NUDGE_CONFIG_PATH` and `NUDGE_STATE_PATH`. `scripts/deploy-local.sh`
appends both to `~/.hermes/.env` automatically (idempotently — it will
not duplicate or overwrite an existing override), pointing them at
`~/.hermes/scripts/project-nudge/config.json` and
`.../project-nudge/state.json`. You do not need to do anything for this
manually, but if you ever hand-run `check.py` outside the cron path,
remember it needs these two vars set or it will read/write the wrong
files.

## Tracking multiple repos

`config.json`'s `repos` array can hold any number of tracked repos, each
with its own optional `stale_hours` override (falls back to
`default_stale_hours` if omitted). The deployed config currently tracks:

```json
{
  "default_stale_hours": 20,
  "repos": [
    { "owner": "Kaleb-Nim", "repo": "project-nudge", "stale_hours": 20 },
    { "owner": "Kaleb-Nim", "repo": "overlay-notes", "stale_hours": 20 },
    { "owner": "Kaleb-Nim", "repo": "nim-kaleb", "stale_hours": 20 }
  ]
}
```

`check.py` evaluates every repo in the array on each run and emits one
nudge line per stale repo (or none if all are fresh). `creator-analytics`
was requested but no repo with that name (or a close match) exists under
the `Kaleb-Nim` account — add it to `config.json` once the correct repo
name is confirmed; no code change is needed, only a config entry.

## Deploy

From the repo root:

```bash
bash scripts/deploy-local.sh
```

This is safe to re-run: it always refreshes `check.py`, but only creates
`config.json` from the template if one doesn't already exist at the
destination — it will never clobber a hand-edited real config.

Confirms:
- `~/.hermes/scripts/project-nudge/check.py`
- `~/.hermes/scripts/project-nudge/config.json`
- `NUDGE_CONFIG_PATH` / `NUDGE_STATE_PATH` overrides in `~/.hermes/.env`

## Register the cron job

```bash
hermes cron create "every 30m" \
  --name project-nudge \
  --no-agent \
  --script project-nudge/check.py \
  --deliver telegram
```

`--no-agent` means Hermes runs `check.py` on schedule and delivers its
stdout verbatim — no LLM call, no skill. `--script` paths are resolved
relative to `~/.hermes/scripts/`, so `project-nudge/check.py` is correct
(not an absolute path).

## Local test commands

```bash
hermes cron list                 # confirm the job registered; note its job id
hermes cron run <job_id>         # fire it once immediately
hermes cron tick                 # or: run all due jobs once, for local testing
```

**Live verification must go through the cron path** (`hermes cron run` /
`hermes cron tick`), never a bare `python3 ~/.hermes/scripts/project-nudge/check.py`
run from a dev shell. Hermes sanitizes the subprocess environment for
cron jobs (stripping `GITHUB_TOKEN`, but passing through
`NUDGE_GITHUB_TOKEN`) — a bare shell run has your full, unsanitized
`os.environ` available and will not catch an env-var-name mistake.

## Force-a-nudge test recipe

1. Edit `~/.hermes/scripts/project-nudge/config.json` and temporarily set
   `stale_hours` to `0` for the tracked repo (or `default_stale_hours` if
   the repo has no per-repo override).
2. `hermes cron run <job_id>`
3. Confirm a Telegram message arrives naming the repo, quoting its last
   commit subject, and stating hours inactive — and that it rendered
   correctly even if the commit subject contains periods, dashes, or
   brackets (Hermes' Telegram adapter escapes/falls back to plain text on
   its own; `check.py` never hand-escapes MarkdownV2).
4. Restore `stale_hours` back to its real value (`20`) afterward.

To confirm the silent-tick side of the contract, run again with
`stale_hours` back at the real value and confirm **no** Telegram message
is sent (empty stdout = silent, per Hermes' `--no-agent` contract).

To confirm the fail-loud side, temporarily break the config (e.g. point
it at a non-existent repo, or rename `NUDGE_GITHUB_TOKEN` in `.env`) and
run again — confirm a visible Hermes watchdog error alert is delivered,
never silence. Restore afterward.

## Repeated-nudge caveat (Phase 1 has no once-per-day gate)

Phase 1's `check.py` re-evaluates staleness fresh on every tick — it has
**no "already nudged today" suppression**. As long as a tracked repo stays
stale (no new push), every cron tick that fires will emit another nudge
line for it. At the registered `every 30m` schedule with a live gateway,
this means a stale repo re-nudges every 30 minutes indefinitely, not once
a day. The once-per-day / quiet-hours gate (tracked via
`last_nudge_attempted_at` / `last_nudge_date_sgt` already present in
`state.json`, but not yet enforced by `check.py`) is explicit Phase 2
scope — see `.planning/PROJECT.md`'s noise-budget constraint. Until then,
either accept the repeated nudges during local verification (this repo
manually runs `hermes cron run <job_id>` rather than leaving the gateway
running unattended) or keep the schedule coarse and the gateway off
between deliberate test runs.

## Gateway must be running for scheduled fires

`hermes cron create` only registers the job's schedule — it does **not**
start the background process that watches the clock and fires jobs
automatically. `hermes cron list` / `hermes cron status` will show
"⚠ Gateway is not running — jobs won't fire automatically" until you run
`hermes gateway install` (or `sudo hermes gateway install --system` on a
Linux server) and the gateway process is actually up. For manual
verification (this plan's live checks) you don't need the gateway
running at all — `hermes cron run <job_id>` fires a single job
synchronously regardless of gateway state. Only *scheduled, unattended*
`every 30m` fires require the gateway to be installed and running.

## Diagnostics

```bash
hermes cron status     # warns if the gateway isn't running (jobs won't fire)
hermes logs -f         # tail live logs while a job runs
```
