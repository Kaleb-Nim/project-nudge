---
phase: 01-end-to-end-nudge
plan: 02
subsystem: infra
tags: [python, stdlib, datetime, tdd, unittest, staleness-detection]

# Dependency graph
requires:
  - phase: 01-end-to-end-nudge (Plan 01-01)
    provides: "src/check.py config/state I/O, GitHub two-call poller (fetch_repo_activity returning pushed_at + message), update_state, minimal main()"
provides:
  - "hours_inactive(iso_timestamp) — UTC-aware hours-since calculation, handles trailing 'Z' and explicit '+00:00' offsets identically"
  - "resolve_threshold(repo_cfg, cfg) — per-repo stale_hours override with config-wide default_stale_hours fallback"
  - "format_nudge(repo_cfg, info, hours) — plain-text nudge body (repo + hours + commit subject), no MarkdownV2 escaping"
  - "Completed main() stdout contract: joins per-repo nudge blocks with a blank line, prints nothing and returns 0 when nothing is stale, returns 1 with a stderr message on unexpected exceptions, always persists state"
affects: ["01-03 (hermes cron wiring will invoke this main() via --no-agent and rely on the empty/non-empty stdout contract)"]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Staleness always computed from pushed_at via hours_inactive(), never from commit_date — proven by a dedicated test with divergent recent-pushed_at/old-commit_date fixtures"
    - "ISO-8601 'Z' suffix normalized to '+00:00' before datetime.fromisoformat() for cross-version stdlib compatibility (3.9+)"
    - "main() wraps the poll loop in try/except/finally: finally always persists state (unchanged from 01-01), except catches unexpected errors and returns non-zero so Hermes surfaces a visible cron error alert instead of failing silently"
    - "Test-time main() sandboxing: mock.patch('check.DEFAULT_CONFIG_PATH', ...) / DEFAULT_STATE_PATH plus mock.patch('check.fetch_repo_activity', fake_fetch) — no live network, no shared global state across tests"

key-files:
  created: []
  modified:
    - src/check.py
    - tests/test_check.py

key-decisions:
  - "format_nudge quotes only the commit subject line (already first-line-truncated in fetch_repo_activity from Plan 01-01) and emits plain descriptive text with no backslash escaping — MarkdownV2 escaping is explicitly Hermes' Telegram adapter's job, per RESEARCH anti-pattern guidance"
  - "main()'s new except Exception clause is deliberately broad (not narrowed to specific exception types) because the goal is 'any unexpected failure becomes a visible non-zero exit', not selective error handling; the finally-block state persistence still runs first so a mid-loop failure doesn't lose already-gathered state for other repos"
  - "hours_inactive normalizes both dict passthrough forms it may receive from GitHub (trailing 'Z') and any hand-written test fixtures (explicit '+00:00') without needing two code paths — single normalization step handles both"

patterns-established:
  - "Pattern: staleness/content functions stay pure (no I/O), so TestStaleness/TestNudgeContent's format_nudge/hours_inactive/resolve_threshold tests never touch the filesystem or network — only main()-level tests need path/fetch mocking"

requirements-completed: [TRCK-03, NUDG-01]

