# OpenArena Submission — BUIDL_OPC_SG_0712 (BUIDL_QUESTS 2026)

Exact field contents entered on https://openarena.to/en/submit (Classic form).
Status: filled, **not yet submitted** — confirmation checkbox and REVIEW_AND_SUBMIT pending.

## 01 · Submitter

**Your Name**
Kaleb Nim

**Your Contact(s)**
kaleb.nim@gmail.com, GitHub: Kaleb-Nim

## 02 · Project

**Project Name**
Project Nudge

**Official Website**
*(blank — candidate: the explainer page once shared: https://claude.ai/code/artifact/e3d7c256-6310-496b-b7a0-964688e73be5)*

**GitHub Repository for Review**
https://github.com/Kaleb-Nim/project-nudge

## 03 · Competition Materials

**Project Introduction**
Project Nudge is an AI accountability agent that watches the GitHub projects you have committed to and sends context-rich Telegram nudges when one goes untouched for ~20+ hours. It runs as a Hermes Agent cron job on an always-on Alibaba Cloud ECS instance, polling the GitHub API for real commit/push activity, so detection works even when your laptop is off. Each nudge names the stale repo, its last commit message, how long it has been inactive, and an LLM-written concrete next step to make resuming effortless. Built for indie developers and serial project-starters who start many repos and finish none.

**Project Logo URL** — *(blank)*

**Pitch Deck** — *(blank)*

**Official Twitter / X** — *(blank)*

**Official Discord** — *(blank)*

**Official Telegram** — *(blank)*

**Primary Contact Person, Email, Position**
Kaleb Nim, kaleb.nim@gmail.com, Founder & Developer

**Secondary Contact Person, Email, Position** — *(blank)*

**Core Team Members' Background**
Solo project by Kaleb Nim (GitHub: Kaleb-Nim), a Singapore-based software engineer who builds AI agent infrastructure and automation tooling. Responsible for the full stack: agent architecture, deterministic gating logic, GitHub API integration, Telegram delivery via the Hermes Agent runtime, and cloud deployment/ops on Alibaba ECS.

**Demo Video Link** — *(blank — record per `docs/PITCH_VIDEO.md`, then add)*

**Project Innovation (Related to AI)**
The agent uses a determinism-first, LLM-last architecture: a deterministic gate script polls GitHub, decides staleness, enforces the noise budget (max one nudge per repo per day, quiet hours 9am-10pm SGT), and only then wakes the LLM. The LLM (via the Hermes Agent runtime) owns only what it is uniquely good at: composing a context-rich, encouraging nudge with a concrete suggested next step grounded in the repo's recent commit history. This split means the AI never decides WHETHER to message you (so it can never spam or double-fire), but every message you do get is personalized, grounded, and actionable - turning a dumb cron reminder into an agent that actually helps you resume work.

**Pain Point Solved**
The start-many-finish-none pattern: developers (especially indie hackers and students) start dozens of side projects and silently abandon them for the next shiny thing. Generic to-do reminders fail because they are context-free and easy to ignore, and habit apps do not know what you actually did. Project Nudge uses real GitHub activity as ground truth for progress and makes abandonment visible within a day - with a nudge that lowers the friction of resuming (last commit context + suggested next step) instead of just guilt-tripping. For serial project-starters this is the difference between shipping and a graveyard of half-finished repos.

**Current Development Progress**
Phase 1 of 4 is complete and proven live end-to-end: a tested deterministic pipeline (config -> GitHub REST poller with private-repo auth -> staleness detection -> atomic JSON state -> real Telegram nudge delivered through a hermes cron job), with a test suite, deploy script, and runbook. Upcoming milestones: Phase 2 - deterministic noise gating (once-per-day dedup, SGT quiet hours); Phase 3 - LLM-composed context-rich nudges with a grounded next step and a hand-written fallback; Phase 4 - ops hardening and deployment to the always-on Alibaba ECS box (systemd service, external heartbeat, failure-delivery alerts, memory caps).

**Expected Revenue Sources**
Freemium SaaS for accountability-as-a-service: free tier tracks 1-2 repos with daily nudges; paid tier (~USD 5-10/month) adds unlimited repos, custom thresholds and quiet hours, richer LLM coaching, and team/cohort accountability (nudges visible to an accountability partner). Later: a hosted multi-tenant version so users need zero infrastructure, and B2B plans for bootcamps and dev communities that want cohort-wide shipping accountability. Costs stay near-zero per user (GitHub API polling + one LLM call per nudge), so unit economics are sustainable from the first paying user.

## 04 · Confirm & Submit

- [ ] "I confirm the submission information is accurate and agree to the event rules" — **not checked yet**
- [ ] REVIEW_AND_SUBMIT — **not clicked yet**

## Pre-submit checklist

- [x] Repo made public
- [x] Draft PR #1 open (Phase 1 code + README → main): https://github.com/Kaleb-Nim/project-nudge/pull/1
- [ ] Merge PR #1 so judges see code on main
- [ ] Record demo video (`docs/PITCH_VIDEO.md`) → fill Demo Video Link
- [ ] Share explainer artifact → fill Official Website
- [ ] Check confirmation box + submit
