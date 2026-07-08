# Architecture Research

**Domain:** Agentic scheduled reminder system ("Hermes does everything")
**Researched:** 2026-07-08
**Confidence:** HIGH — grounded directly in the installed Hermes Agent v0.17.0 source (`~/.hermes/hermes-agent/cron/scheduler.py`, `cron/jobs.py`), CLI `--help` output, and the bundled skill/script contracts. Not web-researched; this is a live inspection of the actual runtime this system will run on.

## Standard Architecture

### System Overview

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Alibaba ECS (Singapore, 2 vCPU / 1 GiB) — Hermes Agent v0.17.0, always-on│
├──────────────────────────────────────────────────────────────────────────┤
│                        hermes cron ticker (in-process, 60s)              │
│  ┌──────────────────────────────────────────────────────────────────┐    │
│  │  Job: "project-nudge"  (schedule: every 30m, deliver: telegram)  │    │
│  └───────────────────────────────┬────────────────────────────────┘    │
│                                    │ tick fires → run_job()               │
│                                    ▼                                     │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │  STAGE 1 — Deterministic gate script                            │     │
│  │  ~/.hermes/scripts/project-nudge/check.py  (stdlib Python only)  │     │
│  │  • loads config.json (tracked repos + thresholds)                │     │
│  │  • loads state.json (last_seen_sha, last_activity_at,            │     │
│  │    last_nudge_sent_at per repo)                                  │     │
│  │  • GitHub REST API: GET /repos/{o}/{r}/commits (per-repo)         │     │
│  │  • computes hours-inactive, quiet-hours (Asia/Singapore),         │     │
│  │    1-nudge/project/day dedup                                     │     │
│  │  • writes state.json atomically (last_seen updated regardless)   │     │
│  │  • stdout: JSON of stale candidates, or empty if none             │     │
│  └───────────────────────────────┬────────────────────────────────┘     │
│                                    │ non-empty stdout → inject as         │
│                                    │ "## Script Output" into agent prompt  │
│                                    │ empty stdout → skip AI call entirely  │
│                                    ▼                                     │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │  STAGE 2 — LLM composition (only runs when stage 1 found work)   │     │
│  │  Skill: ~/.hermes/skills/project-nudge/SKILL.md                 │     │
│  │  • reads injected script-output JSON (repo, last commit msg,     │     │
│  │    hours inactive, optionally recent README/diff context)        │     │
│  │  • composes one Telegram message per stale repo (or one digest)  │     │
│  │  • writes an LLM-suggested "next step" per repo                  │     │
│  │  • final response text IS the message body — no send tool call   │     │
│  └───────────────────────────────┬────────────────────────────────┘     │
│                                    │ execute → save output → deliver → mark│
│                                    ▼                                     │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │  STAGE 3 — Delivery (scheduler-owned, automatic)                 │     │
│  │  deliver=telegram → hermes gateway posts final_response to        │     │
│  │  Kaleb's paired Telegram chat. On agent/script failure, scheduler │     │
│  │  auto-delivers a compact failure summary instead — this fires     │     │
│  │  even when Stage 2 never runs.                                   │     │
│  └────────────────────────────────────────────────────────────────┘     │
├──────────────────────────────────────────────────────────────────────────┤
│  GitHub REST API (source of truth for "touched")                        │
└──────────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| `hermes cron` job definition | Owns *when* the pipeline is invoked; wraps stage 1+2+3 | `hermes cron create` with `--schedule`, `--script`, `--deliver telegram`, `--workdir` |
| Gate script (`check.py`) | Owns ALL deterministic logic: GitHub polling, staleness math, quiet-hours, once/day dedup, state read/write | Single-file stdlib Python (`urllib.request`, `json`, `zoneinfo`, `pathlib`) under `~/.hermes/scripts/project-nudge/` |
| State store (`state.json`) | Survives restarts; the only source of truth for "have we already nudged this repo today" and "what was the last SHA/timestamp we saw" | Flat JSON file, written by the script only (never by the LLM), atomic write (tmp file + os.replace) |
| Tracked-projects config (`config.json`) | Deliberate manual commitment list + thresholds | JSON/YAML, hand-edited by Kaleb, read-only to the script |
| Skill (`SKILL.md`) | Owns the one thing an LLM is uniquely good at: turning structured stale-repo data into a human, actionable nudge with a suggested next step | Markdown skill with frontmatter, attached to the cron job via `--skill` |
| Cron scheduler (Hermes-owned) | Fires the job, builds the prompt (injecting script stdout), runs the agent turn, delivers the final response, records `last_status`/`last_delivery_error`, guarantees a failure message on any crash | Already implemented in `hermes-agent/cron/scheduler.py` — nothing to build |
| GitHub API | Ground truth for "touched" | REST `GET /repos/{owner}/{repo}/commits?per_page=1` (or `/events`) with a PAT in `~/.hermes/.env` (`GITHUB_TOKEN`) for private repos |
| Telegram delivery | One-way nudge delivery | Hermes' existing Telegram gateway, reused automatically via `deliver: telegram` — no custom code |

