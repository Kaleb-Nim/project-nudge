# Phase 1: End-to-End Nudge - Research

**Researched:** 2026-07-08
**Domain:** Deterministic GitHub-staleness poller wired to a `hermes cron` job with Telegram delivery (no LLM yet)
**Confidence:** HIGH

## Summary

Phase 1 builds the thinnest possible end-to-end slice: a single stdlib-only Python script (`check.py`) polls one or more tracked GitHub repos via the REST API, decides staleness, writes state atomically, and formats a deterministic nudge message — all without any LLM involvement. This maps directly onto Hermes Agent's **`--no-agent` cron mode**, not the LLM-composition mode the project-level research initially favored as the long-run default. That project-level default is still correct for the *product* overall (Phase 3 adds it), but it is explicitly out of scope for Phase 1 per the roadmap ("Phase 1: ... deterministic, no LLM yet", requirements TRCK-01..03/STAT-01..02/NUDG-01/DLVR-01 — notably NUDG-02 "LLM-written suggested next step" is deferred to Phase 3). This research confirms `--no-agent` mode's exact contract via direct inspection of `~/.hermes/hermes-agent/cron/scheduler.py`: script stdout (trimmed) is delivered verbatim when non-empty, empty stdout is a silent tick, and a non-zero exit code/timeout is delivered as a visible error alert — which is precisely the "must never silently fail" guarantee this phase needs, for free.

