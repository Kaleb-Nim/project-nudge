# Project Nudge

## What This Is

An accountability agent that watches Kaleb's chosen GitHub projects and sends context-rich Telegram reminders when one goes untouched for ~20–48 hours. It runs as a Hermes Agent cron job on his always-on Alibaba Cloud ECS instance, so nudges arrive reliably regardless of whether his Mac is on. The goal: stop the start-many-finish-none pattern and actually ship the projects he's committed to.

## Core Value

When a tracked project goes stale, Kaleb gets a timely, context-rich Telegram nudge that makes it easy to resume — detection and delivery must never silently fail.

## Requirements

### Validated

Validated in Phase 1: End-to-End Nudge (2026-07-12 — live nudge delivered to Telegram and human-confirmed):

- [x] Maintain a manual config list of tracked GitHub repos (deliberate commitment, no auto-tracking noise) — deployed config tracks project-nudge, overlay-notes, nim-kaleb
- [x] Detect inactivity via GitHub commit/push activity (GitHub API is the source of truth for "touched") — two-call `default_branch`-explicit REST pattern, private-repo auth proven
- [x] Trigger a nudge when a tracked repo crosses the ~20-hour inactivity threshold — real nudges fired for two genuinely stale repos; fresh repo correctly silent
- [x] Send nudges through Telegram via Hermes (`hermes cron` `--no-agent` `--deliver telegram`, job `d2d6d06e869e`) — delivery, silence, and fail-loud paths all proven live
- [x] Persist per-project state so reminders survive restarts — atomic write-then-rename `state.json` with real GitHub data (note: "never double-fire" once-per-day gate is Phase 2 scope)

### Active

- [ ] Nudges are context-rich: last commit message, time inactive, and an LLM-written suggested next step (last commit + hours inactive done in Phase 1; LLM next step is Phase 3)
- [ ] Rate-limit to at most one reminder per project per day, respecting quiet hours (nudges only ~9am–10pm SGT) — Phase 2
- [ ] Run as a `hermes cron` job on the Alibaba ECS instance (Singapore, 43.106.3.158) — Phase 4 (currently runs locally on the Mac; gateway not started, so no unattended fires)

### Out of Scope

- Local file-change detection — agent runs in the cloud; GitHub activity is the agreed signal, uncommitted work doesn't count as "touched"
- Interactive Telegram bot commands (snooze, mark done, add/remove from chat) — v1 is one-way nudges; tracked list is edited in config
- Auto-detecting which projects to track — manual list keeps commitment deliberate and avoids noise
- Standalone Bun/TypeScript service — superseded by the "Hermes does everything" decision; helper scripts may still exist inside the skill
- Tracking non-GitHub work (docs, design, coursework) — v1 is repo-centric

## Context

- Kaleb starts many projects (see ~/Documents/GitHub — dozens of active repos) and abandons them for the next shiny thing. This agent is self-accountability infrastructure.
- **Hermes Agent v0.17.0** is the chosen runtime (installed locally at `~/.hermes`, CLI `hermes`). Relevant primitives: `hermes cron` (scheduled agent jobs), `hermes send` (script/cron message delivery), Telegram gateway integration, built-in LLM access, skills system.
- Deployment target: **Alibaba Cloud ECS** instance `i-t4namf57eunhdompn4ji` ("launch-advisor-20260412"), Singapore, 2 vCPU / 1 GiB RAM, public IP 43.106.3.158, running. Hermes must be installed + configured there (it currently exists only on the Mac).
- ⚠️ The ECS instance shows **expiration Jul 12, 2026** — renewal (ideally auto-renew) is a hard prerequisite for "always-on".
- GitHub account: Kaleb-Nim. Tracked repos may be private → needs a GitHub token with repo read access.
- Telegram: Hermes' Telegram gateway needs a bot token + pairing to Kaleb's chat on the ECS install.
- User timezone: Singapore (SGT).

## Constraints

- **Runtime**: Hermes Agent ("Hermes does everything") — detection, staleness decision, message composition, and Telegram delivery all happen inside a Hermes cron job/skill. No separate always-on service.
- **Infrastructure**: Alibaba ECS instance (2 vCPU / 1 GiB) — modest box; Hermes install must fit in 1 GiB RAM.
- **Tooling preference**: Bun > npm, uv > pip for any helper scripting (Hermes itself is Python).
- **Signal**: GitHub API only for activity detection — works when the Mac is off.
- **Noise budget**: Max one nudge per project per day, quiet hours respected — reminders must stay welcome, not become ignorable spam.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| GitHub commits/pushes as the activity signal | Works with cloud deployment; deliberate — uncommitted work doesn't count as progress | — Pending |
| Deploy on existing Alibaba ECS instance | Already paid for and always-on; no new infra | — Pending |
| Hermes Agent does everything (cron + detection + composition + Telegram) | Least code; Hermes already provides scheduling, LLM, and Telegram gateway | — Pending |
| Context-rich, LLM-written nudges | A nudge that suggests the next step gets acted on; a bare "you're slacking" gets ignored | — Pending |
| Manual tracked-projects config list | Tracking is a commitment device — adding a repo should be deliberate | — Pending |
| Once-per-day max, quiet hours 9am–10pm SGT | Keep nudges welcome; spam gets muted and defeats the purpose | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-07-12 after Phase 1 completion (end-to-end nudge proven live)*