## Recommended Project Structure

```
~/.hermes/
├── scripts/
│   └── project-nudge/
│       ├── check.py          # Stage 1: deterministic gate (the only "code" this project ships)
│       ├── config.json       # tracked repos, stale_hours=20, quiet_hours, max_per_day=1
│       └── state.json        # last_seen_sha/last_activity_at/last_nudge_sent_at per repo (git-ignored, machine state)
├── skills/
│   └── project-nudge/
│       └── SKILL.md          # Stage 2: prompt instructions for composing the nudge
└── (cron job "project-nudge" registered via `hermes cron create`, referencing --script + --skill)

project-nudge/ (this repo, /Users/kalebnim/Documents/GitHub/project-nudge)
├── .planning/                # GSD planning artifacts (not deployed to ECS)
├── src/check.py              # source-of-truth copy of the gate script, deployed/synced to ECS ~/.hermes/scripts/project-nudge/
├── config/config.example.json
└── README.md                 # deploy instructions (git pull on ECS, or scp, into ~/.hermes/scripts/project-nudge/)
```

### Structure Rationale

- **`~/.hermes/scripts/project-nudge/` is mandatory, not a preference.** Hermes' `--script` execution path validates that the script path resolves *inside* `HERMES_HOME/scripts/` (path-traversal guard in `cron/scheduler.py`) — the gate script has no other legal home on this runtime.
- **Config and state live next to the script, not inside the skill.** The skill folder is prompt/instruction content meant to be read by the LLM; config and state are binary machine data the script owns exclusively. Keeping them under `scripts/project-nudge/` means one directory to back up and one directory Hermes already trusts.
- **The git repo is the source of truth for `check.py` and `config.example.json`; the ECS copy is a deployment target.** Because "Hermes does everything" replaces the standalone service, this repo's only real deliverable is that one script (plus the SKILL.md and a deploy step), so keep it under version control here and sync/copy it to the ECS box rather than hand-editing it in place.

## Architectural Patterns

### Pattern 1: Deterministic pre-run gate + conditional LLM wake

**What:** A `--script` (agent mode, not `--no-agent`) runs before every scheduled agent turn. If its stdout is empty, Hermes skips the LLM call entirely ("script produced no output — nothing to report, skip AI call" — `cron/scheduler.py:_build_job_prompt`). If stdout is non-empty, it's injected verbatim into the prompt as `## Script Output` context ahead of the skill instructions.

**When to use:** Any time the "should we act at all" decision must be deterministic (staleness threshold, quiet hours, once-per-day dedup) rather than left to LLM judgment — which is exactly this project's Core Value requirement ("must never silently fail" implies also "must never falsely fire" and "must never double-fire").