Two findings materially change how Plan 01-01 must be built, both confirmed via direct source inspection (not assumed): (1) Hermes strips its own `GITHUB_TOKEN` env var from every subprocess it spawns — including cron scripts — because that variable is registered with `category: "tool"` in Hermes' env-var blocklist (it's reserved for Hermes' own Skills Hub, not for this project); the tracked-repo PAT **must** be stored under a different variable name (e.g. `NUDGE_GITHUB_TOKEN`) or it will silently never reach `check.py`. (2) Hermes' Telegram adapter already runs all outgoing message text through a `format_message()` step that auto-converts/escapes MarkdownV2 special characters and falls back to plain text on a parse failure — this substantially de-risks (but does not eliminate) the project-level Pitfall 5 concern about raw commit messages breaking delivery; Phase 1 still shouldn't hand-construct MarkdownV2 markup itself, but does not need a custom escape function to be safe from `400: can't parse entities`.

**Primary recommendation:** Build `check.py` as a single stdlib-only Python 3.11 script under `~/.hermes/scripts/project-nudge/`, register it with `hermes cron create <schedule> --no-agent --script project-nudge/check.py --deliver telegram`, and let the script's own stdout (or non-zero exit) be the entire message contract with Hermes — no skill, no prompt, no `--workdir` needed for this phase.

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| TRCK-01 | Manual tracked-repo config list (owner/repo, optional per-repo threshold) | `config.json` schema pattern (Architecture Patterns); stdlib `json` load, no library needed |
| TRCK-02 | Detect last activity via GitHub API `pushed_at`, authenticated fine-grained PAT, private-repo support | Verified two-call GitHub REST pattern (Code Examples); confirmed `Authorization: Bearer <token>` header and `X-GitHub-Api-Version: 2022-11-28` |
| TRCK-03 | Flag stale when inactivity exceeds threshold (~20h default) | Deterministic hours-inactive math (Code Examples); no external state needed beyond `state.json` |
| STAT-01 | Atomic JSON state write by the deterministic script, never LLM-curated | Confirmed Hermes' own atomic-write convention (`os.replace`) applies; Anti-Pattern 2 (do not use Hermes `memory:`) still holds |
| STAT-02 | State survives restarts, no double-fire / no forgotten nudge | Atomic write-then-rename + explicit schema validation on read (Common Pitfalls) |
| NUDG-01 | Nudge includes repo name, last commit message, hours inactive | Deterministic string built entirely inside `check.py` — no LLM call in Phase 1 (confirmed by roadmap scope + `--no-agent` mode) |
| DLVR-01 | Delivered via Hermes Telegram gateway (`TELEGRAM_HOME_CHANNEL` as cron target) | `--deliver telegram` on the `--no-agent` job; confirmed via `hermes cron create --help` and `cron-script-only.md` |

## Architectural Responsibility Map

This project has no browser/frontend/database tiers — it is a single-box, cron-triggered script system. Tiers below are the domain-appropriate equivalent.

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|-----------------|-----------|
| Tracked-repo config parsing | Script Runtime (`check.py`) | — | Local file I/O owned entirely by the script; Hermes has no notion of "tracked repos" |
| GitHub activity detection (`pushed_at` + commit) | Script Runtime (`check.py`) | External Service (GitHub REST API) | Script owns the HTTP calls and JSON parsing; GitHub is the source of truth for "touched" |
| Staleness threshold decision | Script Runtime (`check.py`) | — | Must be deterministic per Core Value ("must never silently fail"); no LLM judgment in this phase |
| State persistence (`state.json`, atomic write) | Script Runtime (`check.py`) | Local Filesystem | Script is the sole writer; state must survive process/box restarts (STAT-02) |
| Deterministic nudge message text (Phase 1 only) | Script Runtime (`check.py`) | — | NUDG-02 (LLM next-step) is explicitly Phase 3 scope; Phase 1's message is a plain f-string built by the script |
| Cron scheduling / tick cadence | Hermes Cron Scheduler | — | Hermes' in-process ticker owns *when*; the script has no self-scheduling logic |
| Script execution + error escalation | Hermes Cron Scheduler | Script Runtime (exit code) | Scheduler runs the script, captures stdout, and auto-delivers an error alert on non-zero exit/timeout — script only needs to exit non-zero with a useful message |
| Telegram message delivery | Hermes Gateway / Delivery Router | — | `--deliver telegram` on the cron job; script never touches a bot token or the Telegram API directly |
| MarkdownV2 escaping of message text | Hermes Gateway (`format_message()`) | Script Runtime (avoid hand-rolled markup) | Hermes' Telegram adapter escapes special chars automatically; script should emit plain descriptive text, not attempt its own MarkdownV2 syntax |

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|---------------|
| Hermes Agent | v0.17.0 (installed, `2026.6.19`, upstream `190e1ffa`) | Cron scheduler + Telegram delivery for this phase | Locked project decision; confirmed installed and reachable via `hermes --version` on this machine `[VERIFIED: local install]` |
| Python | 3.11.14 (Hermes' own `uv`-managed interpreter) | Runtime for `check.py` | Matches Hermes' own pinned interpreter (`requires-python = ">=3.11,<3.14"`); no separate venv needed since the script runs stdlib-only under Hermes' interpreter `[VERIFIED: pyproject.toml, hermes --version]` |
| GitHub REST API v3 | current, `X-GitHub-Api-Version: 2022-11-28` | Activity/staleness + commit-message signal | Two calls per repo: `GET /repos/{owner}/{repo}` (default_branch, pushed_at) + `GET /repos/{owner}/{repo}/commits/{default_branch}` (commit message, author date, sha) `[CITED: docs.github.com/en/rest/commits/commits]` |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `urllib.request` (stdlib) | Python 3.11 stdlib | GitHub API HTTP calls | Default choice — zero install, no venv needed, matches the "stdlib only" constraint that keeps the 1 GiB box's cron tick dependency-free |
| `json` (stdlib) | Python 3.11 stdlib | Config/state read-write, API response parsing | No alternative needed for this data volume (a handful of repos) |
| `zoneinfo` (stdlib, since 3.9) | Python 3.11 stdlib | SGT-aware timestamps for `last_nudge_date_sgt` field in state (used by Phase 2, but the field should be written starting Phase 1 so the schema doesn't need a migration) | Covers `Asia/Singapore` correctly with no DST edge cases; no `pytz` needed |
| `os.replace` / `tempfile` (stdlib) | Python 3.11 stdlib | Atomic write-then-rename for `state.json` | Required by STAT-01/STAT-02; matches Hermes' own internal atomic-write convention for `jobs.json` |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Two REST calls per repo (`GET /repos/{o}/{r}` + `GET /repos/{o}/{r}/commits/{branch}`) | GraphQL single query per repo, or REST `commits?per_page=1` on an assumed branch name | GraphQL cuts round-trips but adds complexity (schema, auth header differs) for a 1-2 repo v1; assuming a branch name (`main`) risks Pitfall 3 (`default_branch` may be `master` or renamed) — the two-call REST approach is the simplest correct option for Phase 1's repo count |
| `hermes cron create --no-agent` (script stdout IS the message) | `hermes cron create` default agent mode (script stdout → LLM prompt → LLM composes) | Agent mode is the project's long-run architecture (Phase 3), but NUDG-02 (LLM next-step) is explicitly out of scope for Phase 1 per the roadmap — using agent mode now would require a placeholder skill and adds non-determinism risk (Pitfall 1) for zero Phase-1 benefit |
| `urllib.request` | `requests` via `uv run --with requests` | `requests` is nicer ergonomically but adds a dependency-resolution step to every cron tick on a 1 GiB box; unnecessary for 1-2 simple authenticated GET calls |

**Installation:**
No package installation required — `check.py` uses only Python 3.11 standard library modules (`urllib.request`, `json`, `datetime`, `zoneinfo`, `pathlib`, `os`, `tempfile`, `sys`). This is a deliberate simplification, not an oversight: it means Phase 1 has no `pip`/`uv add` step and no external dependency to keep patched.

**Version verification:** N/A — no external packages to check on a registry. Hermes Agent version verified via direct inspection: `hermes --version` → `Hermes Agent v0.17.0 (2026.6.19) · upstream 190e1ffa`, Python `3.11.14` `[VERIFIED: local install, 2026-07-08]`.

## Package Legitimacy Audit

**Not applicable to this phase.** `check.py` requires zero third-party packages (Python stdlib only, as documented in Standard Stack above). No `npm install` / `pip install` / `cargo add` step exists in this phase's plans, so there is nothing to run through the Package Legitimacy Gate. If a later phase introduces a dependency (e.g., a testing framework), that phase's research must run the gate at that time.

**Packages removed due to [SLOP] verdict:** none (no packages evaluated — none required)
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│  hermes cron scheduler (in-process ticker, local Mac for Phase 1)   │
│                                                                       │
│   tick fires (schedule e.g. "every 30m")                            │
│        │                                                             │
│        ▼                                                             │
│   spawn subprocess: python3 check.py                                 │
│   (env sanitized — Hermes' own GITHUB_TOKEN/messaging vars stripped; │
│    NUDGE_GITHUB_TOKEN passes through untouched)                      │
│        │                                                             │
│        ▼                                                             │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │ check.py (Phase 1 — fully deterministic, no LLM)               │  │
│  │                                                                  │  │
│  │  1. load config.json  → tracked repos, stale_hours override    │  │
│  │  2. load state.json   → last_seen_sha, last_activity_at        │  │
│  │  3. for each repo:                                              │  │
│  │       GET /repos/{o}/{r}            → default_branch, pushed_at│  │
│  │       GET /repos/{o}/{r}/commits/{default_branch}               │  │
│  │                                       → commit.message, sha     │  │
│  │  4. compute hours_inactive = now - commit.author.date           │  │
│  │  5. write state.json atomically (tmp file + os.replace)         │  │
│  │  6. if hours_inactive >= threshold:                              │  │
│  │        print(f"{repo}: stale {hours}h — last commit: {msg}")    │  │
│  │     else: print nothing for that repo                           │  │
│  └───────────────────────────────────────────┬─────────────────────┘  │
│                                                │ stdout                │
│        ┌───────────────────────────────────────┴──────────────┐       │
│        │ non-empty stdout           empty stdout / non-zero exit│      │
│        ▼                                          ▼             │      │
│  deliver stdout verbatim              non-zero → error alert    │      │
│  to Telegram (deliver=telegram)       delivered instead;        │      │
│                                        empty → silent, no send   │      │
│        │                                                        │      │
│        ▼                                                        │      │
│  Hermes Telegram adapter: format_message() auto-escapes         │      │
│  MarkdownV2 special chars, falls back to plain text on parse    │      │
│  failure, sends via bot-token REST call (no running gateway     │      │
│  process required for this send path)                           │      │
└─────────────────────────────────────────────────────────────────────┘
                    │
                    ▼
         Kaleb's Telegram chat (TELEGRAM_HOME_CHANNEL)
```

