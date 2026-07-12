---
phase: 01-end-to-end-nudge
plan: 01
subsystem: infra
tags: [python, stdlib, github-rest-api, tdd, unittest, atomic-write]

# Dependency graph
requires: []
provides:
  - "src/check.py with load_config, load_state, save_state_atomic (atomic write-then-rename)"
  - "GitHub two-call default_branch-explicit poller (_get, fetch_repo_activity)"
  - "Fail-loud NUDGE_GITHUB_TOKEN resolver (get_github_token, MissingTokenError) — never falls back to unauthenticated requests"
  - "update_state and a minimal poll-and-persist main()"
  - "config/config.example.json template and .gitignore protecting secrets/machine state"
  - "tests/test_check.py stdlib unittest suite (TestConfigState, TestPoller) with mocked HTTP layer"
affects: ["01-02 (staleness decision + message formatting extends this main())", "01-03 (hermes cron wiring, live credentials)"]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Python 3.11+ stdlib-only script (json, os, sys, tempfile, pathlib, urllib.request) — no pip/uv add step"
    - "Atomic state write: tempfile.mkstemp in target dir + fsync + os.replace, unlink temp on any exception"
    - "GitHub REST auth: Authorization Bearer + X-GitHub-Api-Version 2022-11-28 + 15s urlopen timeout"
    - "Two-call default_branch-explicit fetch — never hardcode /commits/main"
    - "Env var isolation: NUDGE_GITHUB_TOKEN (not GITHUB_TOKEN, which Hermes strips from cron subprocesses)"
    - "TDD RED/GREEN per task, mocked urllib.request.urlopen for offline HTTP tests"

key-files:
  created:
    - src/check.py
    - config/config.example.json
    - tests/test_check.py
    - .gitignore
  modified: []

key-decisions:
  - "Added get_github_token()/MissingTokenError as an explicit resolver (not just an inline os.environ read) so the fail-loud contract is independently unit-testable and reusable from main()"
  - "main() persists state in a finally block around the poll loop, so a mid-loop failure on one repo doesn't lose already-gathered state for other repos (not explicitly specified in the plan, but consistent with STAT-02's 'no forgotten entries' intent)"
  - "DEFAULT_CONFIG_PATH/DEFAULT_STATE_PATH are overridable via NUDGE_CONFIG_PATH/NUDGE_STATE_PATH env vars so a deployed copy (Plan 01-03, ~/.hermes/scripts/project-nudge/) can point at its own sibling files without code changes"

patterns-established:
  - "Pattern: stdlib-only check.py — every subsequent Phase 1 plan extends this same file/module, no new dependency surface"
  - "Pattern: TDD test/feat commit pairs per task, verified RED (failing import/attribute error) before GREEN (all green)"

requirements-completed: [TRCK-01, TRCK-02, STAT-01, STAT-02]

coverage:
  - id: D1
    description: "load_config reads the tracked-repo config.example.json template (default_stale_hours 20, non-empty repos list)"
    requirement: "TRCK-01"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestConfigState.test_load_config_reads_example_template"
        status: pass
    human_judgment: false
  - id: D2
    description: "load_state returns {} on missing file; save_state_atomic + load_state round-trips and leaves no leftover .state-*.tmp files"
    requirement: "STAT-01"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestConfigState.test_load_state_missing_file_returns_empty_dict"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestConfigState.test_save_state_atomic_round_trips"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestConfigState.test_save_state_atomic_leaves_no_temp_files"
        status: pass
    human_judgment: false
  - id: D3
    description: "Per-repo state entry carries forward-compatible null fields (last_nudge_attempted_at, last_nudge_date_sgt) and survives a simulated restart with no forgotten entries"
    requirement: "STAT-02"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestConfigState.test_per_repo_state_entry_shape_has_forward_compatible_null_fields"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestConfigState.test_state_survives_restart_no_forgotten_entries"
        status: pass
    human_judgment: false
  - id: D4
    description: "fetch_repo_activity performs the two-call default_branch-explicit GitHub fetch and never hardcodes /commits/main"
    requirement: "TRCK-02"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestPoller.test_fetch_repo_activity_uses_default_branch_not_hardcoded_main"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestPoller.test_get_builds_authenticated_request_headers"
        status: pass
    human_judgment: false
  - id: D5
    description: "NUDGE_GITHUB_TOKEN fail-loud gate: raises/exits non-zero naming the var, never issues an unauthenticated request when unset"
    requirement: "TRCK-02"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestPoller.test_get_github_token_raises_when_unset_names_the_var"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestPoller.test_missing_token_env_var_fails_loud_never_unauthenticated"
        status: pass
    human_judgment: false
  - id: D6
    description: "update_state sets last_seen_sha/last_activity_at from poll results while leaving nudge fields null"
    requirement: "STAT-02"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestPoller.test_update_state_sets_sha_and_activity_leaves_nudge_fields_null"
        status: pass
    human_judgment: false
  - id: D7
    description: "Live end-to-end credential/private-repo auth and cron-subprocess env-var stripping behavior (deferred by design to Plan 01-03, which owns hermes cron wiring and real secrets)"
    verification: []
    human_judgment: true
    rationale: "This plan only proves the poller and token gate against a mocked HTTP layer, per plan scope ('live private-repo auth is verified end-to-end in Plan 01-03'). No live network or credentials were exercised in Plan 01-01 by design."

duration: 15min
completed: 2026-07-09
status: complete
---

