# Requirements: Project Nudge

**Defined:** 2026-07-08
**Core Value:** When a tracked project goes stale, Kaleb gets a timely, context-rich Telegram nudge that makes it easy to resume — detection and delivery must never silently fail.

## v1 Requirements

Requirements for initial release. Each maps to roadmap phases.

### Tracking

- [x] **TRCK-01**: User can list tracked GitHub repos in a config file (owner/repo, optional per-repo threshold override), and the agent checks exactly that list
- [x] **TRCK-02**: Agent detects each tracked repo's last activity via the GitHub API `pushed_at` field, authenticated with a fine-grained read-only PAT that works for private repos
- [x] **TRCK-03**: Agent flags a repo as stale when its inactivity exceeds the configured threshold (default ~20 hours)

### State

- [x] **STAT-01**: Agent persists per-repo state (last activity seen, last nudge sent) in a plain JSON file written atomically by the deterministic script — never LLM-curated memory
- [x] **STAT-02**: State survives process restarts and box reboots — no duplicate nudges and no forgotten nudges after a restart

### Gating

- [ ] **GATE-01**: Agent sends at most one nudge per repo per day (dedup keyed on last-nudge timestamp in state)
- [ ] **GATE-02**: Agent only sends nudges between 9am and 10pm Singapore time, with timezone handled explicitly (never assumes box-local time is SGT)
- [ ] **GATE-03**: All staleness/dedup/quiet-hours decisions are made by a deterministic script — the LLM never decides WHETHER to send, only composes message text; when nothing is stale, no LLM call happens

### Nudge

- [x] **NUDG-01**: Nudge includes the repo name, last commit message, and how long the repo has been inactive
- [ ] **NUDG-02**: Nudge includes an LLM-written suggested next step grounded in recent commit context (composed by the Hermes agent from the script's stdout)
- [ ] **NUDG-03**: Nudge tone is neutral-to-encouraging with a concrete next step — never guilt/shaming copy

### Delivery

- [x] **DLVR-01**: Nudges are delivered to Kaleb's Telegram chat via the Hermes Telegram gateway (bot token + approved pairing, `TELEGRAM_HOME_CHANNEL` as cron delivery target)
- [ ] **DLVR-02**: A cron-run failure (script error, agent/provider crash) still produces a Telegram message rather than dying silently (Hermes failure-delivery path verified working)

### Operations

- [ ] **OPSR-01**: The system runs as a `hermes cron` job on the Alibaba ECS box with the Hermes gateway installed as a systemd service that starts on boot
- [ ] **OPSR-02**: Each cron run pings an external heartbeat service (e.g. Healthchecks.io); if runs stop for any reason (box dead, gateway down, ECS expired), Kaleb gets alerted from outside the box
- [ ] **OPSR-03**: The gateway systemd unit has a MemoryMax cap and the box has a swap file, so a memory leak degrades gracefully instead of OOM-killing the host

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Interaction

- **INTR-01**: User can snooze or mark a project done via Telegram commands — trigger: config-file editing becomes a genuine annoyance
- **INTR-02**: User receives a weekly digest of all tracked projects' status — trigger: wanting a low-frequency overview distinct from per-repo nudges

### Operations

- **OPSR-04**: Secondary low-frequency health-check job verifies Telegram delivery itself still works (catches broken token/pairing, which Hermes only logs)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Streaks / gamification / badges | Research: streak framing measurably increases opt-out and invites gaming the metric (auto-fake commits) — opposite of the goal |
| Guilt/shaming nudge copy | Notification-UX research: raises opt-out, turns the reminder into a thing to mute |
| Auto-discovery of repos to track | Defeats the deliberate-commitment mechanic; multiplies noise |
| Local file-change / uncommitted-work detection | Cloud-only agent; push/commit is the domain-standard signal; uncommitted work isn't verifiable progress |
| Interactive bot commands in v1 | Multiplies surface area for a single-user tool; config edit is equally fast (revisit as INTR-01) |
| Team/multi-user features | Single-user self-accountability product |
| Adaptive/ML-tuned reminder timing | Fixed threshold + fixed quiet hours is sufficient; unjustified complexity |
| LLM-driven staleness decisions | Non-determinism causes double/missed sends; deterministic script owns all gating (GATE-03) |

**Noted prerequisite (not a build requirement):** the ECS instance expires **Jul 12, 2026** — renew (ideally auto-renew) before deployment; document in the deployment runbook.

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| TRCK-01 | Phase 1 | Complete |
| TRCK-02 | Phase 1 | Complete |
| TRCK-03 | Phase 1 | Complete |
| STAT-01 | Phase 1 | Complete |
| STAT-02 | Phase 1 | Complete |
| NUDG-01 | Phase 1 | Complete |
| DLVR-01 | Phase 1 | Complete |
| GATE-01 | Phase 2 | Pending |
| GATE-02 | Phase 2 | Pending |
| GATE-03 | Phase 2 | Pending |
| NUDG-02 | Phase 3 | Pending |
| NUDG-03 | Phase 3 | Pending |
| DLVR-02 | Phase 4 | Pending |
| OPSR-01 | Phase 4 | Pending |
| OPSR-02 | Phase 4 | Pending |
| OPSR-03 | Phase 4 | Pending |

**Coverage:**

- v1 requirements: 16 total
- Mapped to phases: 16
- Unmapped: 0 ✓

---
*Requirements defined: 2026-07-08*
*Last updated: 2026-07-08 after roadmap creation (16/16 requirements mapped)*
