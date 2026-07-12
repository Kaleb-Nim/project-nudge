---
phase: 01-end-to-end-nudge
plan: 03
status: complete
subsystem: infra
tags: [hermes, cron, telegram, github-pat, deployment, no-agent, runbook]

# Dependency graph
requires:
  - phase: 01-end-to-end-nudge (Plan 01-01)
    provides: "src/check.py config/state I/O, GitHub two-call poller, atomic state persistence"
  - phase: 01-end-to-end-nudge (Plan 01-02)
    provides: "Staleness decision (pushed_at + threshold), format_nudge plain-text contract, main() empty/non-empty stdout + exit-code contract"
provides:
  - "scripts/deploy-local.sh — idempotent deploy of src/check.py + config template into ~/.hermes/scripts/project-nudge/ (never clobbers an existing real config.json; appends NUDGE_CONFIG_PATH/NUDGE_STATE_PATH overrides to ~/.hermes/.env idempotently)"
  - "docs/RUNBOOK.md — deploy, cron registration, local test, force-a-nudge/silence/fail-loud recipes, multi-repo config, Phase-2 gating caveat, gateway-required-for-scheduled-fires note, diagnostics"
  - "Registered hermes cron job d2d6d06e869e (project-nudge, every 30m, --no-agent, --deliver telegram)"
  - "Deployed runtime artifacts: ~/.hermes/scripts/project-nudge/{check.py,config.json,state.json}; NUDGE_GITHUB_TOKEN in ~/.hermes/.env"
affects: ["Phase 2 (once-per-day/quiet-hours gating consumes state.json's last_nudge_* fields)", "Phase 4 (ECS deployment reuses the same deploy/runbook pattern)"]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Live verification always via the cron path (hermes cron run <job_id>), never a bare python3 shell run — only the cron path exercises Hermes' sanitized subprocess env (GITHUB_TOKEN stripped, NUDGE_GITHUB_TOKEN passed through)"
    - "Deployed config.json is the live artifact; the repo's config/config.example.json remains a single-repo template — deploy script never overwrites a hand-edited deployed config"
    - "Multi-repo tracking is pure config: one repos[] entry per repo, per-repo stale_hours override with default_stale_hours fallback; no code change needed to add/remove repos"

key-files:
  created: []
  modified:
    - docs/RUNBOOK.md
    - "~/.hermes/scripts/project-nudge/config.json (runtime, outside repo)"

key-decisions:
  - "Scope expanded mid-plan by the user: track three repos (project-nudge, overlay-notes, nim-kaleb) instead of one. Deployed config updated; repo's committed example stays single-repo as a minimal template, with multi-repo usage documented in RUNBOOK.md instead"
  - "creator-analytics was requested but SKIPPED — no repo with that name (or any creator/analytic match) exists under the Kaleb-Nim account. Add it to the deployed config.json later once the correct repo name is known; config-only change, no code"
  - "Real-threshold verification replaced the planned stale_hours-0 forcing: overlay-notes (~98h) and nim-kaleb (~97h) were genuinely stale at the real 20h threshold, so the forced-nudge recipe was unnecessary — the live nudge test ran at production settings"
  - "Fail-loud evidence cited from the earlier live run (2026-07-12 15:10:52 missing-token run → exit 1 → Telegram error alert, human-confirmed) rather than re-breaking a now-working environment"

patterns-established:
  - "Pattern: silence testing via temporarily huge stale_hours (100000) then restore — safer than deleting repos from config because it exercises the identical code path with all repos still fetched and state still written"

requirements-completed: [DLVR-01, TRCK-02]