# Phase 01 Plan 01: Config/State + GitHub Poller Summary

**Stdlib-only Python 3.11 `check.py` with atomic state persistence and a two-call `default_branch`-explicit GitHub poller, authenticated via a fail-loud `NUDGE_GITHUB_TOKEN` (never `GITHUB_TOKEN`), fully unit-tested against a mocked HTTP layer.**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-07-09T18:25:00+08:00
- **Completed:** 2026-07-09T18:34:00+08:00
- **Tasks:** 2 (both TDD, each with RED + GREEN commits)
- **Files modified:** 4 (src/check.py, config/config.example.json, tests/test_check.py, .gitignore)

## Accomplishments

- `load_config`, `load_state`, `save_state_atomic` — config/state I/O with a crash-safe atomic write (tempfile + fsync + `os.replace`), verified to leave no orphaned `.state-*.tmp` files and to round-trip every previously-written repo key across a simulated restart.
- `_get` + `fetch_repo_activity` — the two-call GitHub REST pattern (`GET /repos/{o}/{r}` then `GET /repos/{o}/{r}/commits/{default_branch}`), proven via a mocked `urllib.request.urlopen` to never hardcode `/commits/main` — a repo with `default_branch: "master"` is correctly polled on `/commits/master`.
- `get_github_token` / `MissingTokenError` — reads `NUDGE_GITHUB_TOKEN` (deliberately not `GITHUB_TOKEN`, which Hermes strips from cron subprocesses per RESEARCH) and fails loudly with a message naming the variable; unit test confirms no `urlopen` call is ever made when the token is unset.
- `update_state` and a minimal poll-and-persist `main()` that loops tracked repos, updates state, and always writes it atomically (in a `finally` block) — staleness decision and nudge text are explicitly out of scope here (Plan 01-02).
- `config/config.example.json` (committed template) and `.gitignore` (excludes `.env`, `state.json`, `config.json`, `*.tmp`, `.state-*.tmp`, `__pycache__/`) so secrets and machine state can never land in git history.

## Task Commits

Each task followed RED → GREEN (TDD):

1. **Task 1: Scaffold repo + config/state load + atomic state write**
   - `1c1bdbf` test(01-01): add failing tests for config/state load and atomic write
   - `217d812` feat(01-01): implement config/state load and atomic state write
2. **Task 2: GitHub two-call poller + update_state + minimal main**
   - `b4caf27` test(01-01): add failing tests for GitHub poller, token gate, update_state
   - `383a8d0` feat(01-01): implement GitHub two-call poller, fail-loud token gate, update_state, main

**Plan metadata:** (recorded in this commit's parent — final docs commit follows this SUMMARY)

## Files Created/Modified

- `src/check.py` — source-of-truth script: `API_VERSION`, `load_config`, `load_state`, `save_state_atomic`, `MissingTokenError`, `get_github_token`, `_get`, `fetch_repo_activity`, `update_state`, `main`
- `config/config.example.json` — committed template, `default_stale_hours: 20`, one placeholder repo (`Kaleb-Nim/project-nudge`)
- `tests/test_check.py` — stdlib `unittest` suite: `TestConfigState` (6 tests), `TestPoller` (5 tests), all HTTP mocked via `urllib.request.urlopen` monkeypatch
- `.gitignore` — `.env`, `state.json`, `config.json`, `*.tmp`, `.state-*.tmp`, `__pycache__/`

## Decisions Made

- Introduced `get_github_token()` / `MissingTokenError` as an explicit, independently-testable resolver rather than an inline `os.environ[...]` read in `main()` — makes the fail-loud contract (TRCK-02's auth requirement) directly unit-testable without invoking the full `main()` flow, while `main()` still uses it.
- `main()` wraps the poll loop's state updates in a `try/finally` so `save_state_atomic` always runs even if one repo's fetch fails mid-loop — protects already-gathered state for other tracked repos (in the spirit of STAT-02, though not explicitly required by this plan's acceptance criteria).
- Config/state paths are resolved via `NUDGE_CONFIG_PATH` / `NUDGE_STATE_PATH` env vars with a same-repo default (`config/config.json`, `state.json` at repo root) — keeps `main()` runnable standalone now while letting Plan 01-03's deployed copy override paths without code changes.

## Deviations from Plan

None — plan executed exactly as written. All acceptance criteria for both tasks are met and verified by the automated test suite.

## Issues Encountered

None.

## User Setup Required

None for this plan. `NUDGE_GITHUB_TOKEN` creation and Telegram pairing are explicitly deferred to Plan 01-03 per the plan's scope ("live private-repo auth is verified end-to-end in Plan 01-03").

## Next Phase Readiness

- `src/check.py`'s config/state/poller functions are stable and fully unit-tested; Plan 01-02 can extend `main()` with the staleness decision (`hours_inactive`, `format_nudge`) without touching this plan's functions.
- Plan 01-03 can wire `check.py` into `hermes cron create --no-agent --script ... --deliver telegram` and set `NUDGE_GITHUB_TOKEN` in `~/.hermes/.env` — no code changes required to the functions built here, only a real config.json/state.json at deploy paths.
- No blockers.

---
*Phase: 01-end-to-end-nudge*
*Completed: 2026-07-09*

## Self-Check: PASSED

All created files verified present on disk (src/check.py, config/config.example.json, tests/test_check.py, .gitignore, this SUMMARY.md). All 5 commit hashes verified present in git log (1c1bdbf, 217d812, b4caf27, 383a8d0, f24df4e).
