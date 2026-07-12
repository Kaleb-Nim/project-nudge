# Roadmap: Project Nudge

## Overview

Project Nudge starts by proving the whole pipeline end-to-end: a deterministic `check.py` gate script polls GitHub for a tracked repo's activity, persists state atomically, and — when a repo goes stale — fires a real Telegram nudge through a `hermes cron` job. That first vertical slice earns the right to layer on the noise budget (once-per-day, quiet hours), then LLM-composed context-rich content with an encouraging next step, and finally ops hardening: deploy to the always-on Alibaba ECS box under systemd, add an external heartbeat, verify the failure-delivery path, and cap memory so a leak degrades gracefully. Determinism-first, LLM-last, deploy-last — so the core value ("detection and delivery must never silently fail") is provable at every step.

## Phases

**Phase Numbering:**

- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: End-to-End Nudge** - A stale tracked repo produces a real Telegram nudge via a hermes cron job (deterministic, no LLM yet) (completed 2026-07-12)
- [ ] **Phase 2: Deterministic Gating** - Nudges respect the noise budget: at most one per repo per day, waking hours only, all decided in code
- [ ] **Phase 3: Context-Rich LLM Nudges** - Each nudge carries an LLM-written, grounded next step in an encouraging tone
- [ ] **Phase 4: Ops Hardening & ECS Deploy** - The pipeline runs reliably on the always-on ECS box and loudly surfaces its own failures

## Phase Details

### Phase 1: End-to-End Nudge

**Goal**: When a tracked repo goes stale, Kaleb receives a real Telegram nudge — a full deterministic pipeline from config to delivery, running as a hermes cron job.
**Mode:** mvp
**Depends on**: Nothing (first phase)
**Requirements**: TRCK-01, TRCK-02, TRCK-03, STAT-01, STAT-02, NUDG-01, DLVR-01
**Success Criteria** (what must be TRUE):

  1. Kaleb can list a repo (owner/repo) in a config file and the agent checks exactly that repo's GitHub activity via the `pushed_at`/commits signal, authenticated for private repos.
  2. When a tracked repo's last push exceeds the configured threshold (~20h), the agent flags it as stale.
  3. Kaleb receives a Telegram message naming the stale repo, its last commit message, and how long it has been inactive.
  4. Per-repo state (last activity seen, last nudge sent) is written atomically to a JSON file and survives a process restart with no double-fire and no forgotten nudge.
  5. The whole cycle runs unattended as a `hermes cron` job, delivering through the Hermes Telegram gateway.

**Plans**: 3/3 plans complete

Plans:
**Wave 1**

- [x] 01-01-PLAN.md — `check.py` skeleton: config + state load, GitHub two-call default_branch-explicit poller (NUDGE_GITHUB_TOKEN), atomic write-then-rename state (TDD, mocked HTTP)

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 01-02-PLAN.md — staleness threshold from `pushed_at` + deterministic plain-text nudge (repo, last commit subject, hours inactive) + `--no-agent` stdout contract (TDD)

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 01-03-PLAN.md — deploy to `~/.hermes/`, PAT + Telegram pairing, register `hermes cron --no-agent` job, live end-to-end nudge + fail-loud verification

### Phase 2: Deterministic Gating

**Goal**: Nudges stay welcome — the deterministic script sends at most one nudge per repo per day, only during Singapore waking hours, and never wakes the LLM when nothing is stale.
**Mode:** mvp
**Depends on**: Phase 1
**Requirements**: GATE-01, GATE-02, GATE-03
**Success Criteria** (what must be TRUE):

  1. Kaleb receives at most one nudge per repo per calendar day, even if the repo stays stale across many cron ticks.
  2. Nudges only arrive between 9am and 10pm Singapore time, with the timezone handled explicitly (never assuming box-local time is SGT).
  3. When nothing is stale or eligible, the cron tick completes silently — no message, no LLM call, empty script stdout.
  4. Every send/skip decision is made by `check.py` alone and is verifiable by running the script standalone and inspecting its JSON output.

**Plans**: 2 plans

Plans:

- [ ] 02-01: Once-per-day dedup keyed on last-nudge date (SGT), plus explicit UTC→SGT quiet-hours gate with boundary tests
- [ ] 02-02: Gate produces JSON candidates only when a repo passes all gates; empty stdout on quiet ticks (no LLM wake)

### Phase 3: Context-Rich LLM Nudges

**Goal**: Nudges are worth reading — an LLM adds a concrete next step grounded in recent commit context, in a neutral-to-encouraging tone, composing text only for repos the gate already confirmed.
**Mode:** mvp
**Depends on**: Phase 2
**Requirements**: NUDG-02, NUDG-03
**Success Criteria** (what must be TRUE):

  1. Each nudge includes an LLM-written suggested next step grounded in the repo's recent commit context, composed by the Hermes agent from the script's stdout.
  2. Nudge tone reads as neutral-to-encouraging with a concrete action — never guilt or shaming copy.
  3. The LLM runs only after the deterministic gate has confirmed a stale, eligible repo — it composes message text and never decides whether to send.
  4. If LLM output is missing or too generic, a fallback message still delivers the required context and a next step (the nudge is never empty).

**Plans**: 2 plans

Plans:

- [ ] 03-01: `SKILL.md` prompt template — content (commit + hours + next step), tone guardrails, length/format for Telegram
- [ ] 03-02: Hand-written fallback nudge for LLM failure/too-generic output; manual "would I want to read this" review pass

### Phase 4: Ops Hardening & ECS Deploy

**Goal**: The full pipeline runs reliably on the always-on Alibaba ECS box under systemd and loudly surfaces its own failures — heartbeat, failure-delivery, and memory guards guarantee it never silently dies.
**Mode:** mvp
**Depends on**: Phase 3
**Requirements**: OPSR-01, OPSR-02, OPSR-03, DLVR-02
**Success Criteria** (what must be TRUE):

  1. The nudge pipeline runs on the Alibaba ECS box as a systemd-managed Hermes gateway service that starts on boot and auto-restarts on crash.
  2. Every successful cron tick pings an external heartbeat service; if ticks stop (box dead, gateway down, ECS expired), Kaleb is alerted from outside the box.
  3. A cron-run failure (script error, agent/provider crash) still delivers a Telegram failure message rather than dying silently.
  4. The gateway runs under a systemd MemoryMax cap with a swap file configured, so a memory leak degrades gracefully instead of OOM-killing the host.

**Plans**: 3 plans

Plans:

- [ ] 04-01: Deploy to ECS — install Hermes, register `hermes gateway install --system` systemd unit (boot start + auto-restart), migrate cron job
- [ ] 04-02: External heartbeat ping on successful tick + verify Hermes failure-delivery path (DLVR-02) with a forced-failure test
- [ ] 04-03: systemd MemoryMax cap + swap file + nightly low-traffic restart guard against OOM

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. End-to-End Nudge | 3/3 | Complete    | 2026-07-12 |
| 2. Deterministic Gating | 0/2 | Not started | - |
| 3. Context-Rich LLM Nudges | 0/2 | Not started | - |
| 4. Ops Hardening & ECS Deploy | 0/3 | Not started | - |