coverage:
  - id: D1
    description: "check.py deployed under ~/.hermes/scripts/project-nudge/ with a real config.json and registered as a --no-agent hermes cron job delivering to telegram"
    requirement: "DLVR-01"
    verification:
      - kind: command
        ref: "bash scripts/deploy-local.sh && test -f ~/.hermes/scripts/project-nudge/check.py && test -f ~/.hermes/scripts/project-nudge/config.json (DEPLOY_OK)"
        status: pass
      - kind: command
        ref: "hermes cron list → d2d6d06e869e project-nudge, every 30m, no-agent, deliver telegram"
        status: pass
    human_judgment: false
  - id: D2
    description: "A live cron run at REAL thresholds (stale_hours 20) delivers a real Telegram nudge naming each stale repo, its last commit subject, and hours inactive — with the fresh repo silent"
    requirement: "DLVR-01"
    verification:
      - kind: command
        ref: "hermes cron run d2d6d06e869e → exit 0; output log 2026-07-12_15-37-40.md contains overlay-notes (98h) + nim-kaleb (97h) blocks, no project-nudge line"
        status: pass
      - kind: human
        ref: "User visually confirmed in Telegram: message arrived with exactly the two entries (commit subjects rendered cleanly incl. periods/dashes/brackets/#), no project-nudge line"
        status: pass
    human_judgment: true
  - id: D3
    description: "NUDGE_GITHUB_TOKEN authenticates real (including private-repo) GitHub reads through the sanitized cron subprocess env"
    requirement: "TRCK-02"
    verification:
      - kind: command
        ref: "state.json after the cron-path run holds real last_seen_sha + last_activity_at for the private repo Kaleb-Nim/project-nudge (sha 1a5578c…, 2026-07-12T07:27:35Z) and both public repos"
        status: pass
    human_judgment: false
  - id: D4
    description: "Empty stdout sends nothing (silent tick); a non-zero exit delivers a visible Hermes error alert — the pipeline never fails silently"
    requirement: "DLVR-01"
    verification:
      - kind: command
        ref: "Silence test: stale_hours 100000 for all repos → hermes cron run → exit 0, output log 2026-07-12_15-38-05.md status 'silent (empty output)'"
        status: pass
      - kind: human
        ref: "User confirmed NO Telegram message arrived for the silence-test run; fail-loud confirmed earlier this session (15:10:52 missing-token run → exit 1 → Telegram error alert received)"
        status: pass
    human_judgment: true
  - id: D5
    description: "Commit subjects containing Telegram-reserved characters deliver successfully"
    requirement: "DLVR-01"
    verification:
      - kind: human
        ref: "Delivered nudge quoted real subjects containing (, ), /, #, -, . ('test(04): verification (3/4 code-verified)…', 'Merge pull request #4 from Kaleb-Nim/feat/seo-kaleb-nim') — user confirmed clean rendering, no can't-parse-entities failure"
        status: pass
    human_judgment: true
---

# Phase 01 Plan 03: Hermes Cron Wiring + Live End-to-End Nudge Summary

**The full pipeline is live: a registered `project-nudge` --no-agent Hermes cron job read three real GitHub repos (one private) through the sanitized cron env and delivered a real Telegram nudge naming the two genuinely stale repos with commit subject + hours inactive, stayed silent when nothing was stale, and alerted loudly on failure.**

## Performance

- **Duration:** multi-session (three checkpoints: PAT/pairing human-action, PAT-scope blocker, final human-verify)
- **Completed:** 2026-07-12
- **Tasks:** 3 (1 auto, 1 human-action checkpoint, 1 human-verify checkpoint)
- **Files modified (repo):** 3 (scripts/deploy-local.sh, docs/RUNBOOK.md ×2 commits)

## Accomplishments