**Trade-offs:** Zero LLM cost/latency on quiet ticks (most ticks, since most projects aren't stale most of the time). The cost is that ALL staleness/dedup logic must be written as real code, not prompt instructions — but that's also exactly what makes it deterministic and testable in isolation (unit-testable without touching Hermes at all).

```python
# check.py — Stage 1 (sketch)
import json, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

SGT = ZoneInfo("Asia/Singapore")

def main():
    cfg = load_config()
    state = load_state()
    now = datetime.now(timezone.utc)
    now_sgt = now.astimezone(SGT)

    stale = []
    for repo in cfg["repos"]:
        last_commit = fetch_last_commit(repo, cfg["github_token"])  # GitHub API call
        state[repo]["last_activity_at"] = last_commit["date"]       # always update, even if not stale
        hours_inactive = (now - last_commit["date"]).total_seconds() / 3600
        if hours_inactive < cfg["stale_hours"]:
            continue
        last_nudge = state[repo].get("last_nudge_sent_at")
        if last_nudge and same_calendar_day(last_nudge, now_sgt):
            continue  # already nudged today
        if not (9 <= now_sgt.hour < 22):
            continue  # quiet hours — do not nudge, but state above is still updated
        stale.append({"repo": repo, "hours_inactive": hours_inactive,
                       "last_commit_message": last_commit["message"]})

    save_state(state)  # persisted regardless of whether anything is stale
    if stale:
        print(json.dumps(stale))  # non-empty stdout -> wakes the agent
    # empty stdout (nothing printed) -> agent turn skipped, zero LLM cost

if __name__ == "__main__":
    main()
```

### Pattern 2: Script owns state mutation; LLM never touches state

**What:** `state.json` (last-seen SHA/activity timestamp, last-nudge-sent timestamp) is written exclusively by `check.py`, in the same run that reads it, before the LLM is ever invoked. The LLM's output is only prose (the delivered message) — it has no write path to `state.json` and is never asked to remember "did I nudge yesterday."

**When to use:** Whenever a system needs guarantees ("never double-fire on a restart," "survives restarts") that an LLM-driven runner cannot itself provide. Hermes' own curated memory system (`MEMORY.md`/`USER.md`, see `config.yaml` `memory:` block) is explicitly a *fuzzy, LLM-curated, char-limited* store meant for conversational context — it is the wrong tool for exact-timestamp dedup state and must not be used for this.

**Trade-offs:** Requires the script to also mark "nudge sent" — but the script only *emits candidates*, it doesn't know if delivery actually succeeded. Recommended split: the script marks `last_nudge_attempted_at` at candidate-emission time (optimistic, prevents a slow/hung agent turn from re-firing on the next tick before it's back), and a lightweight follow-up (either the same script reading `~/.hermes/cron/output/<job_id>/last-run` on the *next* tick, or the SKILL.md instructing the agent to print a machine-readable trailer like `NUDGED: repo-a, repo-b` that a subsequent script invocation parses) confirms actual delivery before the "already nudged today" gate becomes durable. For a personal single-user tool, optimistic-mark-at-attempt is an acceptable simplification — over-suppressing a rare double-nudge is a much smaller failure than double-firing.

### Pattern 3: Two-tier failure guarantee (script-level + scheduler-level)

**What:** Two independent layers already exist in Hermes to satisfy "detection and delivery must never silently fail," so the skill/script only need to cooperate with them, not reimplement them:
1. If `check.py` exits non-zero or raises, Hermes injects `## Script Error` into the prompt and explicitly instructs the agent: "The data-collection script failed. Report this to the user" — the agent still runs and still delivers, just with an error message instead of a nudge.
2. If the *agent turn itself* crashes (LLM/provider error, timeout, prompt-injection block), the scheduler catches it and auto-delivers a compact one-line failure summary (`_summarize_cron_failure_for_delivery`) to the job's `deliver` target regardless — "failed jobs always deliver."

**When to use:** Always, for this project — it means the skill/script do not need custom try/except-and-notify scaffolding; Hermes' scheduler already guarantees a delivery attempt on any code-level failure. The remaining gap (see Anti-Patterns) is *delivery-channel* failure (Telegram itself unreachable), which neither layer escalates elsewhere.

## Data Flow

### Nudge Detection → Delivery Flow

```
cron tick (every 30 min, all day)
    ↓
check.py: read config.json + state.json
    ↓
GitHub API: last commit per tracked repo
    ↓
check.py: staleness / quiet-hours / dedup math (Asia/Singapore time)
    ↓
check.py: write state.json (last_seen always; last_nudge_attempted_at if firing)
    ↓
   ┌─── nothing stale / quiet hours / already nudged today ───→ stdout empty → agent SKIPPED → no LLM cost, no delivery
   │
   └─── stale candidate(s) found ───→ stdout = JSON candidates
            ↓
        Hermes injects JSON as "## Script Output" + loads SKILL.md instructions
            ↓
        LLM composes nudge (last commit, hours inactive, suggested next step)
            ↓
        final_response text = message body (no tool call needed)
            ↓
        Hermes scheduler delivers final_response → Telegram (deliver: telegram)
            ↓
        job record updated: last_status=ok, last_run_at=now
```

### Failure Flow (must never silently fail)