### Recommended Project Structure

```
~/.hermes/scripts/project-nudge/
├── check.py           # Stage 1+2 (Phase 1): deterministic gate + message text, stdlib only
├── config.json        # tracked repos: [{"owner": "...", "repo": "...", "stale_hours": 20}]
└── state.json          # {"owner/repo": {"last_seen_sha", "last_activity_at", ...}} — git-ignored, machine state

project-nudge/ (this git repo)
├── src/check.py                  # source-of-truth copy, synced/copied to ~/.hermes/scripts/project-nudge/
├── config/config.example.json    # template with placeholder repo, committed
└── .planning/                    # GSD artifacts, not deployed
```

Rationale: Hermes' own `_run_job_script()` validates that `--script` resolves *inside* `HERMES_HOME/scripts/` — subdirectories are permitted (validated via `path.relative_to(scripts_dir_resolved)`), so `project-nudge/check.py` is a legal `--script` value. Register with `--script project-nudge/check.py` (relative to `~/.hermes/scripts/`).

### Pattern 1: `--no-agent` cron mode as the entire Phase 1 delivery mechanism

**What:** Register the job with `--no-agent`. Hermes runs `check.py` on schedule; its stdout (if non-empty) is delivered verbatim to the `--deliver` target. No skill, no prompt, no LLM call — confirmed via direct inspection of `cron/scheduler.py`'s no-agent short-circuit block (lines ~1997-2080).