coverage:
  - id: D1
    description: "hours_inactive computes hours-since from pushed_at, handling both trailing-Z and explicit +00:00 ISO-8601 forms identically, with correct >=/< boundary behavior at the stale threshold"
    requirement: "TRCK-03"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestStaleness.test_hours_inactive_handles_trailing_z"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestStaleness.test_hours_inactive_z_and_offset_forms_are_equal"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestStaleness.test_boundary_19_9_hours_is_not_stale"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestStaleness.test_boundary_20_1_hours_is_stale"
        status: pass
    human_judgment: false
  - id: D2
    description: "resolve_threshold returns the per-repo stale_hours override when present, else the config default_stale_hours"
    requirement: "TRCK-03"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestStaleness.test_resolve_threshold_uses_per_repo_override"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestStaleness.test_resolve_threshold_falls_back_to_default"
        status: pass
    human_judgment: false
  - id: D3
    description: "Staleness is driven by pushed_at, not commit_date — a repo with a recent pushed_at but an old commit_date is classified NOT stale"
    requirement: "TRCK-03"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestStaleness.test_staleness_driven_by_pushed_at_not_commit_date"
        status: pass
    human_judgment: false
  - id: D4
    description: "format_nudge emits plain text containing owner/repo, an integer-hours token, and the commit subject line, with no MarkdownV2 escaping"
    requirement: "NUDG-01"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestNudgeContent.test_format_nudge_contains_repo_hours_and_subject"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestNudgeContent.test_format_nudge_has_no_markdownv2_escaping"
        status: pass
    human_judgment: false
  - id: D5
    description: "main() prints empty stdout and returns 0 when no tracked repo is stale (the Hermes --no-agent silent-tick contract); prints one joined nudge block per stale repo, separated by a blank line, when repos are stale; always persists state regardless"
    requirement: "NUDG-01"
    verification:
      - kind: unit
        ref: "tests/test_check.py#TestNudgeContent.test_main_all_fresh_prints_empty_stdout"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestNudgeContent.test_main_one_stale_repo_prints_one_nudge_block"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestNudgeContent.test_main_two_stale_repos_prints_two_blocks_separated_by_blank_line"
        status: pass
      - kind: unit
        ref: "tests/test_check.py#TestNudgeContent.test_state_saved_even_when_no_repo_is_stale"
        status: pass
    human_judgment: false
  - id: D6
    description: "Live network end-to-end demonstration of nothing-stale (empty stdout) vs. one-stale (one nudge block) against real GitHub/Telegram — deferred by plan design to 01-03"
    verification: []
    human_judgment: true
    rationale: "Plan verification section explicitly defers live GitHub/Telegram exercise to Plan 01-03 ('Manually running... demonstrates... Live GitHub/Telegram deferred to 01-03'). This plan only proves the contract against mocked fetch_repo_activity, per scope."
---

# Phase 01 Plan 02: Staleness Decision + Nudge Text Summary

**check.py now decides which tracked repos are stale via pushed_at + per-repo/default threshold, and its stdout is the finished nudge contract — plain-text repo/hours/commit-subject blocks joined by a blank line, or empty stdout when nothing is stale.**

## Performance

- **Duration:** ~12 min
- **Started:** 2026-07-09T18:44:00+08:00
- **Completed:** 2026-07-09T18:46:15+08:00
- **Tasks:** 2 (both TDD, each with RED + GREEN commits)
- **Files modified:** 2 (src/check.py, tests/test_check.py)

## Accomplishments