```
check.py raises / exits non-zero
    ↓
Hermes injects "## Script Error" + tells agent to report the failure
    ↓
agent still runs (uses skill's fallback instruction: "if script errored, just report it plainly")
    ↓
Telegram receives: "Project Nudge check failed: <reason>"

                    — OR, if the agent turn itself crashes —

agent/provider exception
    ↓
scheduler catches it, never re-raises to the ticker
    ↓
_summarize_cron_failure_for_delivery() builds a compact message
    ↓
Telegram receives: "⚠️ Cron 'project-nudge' failed: <reason>. Full details saved in cron output."
    ↓
full stack trace / raw error retained in ~/.hermes/cron/output/<job_id>/ and ~/.hermes/logs/agent.log for later `hermes cron status` inspection
```

### State Store Contract

```
state.json (per repo key):
{
  "owner/repo": {
    "last_seen_sha": "abc123",
    "last_activity_at": "2026-07-08T03:12:00Z",   // updated every tick, regardless of staleness
    "last_nudge_attempted_at": "2026-07-08T09:05:00+08:00" | null,
    "last_nudge_date_sgt": "2026-07-08" | null      // the actual once-per-day dedup key
  }
}
```

## Scaling Considerations

This is a single-user, single-box, ~5-30 tracked-repo tool — "scaling" here means "stays cheap and reliable as repo count / tick frequency grows," not multi-tenant growth.

| Scale | Architecture Adjustments |
|-------|--------------------------|
| 1-10 repos, 30-min ticks | Current design as-is. One `GET /repos/{o}/{r}/commits?per_page=1` call per repo per tick — well within GitHub's 5,000/hr authenticated rate limit even at 48 ticks/day × 10 repos. |
| 10-50 repos | Still fine unauthenticated-rate-limit-wise; consider batching repo checks via GitHub's GraphQL API (one request for N repos' `defaultBranchRef.target.committedDate`) to cut HTTP round-trips and reduce ECS CPU/network wakeups on the 1 GiB box. |
| 50+ repos or sub-10-min ticks | Move from REST polling to GitHub webhooks (push events) received by a lightweight endpoint — but this reintroduces an always-listening service, which conflicts with the "Hermes does everything" constraint. Only worth it if polling volume becomes the actual bottleneck; unlikely at personal-project scale. |

### Scaling Priorities

1. **First real constraint: GitHub API rate limit + ECS RAM headroom**, not request volume. A 1 GiB box running Hermes' full agent process already uses a meaningful RAM slice; the gate script must stay dependency-free (stdlib only) so it doesn't need a venv/pip install that competes for that RAM at cron-tick time.
2. **Second constraint: state.json growth / corruption risk.** With dozens of repos this file stays tiny (a few KB), but writes should be atomic (write-tmp + `os.replace`) so a crash mid-tick (e.g., ECS OOM, SIGTERM) can never leave `state.json` half-written and unreadable on the next tick — which would otherwise silently break the "survives restarts" requirement.

## Anti-Patterns

### Anti-Pattern 1: Letting the LLM decide staleness/quiet-hours/dedup from raw GitHub data in the prompt

**What people do:** Skip the gate script; hand the agent a "here are the tracked repos, go check GitHub and decide who's stale" instruction, relying on the LLM to do the date math, remember quiet hours, and dedup against "did I already nudge today."
**Why it's wrong:** LLM judgment is non-deterministic and stateless across cron ticks (a fresh agent turn each time, no memory of exactly what it decided last tick) — this is precisely how double-fires and missed-quiet-hours slip through, and it burns an LLM call on every single tick even when nothing is stale.
**Do this instead:** Push every deterministic decision (staleness threshold, quiet hours, once/day) into `check.py`. The LLM only ever sees pre-filtered "these repos are confirmed stale and eligible to nudge right now" data, and its only job is composing prose.

### Anti-Pattern 2: Using Hermes' curated `memory:` system (MEMORY.md/USER.md) as the state store

**What people do:** Ask the agent to "remember" last-nudge timestamps via Hermes' built-in memory nudge/flush system since it's already there and persists across sessions.
**Why it's wrong:** That memory store is explicitly bounded (default ~800 tokens), LLM-curated (the agent decides what to keep/prune when at the limit), and designed for conversational facts — not exact machine state. It offers no guarantee a specific timestamp survives compaction, and it's shared across all of Kaleb's Hermes usage, not scoped to this job.
**Do this instead:** A dedicated flat-file `state.json` under `~/.hermes/scripts/project-nudge/`, written only by the deterministic script, is the only piece of this system that needs "survives restarts, exactly correct" guarantees — give it its own dumb, inspectable file.