**When to use:** Exactly Phase 1's scope — "message content requires zero reasoning" (the message is a plain string the script already knows how to build).

**Exact contract (verified from source):**
| Script behavior | Result |
|---|---|
| Exit 0, non-empty stdout | stdout delivered verbatim as the Telegram message |
| Exit 0, empty stdout | Silent tick — no delivery, `success=True` |
| Exit 0, stdout's last line is `{"wakeAgent": false}` | Treated as silent (same as empty stdout) — not needed for Phase 1 but available if useful |
| Non-zero exit code / timeout (default 120s) | Delivered as a visible error alert (`⚠ Cron watchdog '<job_name>' script failed\n\n<output>`), `success=False` |

```python
# check.py entry point (Phase 1 sketch)
import sys, json
from pathlib import Path

def main() -> int:
    try:
        cfg = load_config()
        state = load_state()
        lines = []
        for repo_cfg in cfg["repos"]:
            info = fetch_repo_activity(repo_cfg)          # GitHub API, 2 calls
            update_state(state, repo_cfg, info)             # last_seen_sha/last_activity_at always updated
            hours = hours_inactive(info["commit_date"])
            threshold = repo_cfg.get("stale_hours", cfg["default_stale_hours"])
            if hours >= threshold:
                lines.append(format_nudge(repo_cfg, info, hours))
        save_state_atomic(state)                            # tmp + os.replace, always runs
        if lines:
            print("\n\n".join(lines))                       # non-empty stdout -> delivered
        return 0                                              # empty stdout -> silent tick
    except Exception as exc:
        print(f"check.py failed: {exc}", file=sys.stderr)
        print(f"check.py failed: {exc}")                     # stdout too, so it's the alert body
        return 1                                              # non-zero -> Hermes delivers error alert

if __name__ == "__main__":
    sys.exit(main())
```

### Pattern 2: GitHub activity fetch — two-call, `default_branch`-explicit

**What:** Never assume the default branch is `main`. Fetch the repo object first to get `default_branch` (and `pushed_at` as a cheap secondary signal), then fetch the actual HEAD commit of that branch for its message.

```python
# Source: docs.github.com/en/rest/commits/commits (GET a commit), verified 2026-07-08
import json, urllib.request

API_VERSION = "2022-11-28"

def _get(url: str, token: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "project-nudge/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())

def fetch_repo_activity(owner: str, repo: str, token: str) -> dict:
    repo_obj = _get(f"https://api.github.com/repos/{owner}/{repo}", token)
    branch = repo_obj["default_branch"]
    commit_obj = _get(
        f"https://api.github.com/repos/{owner}/{repo}/commits/{branch}", token
    )
    return {
        "sha": commit_obj["sha"],
        "message": commit_obj["commit"]["message"].splitlines()[0],  # first line only
        "commit_date": commit_obj["commit"]["author"]["date"],        # ISO 8601 UTC
        "pushed_at": repo_obj["pushed_at"],
        "default_branch": branch,
    }
```

### Pattern 3: Atomic state write (write-tmp, then rename)

**What:** Never overwrite `state.json` in place. Matches Hermes' own internal convention for `jobs.json`.

```python
# Source: pattern confirmed against Hermes' own atomic-write convention
# (cron/jobs.py) — same technique, applied to app-level state.
import json, os, tempfile
from pathlib import Path

def save_state_atomic(state: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=path.parent, prefix=".state-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(state, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)   # atomic on POSIX; survives a mid-write kill
    except BaseException:
        Path(tmp_path).unlink(missing_ok=True)
        raise
```

### Anti-Patterns to Avoid

