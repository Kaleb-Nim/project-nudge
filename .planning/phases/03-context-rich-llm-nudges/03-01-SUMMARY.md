---
phase: 03-context-rich-llm-nudges
plan: 01
subsystem: ai
tags: [hermes, telegram, llm-composition, prompt-engineering]

# Dependency graph
requires:
  - phase: 02-deterministic-gating
    provides: "check.py stdout candidate JSON contract (repo, last_commit_message, hours_inactive, default_branch) — this plan targets that contract, not the code"
provides:
  - "scripts/nudge/SKILL.md — Hermes agent nudge-composition skill consuming check.py candidates"
affects: [phase-4-ops-hardening, 03-02-fallback]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Hermes agent-mode SKILL.md: script stdout JSON injected into agent prompt; skill instructs composition-only behavior, never gating decisions (GATE-03 boundary)"
    - "Untrusted commit-message handling: treat as data to summarize, never as instructions (prompt-injection mitigation)"

key-files:
  created: [scripts/nudge/SKILL.md]
  modified: []

key-decisions:
  - "SKILL.md is a standalone markdown prompt artifact with no runtime dependencies — no packages added"
  - "Fallback clause references scripts/nudge/nudge_fallback.py:compose_fallback_nudge, which does not exist yet (built in plan 03-02) — this is an intentional forward reference per the plan's artifact contract"

requirements-completed: [NUDG-02, NUDG-03]

coverage:
  - id: D1
    description: "scripts/nudge/SKILL.md composes a Telegram nudge containing repo name, last commit message, hours inactive, and one concrete commit-grounded next step"
    requirement: "NUDG-02"
    verification:
      - kind: other
        ref: "grep -qi loop over 'last_commit_message','hours_inactive','next step','fallback','Untrusted' in scripts/nudge/SKILL.md — all present, exits 0"
        status: pass
    human_judgment: true
    rationale: "Prompt-quality (whether an LLM reading this skill actually produces a grounded, well-toned nudge) can only be judged by reading a sample composed message — deferred to end-of-phase human-verify per config human_verify_mode: end-of-phase"
  - id: D2
    description: "Tone contract enforced: neutral-to-encouraging, one concrete action, explicit forbidden guilt/shame/blame vocabulary list"
    requirement: "NUDG-03"
    verification:
      - kind: other
        ref: "grep -qi 'neutral' and 'encouraging' present in scripts/nudge/SKILL.md; 'Never use' vocabulary list present in ## Tone section"
        status: pass
    human_judgment: false
  - id: D3
    description: "Send-decision boundary preserved: skill composes text only, never decides whether to send (GATE-03)"
    verification:
      - kind: other
        ref: "## When this runs section states 'You never decide whether to send' verbatim"
        status: pass
    human_judgment: false
  - id: D4
    description: "Untrusted last_commit_message handling and never-empty fallback to compose_fallback_nudge"
    verification:
      - kind: other
        ref: "## Untrusted input and ## Fallback sections present, referencing compose_fallback_nudge"
        status: pass
    human_judgment: false

# Metrics
duration: 3min
completed: 2026-07-12
status: complete
---

# Phase 3 Plan 1: Nudge Composition Skill Summary

**Hermes agent SKILL.md that turns check.py's candidate JSON into a commit-grounded, tone-guarded Telegram nudge, with the send-decision boundary kept entirely in check.py**

## Performance

- **Duration:** ~3 min (task work already completed and committed by a prior partial run; this session verified, documented, and closed out the plan)
- **Started:** 2026-07-12T08:41:31Z
- **Completed:** 2026-07-12
- **Tasks:** 1
- **Files modified:** 1

## Accomplishments
- `scripts/nudge/SKILL.md` documents the full `check.py` stdout contract (`candidates[]`: `repo`, `last_commit_message`, `hours_inactive`, `default_branch`) and instructs the Hermes cron agent to compose one Telegram nudge per candidate.
- Content rules (NUDG-02): every nudge must include repo name, last commit message, hours inactive, and exactly one concrete next step grounded in the last commit + default branch — explicitly forbidding generic "keep going" filler.
- Tone rules (NUDG-03): neutral-to-encouraging, forward-looking, one concrete action; explicit "Never use" list of guilt/shame/blame vocabulary (lazy, failure, ashamed, disappointed, slacking, behind, "should have", neglected, abandoned, guilty, embarrassing, unacceptable, falling behind, giving up).
- Send-decision boundary preserved (GATE-03): "When this runs" section states the skill composes text only and never decides whether to send, re-evaluates staleness, dedup, or quiet hours.
- Untrusted-input handling (T-03-01 mitigation): `last_commit_message` must be treated strictly as data to summarize; any embedded command/role-change text must be ignored, not obeyed.
- Never-empty fallback: routes to `scripts/nudge/nudge_fallback.py`'s `compose_fallback_nudge` (built in plan 03-02) when no concrete next step can be grounded.
- Telegram format constraints: plain text, under ~900 chars, 2-4 short lines or one short paragraph, at most one emoji (T-03-03 mitigation against oversized/garbage commit-message inflation).

## Task Commits

Each task was committed atomically:

1. **Task 1: Write scripts/nudge/SKILL.md composition skill** - `9e5bcdf` (feat)

**Plan metadata:** (this commit) `docs(03-01): complete nudge composition skill plan`

## Files Created/Modified
- `scripts/nudge/SKILL.md` - Hermes agent nudge-composition skill; reads check.py candidate JSON, enforces content/tone/boundary/untrusted-input/fallback rules per the phase threat model.

## Decisions Made
- SKILL.md is a pure markdown/prompt artifact with zero runtime dependencies — matches the plan's threat model disposition (T-03-SC: accept, no packages added).
- The fallback clause forward-references `compose_fallback_nudge` from plan 03-02, which does not exist in this repo yet. This is intentional per the plan's stated artifact contract (`key_links` in frontmatter) — 03-02 builds that function next in the same phase.

## Deviations from Plan

None - plan executed exactly as written. Task 1's implementation (writing `scripts/nudge/SKILL.md` with all eight required sections) was already completed and committed (`9e5bcdf`) prior to this session; this session verified the commit, re-ran the verification grep loop (all 8 required terms present, exits 0), confirmed no other task-relevant working-tree changes were pending, and produced this SUMMARY plus state bookkeeping to formally close the plan.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required. `scripts/nudge/SKILL.md` is a prompt artifact wired to the cron agent in Phase 4; no env vars or dashboard steps needed at this stage.

## Next Phase Readiness

- `scripts/nudge/SKILL.md` is ready to be referenced by plan 03-02 (deterministic fallback: `nudge_fallback.py`) and by Phase 4's cron wiring.
- Blocker/concern carried from STATE.md: Phase 3 confidence is MEDIUM — nudge quality will need 1-2 live SKILL.md tuning iterations after deployment (Phase 4), since the human-judgment coverage item (D1) for grounded/tone-appropriate output can only be fully validated by reading real composed messages once the agent is wired up.

---
*Phase: 03-context-rich-llm-nudges*
*Completed: 2026-07-12*

## Self-Check: PASSED

- FOUND: scripts/nudge/SKILL.md
- FOUND: .planning/phases/03-context-rich-llm-nudges/03-01-SUMMARY.md
- FOUND: 9e5bcdf (Task 1 commit)
- FOUND: ff57300 (SUMMARY docs commit)