### Anti-Pattern 3: Assuming Telegram delivery itself can't fail

**What people do:** Trust that `deliver: telegram` on the cron job is a delivery guarantee, full stop.
**Why it's wrong:** Hermes catches and logs delivery-adapter exceptions (`delivery_error` is recorded on the job) but does not automatically escalate a failed Telegram send anywhere else — if the bot token expires, the chat pairing breaks, or Telegram itself is unreachable, the failure is visible only in `hermes cron list`/`status`/logs, which Kaleb won't be checking on a stale project.
**Do this instead:** Treat this as an explicit observability gap to close in the roadmap: e.g., a low-frequency secondary `--no-agent --script` cron (once/day) that reads the main job's recorded `last_status`/`last_delivery_error`/`last_run_at` from Hermes' job store and uses `hermes send` directly (bypasses the LLM and the same delivery path being checked) to raise a distinct alert if the main job hasn't run successfully in the expected window. This is the one place the Core Value ("must never silently fail") isn't fully covered by Hermes' existing guarantees out of the box.

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| GitHub REST API | `check.py` calls `GET /repos/{owner}/{repo}/commits?per_page=1` (or `/events`) with `Authorization: token $GITHUB_TOKEN`, stdlib `urllib.request` — no `requests`/`PyGithub` dependency needed for a single endpoint | Token stored in `~/.hermes/.env` as `GITHUB_TOKEN` (same convention Hermes' own `github-auth` skill already uses via `gh-env.sh`), scoped to repo-read only, covers private repos |
| Telegram | Not integrated directly by this project — reused via Hermes' existing gateway and the cron job's `deliver: telegram` target | No bot-token/pairing code to write; pairing is a one-time `hermes` setup step on the ECS install, not part of this system's architecture |
| LLM provider (nudge composition) | Whatever `model.default` / `model.provider` is configured in `~/.hermes/config.yaml` on the ECS install | No project-specific code; the skill is provider-agnostic |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| `hermes cron` job ↔ `check.py` | Process spawn (subprocess) → stdout capture → injected into prompt as text | One-way; the script cannot see the LLM's response, and the LLM cannot invoke the script directly — the scheduler mediates both |
| `check.py` ↔ `state.json`/`config.json` | Direct file I/O on local disk (same ECS box, same filesystem) | No network, no database — simplest possible boundary, matches the 1 GiB box constraint |
| Skill (`SKILL.md`) ↔ agent prompt | Skill content is loaded and concatenated into the assembled prompt at job-run time (subject to Hermes' own prompt-injection scanner) | Skill is pure instruction text — it has no execution capability of its own; any "logic" the skill appears to perform is really just the LLM following written instructions over the script's already-computed data |
| Cron scheduler ↔ Telegram | Scheduler-owned delivery call after the agent turn completes | Not something this project builds or can bypass — for normal nudges, the agent must NOT try to call a messaging tool itself; its final text response is delivered automatically |

## Sources

- `~/.hermes/hermes-agent/cron/scheduler.py` (installed Hermes Agent v0.17.0) — script/skill prompt assembly, wake-gate (`_parse_wake_gate`), script error injection, silence marker (`_is_cron_silence_response`), failure summarization (`_summarize_cron_failure_for_delivery`), execute→save→deliver→mark pipeline
- `~/.hermes/hermes-agent/cron/jobs.py` — job schema (`last_delivery_error`, `no_agent`, `script`), state persistence semantics
- `~/.hermes/hermes-agent/docs/chronos-managed-cron-contract.md` — confirms self-hosted/always-on ECS deployment uses the built-in in-process ticker (not the scale-to-zero Chronos path), reconciled on boot/change/fire
- `hermes cron --help`, `hermes cron create --help`, `hermes cron edit --help`, `hermes send --help` (installed CLI, v0.17.0)
- `~/.hermes/config.yaml` — `memory:` block (bounded, LLM-curated — not suitable as state store), `platform_toolsets` (Telegram delivery is gateway-native)
- `~/.hermes/skills/github/github-auth/scripts/gh-env.sh` and `~/.hermes/skills/dogfood/SKILL.md` — existing SKILL.md/helper-script conventions on this install, used as structural precedent
- `.planning/PROJECT.md` (this repo) — Core Value, requirements, constraints

---
*Architecture research for: Agentic scheduled reminder system on Hermes Agent*
*Researched: 2026-07-08*