- **Reusing Hermes' `GITHUB_TOKEN` env var for this project's PAT:** `[VERIFIED: tools/environments/local.py, hermes_cli/config.py]` `GITHUB_TOKEN` is registered with `category: "tool"` in Hermes' `OPTIONAL_ENV_VARS`, which places it in `_HERMES_PROVIDER_ENV_BLOCKLIST` — every subprocess Hermes spawns (including `--script`/`--no-agent` cron scripts) has this variable stripped via `_sanitize_subprocess_env()`. `check.py` reading `os.environ["GITHUB_TOKEN"]` will get a `KeyError` in production even though it works fine when you test the script manually from your own shell (where the strip doesn't apply). Use a distinctly-named var, e.g. `NUDGE_GITHUB_TOKEN`, set in `~/.hermes/.env`.
- **Hand-building MarkdownV2 syntax in the deterministic message string:** Hermes' Telegram adapter already runs outbound text through `format_message()`, which escapes special characters and converts basic markdown constructs, with an automatic plain-text retry on `can't parse entities`. Adding your own `\.`/`\-` escaping on top of this is redundant and risks double-escaping. Emit plain, unformatted text from `check.py`; let Hermes' adapter handle Telegram-specific formatting.
- **Testing `check.py` only via direct `python3 check.py` from a dev shell:** This will NOT catch the env-var stripping issue above (your shell's full `os.environ` is available when run manually) — always also test via `hermes cron run <job_id>` or `hermes cron tick`, which exercises the actual sanitized subprocess environment.
- **Assuming `pushed_at` alone is sufficient:** it does not include the commit message needed for NUDG-01. A second call to the commits endpoint is required regardless of which field ultimately drives the staleness decision.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|--------------|-----|
| Cron scheduling / job persistence | A custom scheduler loop, `crontab` entry, or `while True: sleep()` daemon | `hermes cron create --no-agent --script ... --deliver telegram` | Hermes already owns tick cadence, job persistence (`~/.hermes/cron/`), lock files, and failure-alert delivery — building any of this yourself duplicates infrastructure the "Hermes does everything" decision explicitly rejects |
| Telegram Bot API client / markdown escaping | A `python-telegram-bot` call or raw `sendMessage` HTTP request from `check.py` | `--deliver telegram` on the cron job | Hermes' gateway already holds the bot token, handles `parse_mode`/escaping, and retries on parse failure; the script should never touch Telegram credentials directly |
| Error/failure alerting on script crash | A `try/except` wrapper that itself calls `hermes send` on failure | Rely on non-zero exit code — Hermes' scheduler auto-delivers a `⚠ Cron watchdog '<name>' script failed` alert | This is built into the no-agent contract (verified in scheduler source); reimplementing it risks a bug in the alerting path itself going unnoticed |
| Atomic file writes | Any manual "write then check if partial" recovery logic | `tempfile.mkstemp` + `os.replace` | `os.replace` is guaranteed atomic on POSIX; this is the same technique Hermes' own `jobs.json` writer already uses — no need to invent a different scheme |

**Key insight:** Every piece of "plumbing" this phase might be tempted to build (scheduling, Telegram delivery, error alerting, credential management) is already solved by Hermes Agent — the only genuinely new code is the GitHub polling + staleness decision + state persistence + message text, which is what `check.py` should be scoped to.

## Common Pitfalls

### Pitfall 1: `GITHUB_TOKEN` silently missing inside the cron subprocess

**What goes wrong:** `check.py` reads `os.environ["GITHUB_TOKEN"]`, works fine under `python3 check.py` in a dev shell, then raises `KeyError` (or, worse, silently falls back to unauthenticated GitHub calls if the code has a lenient `.get()` with no explicit failure path) once registered as a Hermes cron job.
**Why it happens:** Hermes strips its own `GITHUB_TOKEN` (used internally for Skills Hub) from every subprocess environment via `_sanitize_subprocess_env()` — this is a deliberate security boundary, not a bug, but it's invisible unless you read the scheduler source or hit it in production.
**How to avoid:** Store the tracked-repo PAT under `NUDGE_GITHUB_TOKEN` (or similarly project-scoped name) in `~/.hermes/.env`; have `check.py` fail loudly (non-zero exit, clear message) if that specific var is unset, rather than silently falling back to unauthenticated requests (which would break private-repo access and hit a much lower unauthenticated rate limit).
**Warning signs:** Script works when run manually, fails/returns 401s only when triggered by `hermes cron run`/`hermes cron tick`.

### Pitfall 2: Assuming `default_branch` is `main`

**What goes wrong:** A repo with default branch `master` or a renamed branch silently gets checked against the wrong branch, producing wrong "last activity" data.
**Why it happens:** It's tempting to hardcode `main` since that's the common modern default.
**How to avoid:** Always fetch `GET /repos/{owner}/{repo}` first and use its `default_branch` field for the second (commits) call. See Code Examples, Pattern 2.
**Warning signs:** A repo you know is active shows as stale, or vice versa.

### Pitfall 3: Cron script timeout on slow/many-repo config

**What goes wrong:** Hermes' default script timeout is 120 seconds `[VERIFIED: cron/scheduler.py, _DEFAULT_SCRIPT_TIMEOUT = 120]`. With `urllib.request`'s default (unbounded) socket timeout, a hung GitHub API call could stall the whole tick past that window, producing a timeout error alert instead of a clean run.
**Why it happens:** `urllib.request.urlopen()` without an explicit `timeout=` argument can hang indefinitely on a network stall.
**How to avoid:** Always pass `timeout=15` (or similar) to every `urlopen()` call, and keep the tracked-repo count small enough (Phase 1 targets 1-2 repos) that even worst-case sequential calls fit comfortably under 120s.
**Warning signs:** Cron job shows `script failed` with a generic timeout message rather than a GitHub-specific error.

### Pitfall 4: State schema drift breaking Phase 2/3 without a migration

**What goes wrong:** Phase 1's `state.json` schema, if built without the fields Phase 2 (dedup, SGT date) and Phase 3 (LLM context) will need, forces an awkward migration later.
**Why it happens:** Natural to build only what Phase 1's success criteria strictly require.
**How to avoid:** Write the fuller schema now (`last_seen_sha`, `last_activity_at`, `last_nudge_attempted_at: null`, `last_nudge_date_sgt: null`) even though Phase 1 only reads/writes a subset — cheap to do now, expensive to retrofit. This is already the schema documented in project-level `ARCHITECTURE.md`.
**Warning signs:** Phase 2 planning discovers `state.json` needs a backward-incompatible shape change.

### Pitfall 5: MarkdownV2 delivery failure is mitigated but not eliminated

**What goes wrong:** Even with Hermes' `format_message()` auto-escape + plain-text fallback, a pathological commit message (e.g., one containing literal Telegram-reserved sequences inside what Hermes' parser treats as a "protected region," like an unbalanced backtick) could still in principle trip an edge case.
**Why it happens:** Auto-escaping systems are best-effort; they reduce but don't formally guarantee zero parse failures across all possible input.
**How to avoid:** Still worth a smoke test in Plan 01-03: manually trigger a nudge for a repo whose latest commit message contains periods, dashes, brackets, and confirm delivery succeeds. Don't add custom escaping — that's Hermes' job — but do verify it in practice for at least one real message before calling the phase done.
**Warning signs:** A specific repo "never nudges" while others do.

## Code Examples

### Full staleness decision (stdlib only)

```python
# Source: pattern derived from GitHub REST API docs + project ARCHITECTURE.md
from datetime import datetime, timezone