- `hours_inactive(iso_timestamp)` — parses an ISO-8601 UTC timestamp (normalizing a trailing `Z` to `+00:00` first, so both forms parse identically across Python 3.9+) and returns hours elapsed as a float.
- `resolve_threshold(repo_cfg, cfg)` — per-repo `stale_hours` override with fallback to `cfg["default_stale_hours"]`; boundary-verified at 19.9h (not stale) vs 20.1h (stale) against a 20h threshold.
- Proved staleness is driven by `pushed_at` (TRCK-02's activity signal), never `commit_date`, via a dedicated test with a recent-`pushed_at`/old-`commit_date` fixture.
- `format_nudge(repo_cfg, info, hours)` — plain-text nudge body naming `{owner}/{repo}`, an integer-hours token (`{hours:.0f}h`), and the commit subject line; contains no backslash-escaping or MarkdownV2 markup (escaping is Hermes' Telegram adapter's responsibility).
- Completed `main()`'s stdout contract: computes staleness per repo after each fetch, appends `format_nudge` output for stale repos, prints `"\n\n".join(nudge_lines)` only when non-empty (empty stdout + return 0 on the "nothing stale" silent-tick case), and now wraps the poll loop in `except Exception` so an unexpected failure returns exit code 1 with a clear stderr message instead of crashing or failing silently — the `finally` block still always persists state.
- Expanded `tests/test_check.py` with `TestStaleness` (7 tests) and `TestNudgeContent` (6 tests), all HTTP/filesystem mocked (`check.fetch_repo_activity`, `check.DEFAULT_CONFIG_PATH`, `check.DEFAULT_STATE_PATH`) — no live network or shared global state.

## Task Commits

Each task followed RED → GREEN (TDD):

1. **Task 1: Staleness decision from pushed_at + threshold resolution**
   - `c7ce486` test(01-02): add failing tests for staleness decision and threshold resolution
   - `b7efe79` feat(01-02): implement staleness decision and threshold resolution
2. **Task 2: Deterministic nudge text + main stdout contract**
   - `3664607` test(01-02): add failing tests for nudge text and main stdout contract
   - `cd04abd` feat(01-02): implement nudge text formatting and main stdout contract

**Plan metadata:** (this SUMMARY.md's commit)

_Note: both tasks were TDD; each has a RED commit (failing tests only) followed by a GREEN commit (implementation) that turns the full targeted test class green._

## Files Created/Modified

- `src/check.py` — added `hours_inactive`, `resolve_threshold`, `format_nudge`; extended `main()` with staleness computation, nudge-line collection, the empty/non-empty stdout contract, and a broad `except Exception` → non-zero-exit safety net around the poll loop.
- `tests/test_check.py` — added `TestStaleness` (hours_inactive Z/offset equivalence, resolve_threshold override/default, 19.9h/20.1h boundary, pushed_at-vs-commit_date signal source) and `TestNudgeContent` (format_nudge content/no-escaping, main() empty/one-stale/two-stale stdout shapes, state-saved-even-when-nothing-stale).

## Decisions Made

- `format_nudge` quotes only the already-truncated commit subject line from `info["message"]` (truncation happened in `fetch_repo_activity` in Plan 01-01) and never adds MarkdownV2 escaping — kept the plain-text contract exactly as RESEARCH's anti-pattern guidance specifies, deferring all escaping to Hermes' Telegram adapter.
- Wrapped the poll loop body in `try/except Exception/finally` rather than just `try/finally` as in 01-01 — the `finally` still always saves state (unchanged behavior), but the new `except` clause is what turns an unexpected mid-loop failure into a clear non-zero exit + stderr message, satisfying the plan's "Hermes delivers its error alert rather than failing silently" requirement.
- Test-time `main()` invocations mock `check.DEFAULT_CONFIG_PATH` / `check.DEFAULT_STATE_PATH` (module attributes) and `check.fetch_repo_activity` directly rather than mocking `urllib.request.urlopen` — simpler to construct precise per-repo `pushed_at`/message fixtures for staleness-boundary scenarios without hand-building GitHub API response JSON twice per repo.

## Deviations from Plan

None — plan executed exactly as written. Both tasks' acceptance criteria are met and verified by the automated test suite; no architectural changes, no missing-critical-functionality gaps, no blocking issues encountered.

## Issues Encountered

None.

## User Setup Required

None for this plan. Live GitHub/Telegram credential wiring remains deferred to Plan 01-03 as specified.

## Next Phase Readiness

- `hours_inactive`, `resolve_threshold`, and `format_nudge` are stable, pure, and fully unit-tested; Plan 01-03 can wire `check.py` into `hermes cron create --no-agent --script ... --deliver telegram` without touching this plan's functions.
- The stdout contract (`empty` = silent tick, `non-empty` = deliver verbatim, `exit 1` = visible error alert) exactly matches Hermes' `--no-agent` delivery semantics documented in `01-RESEARCH.md`'s Pattern 1 table — no adapter code is needed on the Hermes side beyond the cron registration itself.
- No blockers.

---
*Phase: 01-end-to-end-nudge*
*Completed: 2026-07-09*

## Self-Check: PASSED

All created/modified files verified present on disk (src/check.py, tests/test_check.py, this SUMMARY.md). All 5 commit hashes verified present in git log (c7ce486, b7efe79, 3664607, cd04abd, b140304).
