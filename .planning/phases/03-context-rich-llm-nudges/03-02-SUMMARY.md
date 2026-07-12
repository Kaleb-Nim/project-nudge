---
phase: 03-context-rich-llm-nudges
plan: 2
subsystem: nudge-composition
tags: [python, stdlib, tdd, pytest, telegram]

# Dependency graph
requires:
  - phase: 03-context-rich-llm-nudges
    provides: "scripts/nudge/SKILL.md (plan 03-01) — the candidate dict contract and fallback delegation clause this plan implements"
provides:
  - "scripts/nudge/nudge_fallback.py: compose_fallback_nudge(candidate) and is_too_generic(text, candidate) — the never-empty deterministic safety net"
affects: [check.py wiring, deploy/ops runbook]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Deterministic decision/gate functions kept stdlib-only and side-effect-free for import safety"
    - "TDD RED->GREEN commits (test(...) then feat(...)) for behavior-defined modules"

key-files:
  created:
    - scripts/nudge/nudge_fallback.py
    - scripts/nudge/test_nudge_fallback.py
  modified: []

key-decisions:
  - "FORBIDDEN_TONE_WORDS list covers both single words and phrases (e.g. 'should have', 'falling behind') matched via lowercase substring containment"
  - "is_too_generic grounding check uses only the repo short name (text after '/'), matching how compose_fallback_nudge references the repo"

patterns-established:
  - "Never-empty composer pattern: a deterministic fallback with a matching is_too_generic quality gate, so upstream LLM output failures degrade gracefully instead of silently failing"

requirements-completed: [NUDG-02, NUDG-03]

coverage:
  - id: D1
    description: "compose_fallback_nudge(candidate) returns a non-empty, length-capped message containing the repo name, last commit message, hours inactive, and one concrete next step grounded in the commit + default branch"
    requirement: "NUDG-02"
    verification:
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_compose_contains_repo_commit_and_hours"
        status: pass
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_compose_contains_next_step_and_within_cap"
        status: pass
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_compose_truncates_oversized_commit_message"
        status: pass
    human_judgment: false
  - id: D2
    description: "Fallback and is_too_generic enforce neutral-to-encouraging tone — never guilt/shame vocabulary"
    requirement: "NUDG-03"
    verification:
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_compose_contains_no_forbidden_tone_words"
        status: pass
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_is_too_generic_true_for_guilt_toned_message"
        status: pass
    human_judgment: false
  - id: D3
    description: "is_too_generic flags empty/None/too-short/ungrounded LLM output so the deterministic fallback is used instead (never-empty guarantee)"
    verification:
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_is_too_generic_empty_or_none"
        status: pass
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_is_too_generic_too_short"
        status: pass
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_is_too_generic_ungrounded"
        status: pass
      - kind: unit
        ref: "scripts/nudge/test_nudge_fallback.py#test_is_too_generic_false_for_grounded_clean_message"
        status: pass
    human_judgment: false

duration: 6min
completed: 2026-07-12
status: complete
---

# Phase 03 Plan 2: Deterministic Never-Empty Nudge Fallback Summary

**Stdlib-only `compose_fallback_nudge`/`is_too_generic` pair that guarantees every nudge is non-empty, commit-grounded, and tone-clean even when LLM composition fails or degrades**

## Performance

- **Duration:** 6 min
- **Started:** 2026-07-12T08:42:00Z
- **Completed:** 2026-07-12T08:48:45Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- `compose_fallback_nudge(candidate)` builds a deterministic, non-empty message from the repo short name, (truncated) last commit message, rounded hours inactive, and a commit-grounded next step on the default branch — capped at `MAX_MESSAGE_CHARS` (900).
- `is_too_generic(text, candidate)` gates LLM output: flags empty/None, too-short (<40 chars), ungrounded (repo short name absent), or guilt-toned text so the deterministic fallback is used instead.
- `FORBIDDEN_TONE_WORDS` blocklist (lazy, failure, ashamed, disappointed, slacking, behind, "should have", neglect(ed), abandoned, guilty, embarrassing, unacceptable, "falling behind", "giving up") is enforced in both the composer's output and the generic-detector.
- Full pytest suite (9 tests) passes, locking the contract `scripts/nudge/SKILL.md` (plan 03-01) already references.

## Task Commits

Each task was committed atomically (TDD RED -> GREEN):

1. **Task 1: Write failing tests for nudge_fallback (RED)** - `52c728a` (test)
2. **Task 2: Implement nudge_fallback.py to green (GREEN)** - `a0a1221` (feat)

**Plan metadata:** (this commit) — docs: complete 03-02 plan

## Files Created/Modified
- `scripts/nudge/nudge_fallback.py` - `compose_fallback_nudge`, `is_too_generic`, `FORBIDDEN_TONE_WORDS`, `MAX_COMMIT_CHARS`, `MAX_MESSAGE_CHARS`
- `scripts/nudge/test_nudge_fallback.py` - 9-test pytest suite locking the contract

## Decisions Made
- FORBIDDEN_TONE_WORDS mixes single words and multi-word phrases; matching is plain lowercase substring containment (no regex/word-boundary complexity needed for this small, curated list).
- Both `compose_fallback_nudge` and `is_too_generic` derive the "repo short name" identically (text after the last `/`), keeping the grounding check consistent with what the composer actually emits.
- `hours_inactive` is rounded to the nearest int with Python's default (banker's) rounding for display — acceptable since this is a human-readable approximation, not a precise threshold decision (that boundary lives in check.py's deterministic gate, not here).

## Deviations from Plan

None - plan executed exactly as written. Both tasks matched the plan's behavior bullets and acceptance criteria without requiring auto-fixes.

## Issues Encountered
None.

## User Setup Required

None - no external service configuration required. Module is stdlib-only; pytest is a dev-only ephemeral dependency via `uv run --with pytest`.

## Next Phase Readiness
- `scripts/nudge/nudge_fallback.py` is ready to be imported/invoked by the future `check.py` wiring and is already the target `scripts/nudge/SKILL.md` (plan 03-01) references for its fallback clause — no further plumbing needed from this plan.
- Phase 3 (both plans 03-01 and 03-02) is now complete: the SKILL.md prompt contract and its deterministic fallback safety net both exist. Phase 4 (deploy/ops) can proceed once check.py (Phase 1/2) exists to produce the `candidates[]` this module consumes.
- No blockers.

---
*Phase: 03-context-rich-llm-nudges*
*Completed: 2026-07-12*

## Self-Check: PASSED

- FOUND: scripts/nudge/nudge_fallback.py
- FOUND: scripts/nudge/test_nudge_fallback.py
- FOUND: .planning/phases/03-context-rich-llm-nudges/03-02-SUMMARY.md
- FOUND: commit 52c728a (test RED)
- FOUND: commit a0a1221 (feat GREEN)