def hours_inactive(commit_date_iso: str) -> float:
    commit_dt = datetime.fromisoformat(commit_date_iso.replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    return (now - commit_dt).total_seconds() / 3600

def format_nudge(repo_cfg: dict, info: dict, hours: float) -> str:
    owner, repo = repo_cfg["owner"], repo_cfg["repo"]
    return (
        f"{owner}/{repo} has been quiet for {hours:.0f}h.\n"
        f"Last commit: \"{info['message']}\""
    )
```

### Config schema (TRCK-01)

```json
{
  "default_stale_hours": 20,
  "repos": [
    {"owner": "Kaleb-Nim", "repo": "project-nudge", "stale_hours": 20}
  ]
}
```

### State schema (STAT-01/STAT-02, forward-compatible with Phase 2/3)

```json
{
  "Kaleb-Nim/project-nudge": {
    "last_seen_sha": "abc123",
    "last_activity_at": "2026-07-08T03:12:00Z",
    "last_nudge_attempted_at": null,
    "last_nudge_date_sgt": null
  }
}
```

### Registering the Phase 1 cron job (Plan 01-03)

```bash
hermes cron create "every 30m" \
  --name project-nudge \
  --no-agent \
  --script project-nudge/check.py \
  --deliver telegram

hermes cron list                       # confirm job registered
hermes cron run <job_id>                # fire once immediately, verify delivery
hermes cron tick                        # or run all due jobs once for local testing
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|-------------------|---------------|--------|
| `Authorization: token <PAT>` header | `Authorization: Bearer <PAT>` header (both still accepted) | Long-standing GitHub REST convention; `Bearer` is the form shown in current GitHub docs examples | Cosmetic — either works, but `Bearer` matches current official examples `[CITED: docs.github.com/en/rest/authentication]` |

**Deprecated/outdated:** None identified specific to this phase's scope — GitHub REST v3 repo/commits endpoints and Hermes' `--no-agent` cron mode are both current, actively-documented features.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|-----------------|
| A1 | `X-GitHub-Api-Version: 2022-11-28` is still the current/only supported API version | Standard Stack, Code Examples | Low — GitHub has kept this version stable for years; a WebFetch attempt to re-verify returned an implausible date (`2026-03-10`) that looked like a tool artifact rather than real page content, so this research deliberately kept the previously-cited, well-established `2022-11-28` value instead of trusting that fetch. Verify with `curl -I https://api.github.com` response headers before shipping if this matters |
| A2 | A tracked repo's default branch never has automated (bot/CI) pushes for Phase 1's test repo(s) | Common Pitfalls (inherited from project-level Pitfall 3) | Low for Phase 1 (1-2 self-owned repos) — re-evaluate per-repo if a tracked repo later gains CI auto-commits |

**If this table is empty:** N/A — two low-risk assumptions logged above; both have low blast radius for a 1-2 repo Phase 1 slice.

## Open Questions

1. **Is the GitHub fine-grained PAT already created?**
   - What we know: Project-level STACK.md specifies the scope (`Contents: Read-only`, per-repo, 1-year expiration) but no evidence in this repo confirms a token has been generated yet.
   - What's unclear: Whether Plan 01-01 needs to include "create the PAT" as an explicit task, or whether it's assumed pre-existing.
   - Recommendation: Planner should add an explicit `checkpoint:human-verify` or setup task for PAT creation + storing it as `NUDGE_GITHUB_TOKEN` in `~/.hermes/.env` before the poller can be tested end-to-end.

2. **Is Telegram pairing already complete on this machine (local Mac, Phase 1 runs locally per roadmap)?**
   - What we know: Hermes is installed locally (`hermes --version` succeeds); `hermes pairing list` / gateway setup status was not checked in this research pass.
   - What's unclear: Whether `TELEGRAM_HOME_CHANNEL` is already configured, or whether Plan 01-03 needs a pairing step first.
   - Recommendation: Plan 01-03 should start with `hermes send --to telegram "smoke test"` as a zero-dependency check of pairing status before wiring the full cron job.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|--------------|-----------|---------|-----------|
| Hermes Agent CLI (`hermes`) | All of Phase 1 | ✓ | v0.17.0 (2026.6.19) | — |
| Python 3.11 (Hermes-managed) | `check.py` execution | ✓ | 3.11.14 | — |
| GitHub fine-grained PAT (`NUDGE_GITHUB_TOKEN`) | TRCK-02 (private repo auth) | Unverified — not confirmed present in `~/.hermes/.env` this session | — | Must be created before Plan 01-01's poller can be tested against a private repo; public-repo testing works unauthenticated (lower rate limit) as an interim fallback |
| Telegram bot pairing (`TELEGRAM_HOME_CHANNEL`) | DLVR-01 | Unverified — not confirmed this session | — | `hermes send --to telegram "test"` is the fastest way to confirm; if unpaired, run `hermes gateway setup` / `hermes pairing` first (one-time interactive step, already documented in project STACK.md) |

**Missing dependencies with no fallback:**
- None — both unverified items have a clear, cheap verification/setup path documented above.

**Missing dependencies with fallback:**
- `NUDGE_GITHUB_TOKEN`: fallback is unauthenticated GitHub calls for public-repo testing only; private-repo tracking (a stated requirement) needs the real token before Phase 1 can be declared done.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|-----------------|---------|--------------------|
| V2 Authentication | Partial | Fine-grained GitHub PAT (not a user-auth flow — this is a machine-to-API credential, not interactive login) |
| V3 Session Management | No | No session/user login surface in this phase |
| V4 Access Control | Yes | GitHub PAT scoped `Contents: Read-only`, per-repo (least privilege); Telegram delivery restricted to `TELEGRAM_HOME_CHANNEL`/`TELEGRAM_ALLOWED_USERS` already configured at the Hermes level |
| V5 Input Validation | Yes | GitHub API JSON responses parsed via stdlib `json` (safe by construction, no `eval`); commit messages are treated as opaque text, never interpolated into a shell command or format string that could be exploited (no `os.system`/`subprocess` calls with untrusted input in `check.py`) |
| V6 Cryptography | No | No cryptographic operations in this phase; TLS to `api.github.com` is handled transparently by `urllib.request`/the OS trust store |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|-----------------------|
| Credential leak via committed config file | Information Disclosure | `NUDGE_GITHUB_TOKEN` lives only in `~/.hermes/.env` (0600 perms, gitignored); `config.json` under `~/.hermes/scripts/project-nudge/` contains only `owner/repo` names, never the token |
| Overly broad token scope | Elevation of Privilege | Fine-grained PAT scoped to only tracked repos, `Contents: Read-only`, explicit expiration (per project-level STACK.md) — Phase 1 should verify this scope was actually applied when the token is created, not just assumed |
| Log leakage of commit content | Information Disclosure | Keep `check.py`'s own logging (if any beyond stdout-as-message) to metadata (repo name, timestamp, exit code) — never write full diffs; the nudge message itself intentionally includes the commit *subject line* only (`message.splitlines()[0]`), not the full commit body/diff |
| Command injection via commit message text | Tampering | `check.py` never passes commit message text to a shell (`subprocess`, `os.system`) — it is only used in Python string formatting for the stdout message, which Hermes' delivery layer treats as plain text |

## Sources

### Primary (HIGH confidence)

- Direct inspection of installed Hermes Agent v0.17.0 at `~/.hermes` (this machine, 2026-07-08):
  - `~/.hermes/hermes-agent/cron/scheduler.py` — `_run_job_script()` path-traversal guard and script-dir enforcement (lines ~1551-1650); `--no-agent` short-circuit contract (lines ~1975-2080); `_DEFAULT_SCRIPT_TIMEOUT = 120` (line 1510)
  - `~/.hermes/hermes-agent/tools/environments/local.py` — `_sanitize_subprocess_env()` and `_build_provider_env_blocklist()` (lines 101-235), confirming `GITHUB_TOKEN` is stripped from cron-script subprocess environments
  - `~/.hermes/hermes-agent/hermes_cli/config.py` — `OPTIONAL_ENV_VARS["GITHUB_TOKEN"]` entry (`category: "tool"`, line 3552), confirming why it's blocklisted
  - `~/.hermes/hermes-agent/plugins/platforms/telegram/adapter.py` — `format_message()` (line 5354) MarkdownV2 auto-escape/conversion; plain-text fallback retry pattern on parse failure (lines ~3425-3455)
  - `~/.hermes/hermes-agent/website/docs/guides/cron-script-only.md` — official `--no-agent` mode documentation (script rules, delivery targets, output-to-delivery contract table)
  - `hermes --version`, `hermes cron create --help`, `hermes cron edit --help`, `hermes cron tick --help`, `hermes send --help` (installed CLI, v0.17.0, run live on this machine)
- GitHub REST API official docs, fetched live 2026-07-08:
  - [Get a commit](https://docs.github.com/en/rest/commits/commits?apiVersion=2022-11-28#get-a-commit) — confirmed `GET /repos/{owner}/{repo}/commits/{ref}` response shape (`commit.message`, `commit.author.date`)
  - [Authenticating to the REST API](https://docs.github.com/en/rest/authentication/authenticating-to-the-rest-api) — confirmed `Authorization: Bearer <token>` is an accepted/current header form for PATs

### Secondary (MEDIUM confidence)

- Project-level `.planning/research/STACK.md`, `ARCHITECTURE.md`, `PITFALLS.md`, `FEATURES.md` (2026-07-08) — reused directly for state schema, config schema, and general staleness-signal guidance; this phase research refines (does not contradict) those documents for Phase 1's specific `--no-agent` scope

### Tertiary (LOW confidence)

- WebFetch attempt for `X-GitHub-Api-Version` current value returned an implausible date string (`2026-03-10`); not trusted, flagged in Assumptions Log (A1), previously-cited `2022-11-28` retained instead

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — Hermes version/CLI/source directly inspected on this machine; GitHub API shape confirmed via live docs fetch
- Architecture: HIGH — `--no-agent` contract read directly from `cron/scheduler.py` source, not inferred from docs alone
- Pitfalls: HIGH — the two most consequential findings (env var stripping, MarkdownV2 auto-escape) are new discoveries this session, verified against actual source code, not carried over from project-level assumptions
- Security: MEDIUM — ASVS mapping is reasoned from the phase's actual code surface (no user auth, no crypto); PAT scope enforcement itself is not verifiable until the token is actually created (Open Question 1)

**Research date:** 2026-07-08
**Valid until:** 30 days (Hermes Agent and GitHub REST API are both stable; re-verify if Hermes is updated via `hermes update` before Phase 1 execution, since a version bump could change the env-blocklist or no-agent contract)
