# Walking Skeleton — Project Nudge

**Phase:** 1
**Generated:** 2026-07-08

## Capability Proven End-to-End

> One sentence: the smallest user-visible capability that exercises the full stack.

When a tracked GitHub repo's last push exceeds its threshold, a real Telegram nudge naming the repo, its last commit subject, and its hours-inactive is delivered to Kaleb's chat — driven by a deterministic `check.py` running as a `hermes cron` job, with per-repo state persisted atomically to disk.

> This is a headless Python-script + Hermes-cron system: there is no web UI, no HTTP router, and no database. The skeleton concepts below are mapped to the domain-appropriate equivalents (per the phase's MVP-mode adaptation note).

## Architectural Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Runtime / scheduler | Hermes Agent v0.17.0 `--no-agent` cron mode | Locked project decision; `--no-agent` delivers the script's stdout verbatim and auto-alerts on non-zero exit — exactly Phase 1's deterministic-no-LLM scope, with failure delivery for free (RESEARCH Pattern 1) |
| Language / deps | Python 3.11+ standard library only (`json`, `os`, `sys`, `tempfile`, `pathlib`, `datetime`, `zoneinfo`, `urllib.request`) | Zero `pip`/`uv add` step; nothing to keep patched on the 1 GiB box (RESEARCH Standard Stack) |
| "Data layer" | Flat `state.json`, atomic write-then-rename (`tempfile.mkstemp` + `os.replace`) | STAT-01/STAT-02: sole writer is check.py; survives a mid-write kill and box reboots; matches Hermes' own `jobs.json` convention |
| Config | Hand-edited `config.json` (`default_stale_hours` + `repos[{owner,repo,stale_hours}]`); `config.example.json` committed | Deliberate manual commitment list (TRCK-01); real config lives outside the repo under `~/.hermes/` |
| Activity signal | GitHub REST v3, two calls per repo: `GET /repos/{o}/{r}` (default_branch, pushed_at) then `GET /repos/{o}/{r}/commits/{default_branch}` | `pushed_at` is the precise "last touched" signal (TRCK-02); `default_branch` is read, never assumed `main` (RESEARCH Pitfall 2) |
| Credential | Fine-grained PAT in `~/.hermes/.env` as `NUDGE_GITHUB_TOKEN` (NOT `GITHUB_TOKEN`) | Hermes strips its own `GITHUB_TOKEN` from cron subprocesses; a distinct name is mandatory or the token silently never reaches check.py (RESEARCH Pitfall 1) |
| Delivery | Hermes Telegram gateway via `--deliver telegram`; escaping handled by Hermes `format_message()` | Script emits plain text only; never touches a bot token or hand-rolls MarkdownV2 (RESEARCH Anti-Patterns) |
| Test runner | Python stdlib `unittest`, run `PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'` | Keeps the zero-dependency guarantee while giving every task an automated verify (Nyquist) |
| Directory layout | `src/check.py` (source of truth) + `config/config.example.json` + `tests/test_check.py`; deployed via `scripts/deploy-local.sh` to `~/.hermes/scripts/project-nudge/` | `--script` must resolve inside `HERMES_HOME/scripts/`; a subdir is permitted (RESEARCH Recommended Project Structure) |

## Stack Touched in Phase 1

- [x] Project scaffold — repo layout, `.gitignore`, `config.example.json`, `check.py` entry point, stdlib `unittest` runner (Plan 01-01)
- [x] "Routing" (entry point) — `check.py` `main()` is the single deterministic entry the cron job invokes (Plans 01-01/01-02)
- [x] "Database" real read AND write — atomic `state.json` write unit-tested (01-01) and exercised live through the cron env (01-03); GitHub read unit-tested with mocked HTTP (01-01) and proven live (01-03)
- [x] "UI" real interactive element — a real Telegram nudge delivered to Kaleb's chat through the Hermes gateway (Plan 01-03)
- [x] Deployment — `scripts/deploy-local.sh` stages into `~/.hermes/`, registered as a `hermes cron` job; `docs/RUNBOOK.md` documents the full local-run/test loop (Plan 01-03)

## Out of Scope (Deferred to Later Slices)

> Anything that is *not* in the skeleton. Explicit, to stop future phases re-litigating Phase 1's minimalism.

- Once-per-day dedup and Singapore quiet-hours gating (Phase 2 — GATE-01/02/03; the `last_nudge_attempted_at` / `last_nudge_date_sgt` state fields are written now as nulls to avoid a migration, but never read in Phase 1)
- LLM-composed "suggested next step" and tone guardrails (Phase 3 — NUDG-02/03; Phase 1 uses `--no-agent`, no skill/prompt/LLM)
- ECS deployment, systemd service, external heartbeat, MemoryMax + swap, failure-delivery hardening on-box (Phase 4 — OPSR-01/02/03, DLVR-02; Phase 1 runs locally on the Mac)
- Interactive Telegram commands, weekly digest, multi-user (v2 — INTR-01/02)

## Subsequent Slice Plan

Each later phase adds one vertical slice on top of this skeleton without altering its architectural decisions (stdlib `check.py`, atomic `state.json`, `--no-agent`/`--deliver telegram`, `NUDGE_GITHUB_TOKEN`):

- Phase 2: `check.py` gates sends — at most one nudge per repo per day (SGT date dedup) and only 9am–10pm SGT — all decided in code, empty stdout on quiet ticks.
- Phase 3: an LLM adds a grounded, encouraging next step (switch the cron job to agent mode + `SKILL.md`), with a hand-written fallback so the nudge is never empty.
- Phase 4: deploy to the always-on Alibaba ECS box under systemd; heartbeat ping, verified failure-delivery, MemoryMax + swap.