- `scripts/deploy-local.sh` — idempotent deploy: refreshes `check.py`, creates `config.json` from the template only if absent (never clobbers), and idempotently appends `NUDGE_CONFIG_PATH`/`NUDGE_STATE_PATH` overrides to `~/.hermes/.env` (the deployed layout has no `src/` level, so `check.py`'s default path resolution needs the overrides — documented as a known quirk in the RUNBOOK).
- `docs/RUNBOOK.md` — full operational doc: prerequisites (token naming rule, pairing), deploy, exact cron-create command, local test commands, force-a-nudge / silence / fail-loud recipes, multi-repo config shape, the Phase-2 gating caveat, the gateway-required-for-scheduled-fires note, diagnostics, and the repo's GitHub remote (https://github.com/Kaleb-Nim/project-nudge).
- Registered cron job `d2d6d06e869e`: `project-nudge`, `every 30m`, `--no-agent`, `--script project-nudge/check.py`, `--deliver telegram`.
- **Live end-to-end proof at real thresholds** (no forcing needed): `hermes cron run d2d6d06e869e` with `stale_hours: 20` delivered a Telegram message containing exactly two nudge blocks — `Kaleb-Nim/overlay-notes` (98h, subject `test(04): verification (3/4 code-verified) + persist human-verify UAT for real-site loop gate`) and `Kaleb-Nim/nim-kaleb` (97h, subject `Merge pull request #4 from Kaleb-Nim/feat/seo-kaleb-nim`) — with the fresh `project-nudge` repo correctly absent. Human-confirmed receipt and clean rendering despite periods/dashes/brackets/`#` in the subjects.
- **Private-repo auth proven through the cron path**: `state.json` holds real `last_seen_sha` + `last_activity_at` for all three repos, including the private `project-nudge` — the fine-grained `NUDGE_GITHUB_TOKEN` passed through Hermes' env sanitizer and authenticated live reads.
- **Silence contract proven**: with `stale_hours` temporarily at 100000 for all repos, the run exited 0 with output status `silent (empty output)` and the user confirmed no Telegram message arrived. Config restored to `stale_hours: 20` afterward.
- **Fail-loud contract proven** (earlier this session, cited rather than re-broken): the 2026-07-12 15:10:52 run with a missing token exited 1 with a clear stderr message and delivered a visible Hermes error alert to Telegram (output log `~/.hermes/cron/output/d2d6d06e869e/2026-07-12_15-10-52.md`).

## Task Commits

1. **Task 1: Deploy script + runbook; stage check.py and real config into ~/.hermes**
   - `1a5578c` feat(01-03): add deploy script and runbook; stage check.py to ~/.hermes
2. **Task 2: Fine-grained GitHub PAT + Telegram pairing** (human-action checkpoint — runtime credentials only, no repo commit; user confirmed `NUDGE_GITHUB_TOKEN` in `~/.hermes/.env` and pairing smoke test received)
3. **Task 3: Cron registration + live verification** (human-verify checkpoint)
   - `abe9bbf` docs(01-03): document multi-repo tracking, no-daily-gate caveat, gateway note

**Plan metadata:** (this SUMMARY.md's commit)

## Files Created/Modified

- `scripts/deploy-local.sh` (Task 1) — deploy script, `set -euo pipefail`, idempotent.
- `docs/RUNBOOK.md` (Tasks 1 + 3) — operational runbook; extended in Task 3 with multi-repo config, repeated-nudge caveat, and gateway note.
- Runtime (outside repo): `~/.hermes/scripts/project-nudge/check.py` (deployed copy), `config.json` (three tracked repos, stale_hours 20), `state.json` (real GitHub data for all three), `NUDGE_GITHUB_TOKEN` + path overrides in `~/.hermes/.env`, cron job `d2d6d06e869e`.

## Decisions Made

- **Scope expansion (user-directed):** track three repos — `project-nudge` (private), `overlay-notes`, `nim-kaleb` — instead of the original one. Deployed `config.json` is the live artifact; the committed `config/config.example.json` stays a minimal single-repo template with multi-repo usage documented in RUNBOOK.md.
- **`creator-analytics` skipped:** the user also asked for it, but no repo with that (or any similar) name exists under the `Kaleb-Nim` account. Once the correct repo name is known, add one `repos[]` entry to `~/.hermes/scripts/project-nudge/config.json` — config-only, no code change.
- **Real-threshold verification instead of stale_hours-0 forcing:** two tracked repos were genuinely stale (~98h/~97h against a 20h threshold), so the live nudge test ran at production settings — stronger evidence than a forced run.
- **Fail-loud evidence cited, not re-created:** the earlier missing-token run (15:10:52) already proved exit-1 → Telegram error alert live; re-breaking a working `.env` to reprove it carried risk with no added confidence.

## Deviations from Plan

### User-directed scope changes (not auto-fix rules)

**1. Multi-repo tracking (3 repos instead of 1)**
- **Found during:** Task 3 (fourth continuation; user request relayed by orchestrator)
- **Change:** deployed `config.json` now tracks project-nudge, overlay-notes, nim-kaleb (stale_hours 20 each); RUNBOOK.md documents the multi-repo shape
- **Files modified:** `~/.hermes/scripts/project-nudge/config.json` (runtime), `docs/RUNBOOK.md`
- **Commit:** `abe9bbf` (RUNBOOK)

**2. creator-analytics not added**
- **Found during:** Task 3 — the repo does not exist under the user's account (orchestrator verified via gh, all creator/analytic name matches checked)
- **Resolution:** skipped; documented in RUNBOOK.md as a future config-only addition

**3. Verification recipe adjusted**
- Forced-nudge (stale_hours 0) step replaced by a real-threshold run (two repos genuinely stale); silence test used stale_hours 100000 instead of "repo fresh at 20h" since two repos are legitimately stale at 20h; fail-loud cited from the existing 15:10:52 evidence. All five acceptance criteria remain covered.

### Blocker resolved mid-plan
A PAT-scope blocker (HTTP 404 on the private repo — fine-grained PAT initially not granted access to it) paused the plan at an earlier checkpoint; the user corrected the PAT's Repository access and the private-repo read then succeeded through the cron path.

## Known Limitations (documented, expected)

- **No once-per-day gate (Phase 2 scope):** `check.py` re-nudges every tick a repo stays stale. At the registered 30-minute schedule with a live gateway, a stale repo re-nudges every 30 minutes. `state.json` already carries the `last_nudge_attempted_at` / `last_nudge_date_sgt` fields Phase 2's gate will enforce. Documented in RUNBOOK.md.
- **Gateway not running locally:** scheduled fires require `hermes gateway install` / `hermes gateway run`; all Phase 1 verification used the synchronous `hermes cron run <job_id>` path, which works without the gateway. Documented in RUNBOOK.md. Always-on scheduling is the ECS deployment's job (Phase 4).

## Issues Encountered

- Initial fine-grained PAT lacked Repository access to the private repo → HTTP 404 through the cron path → checkpoint → user fixed the PAT scope → resolved. (The fail-loud contract turned this misconfiguration into a visible Telegram error alert rather than silence — the contract working as designed.)

## User Setup Required

None remaining. `NUDGE_GITHUB_TOKEN` (fine-grained, read-only, correctly scoped) is in `~/.hermes/.env` (0600); Telegram pairing is confirmed; the cron job is registered. To make scheduled (unattended) fires happen locally, run `hermes gateway install` — optional for Phase 1, required for Phase 4's ECS deployment.

## Next Phase Readiness

- Phase 1's end-to-end goal is proven live: detection → staleness decision → nudge composition → Telegram delivery, with silent-when-fresh and loud-on-failure both human-confirmed. DLVR-01 and TRCK-02 (private-repo auth) are covered.
- Phase 2 (once-per-day gate + quiet hours) has its state fields already persisted per repo in `state.json` and the repeated-nudge behavior explicitly documented as the gap it closes.
- `creator-analytics` can be added to the deployed config as a one-line entry once the correct repo name is confirmed.
- No blockers.

---
*Phase: 01-end-to-end-nudge*
*Completed: 2026-07-12*

## Self-Check: PASSED

All repo artifacts verified present on disk (scripts/deploy-local.sh, docs/RUNBOOK.md, this SUMMARY.md). All runtime artifacts verified present (~/.hermes/scripts/project-nudge/check.py, config.json with 3 tracked repos, state.json with real data). Both task commit hashes verified in git log (1a5578c, abe9bbf). `hermes cron list` shows the project-nudge job registered.
