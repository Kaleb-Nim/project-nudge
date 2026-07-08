# Feature Research

**Domain:** Personal GitHub-activity accountability / staleness-nudge bot (single-user, Telegram delivery, Hermes cron)
**Researched:** 2026-07-08
**Confidence:** MEDIUM (web-search-only sources, cross-checked across multiple independent products; no primary vendor docs)

## Feature Landscape

### Table Stakes (Users Expect These)

Features every credible accountability/reminder tool in this space has. Missing any of these makes the bot feel broken or untrustworthy — Kaleb will stop believing the nudges are real.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Reliable staleness detection via a single source of truth | Every tool surveyed (actions/stale, stale-repos, streak trackers) defines "active" as "pushed within N days" — a single unambiguous signal, not a vibe | LOW | PROJECT.md already locks this to GitHub push/commit API — correct choice, matches industry norm |
| Configurable/explicit tracked-item list | GitHub's own stale-repos action and every streak tool operate over an explicit repo scope (org repos, or the user's account), not silent auto-discovery of "everything" | LOW | PROJECT.md already specifies manual config list — matches the "deliberate commitment" pattern seen in Beeminder (you explicitly create a goal, it doesn't auto-track your life) |
| Scheduled/cron-based check, not just event webhooks | actions/stale, stale-repos, and Contribution Streak Maintainer all run on a schedule (daily/monthly cron) rather than reacting to push events in real time — polling is the standard, proven pattern for staleness | LOW | Matches Hermes cron approach already chosen |
| One clear "you are stale" signal per tracked item | All tools reduce to a binary: stale or not-stale, past the threshold or not. No product surveyed does fuzzy/probabilistic staleness | LOW | Keep detection logic simple — this is a solved, low-complexity problem domain |
| Rate limiting to avoid duplicate/repeat pings for the same stale state | Streak/habit bots that don't do this get flagged as spammy; actions/stale explicitly resets/limits re-notification until state changes | LOW-MEDIUM | PROJECT.md's "max 1/project/day" requirement is table stakes, not a differentiator — every serious tool in this space has *some* de-dupe logic |
| Quiet hours / time-of-day awareness | Headspace and other reminder products explicitly suppress notifications outside acceptable hours; this is treated as baseline hygiene, not innovation, in every notification-UX source reviewed | LOW | PROJECT.md's 9am–10pm SGT window matches this baseline expectation |
| Persistent state across restarts (no double-fire, no amnesia) | Every credible scheduled-check tool needs to remember "last seen activity" / "last notification sent" — this is assumed infrastructure, not a feature users notice unless it's missing (then it's very noticeable: duplicate or missing nudges break trust) | LOW-MEDIUM | PROJECT.md already requires this; treat as non-negotiable plumbing |
| Delivery to where the user already is (chat app, not a new app to check) | Telegram/habit-bot research: bots that live in the user's existing message flow have "higher engagement rates" than a dashboard you must remember to open | LOW | Telegram delivery is already the chosen channel — correct per research |

### Differentiators (Competitive Advantage)

These are not required by the domain, but directly serve Project Nudge's Core Value ("makes it easy to resume") and are where this bot should actually try to win, versus the mostly-dumb streak trackers surveyed.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Context-rich nudge content (last commit message + time inactive + LLM-suggested next step) | None of the streak trackers or GitHub Actions stale-detectors surveyed do this — they are pure "you broke your streak" or "issue is stale" pings with zero resumption context. Async-standup bots (Gitmore, Kollabe) are the closest analog: they read commit/PR metadata and generate an AI summary of "what happened" — but for a *team*, not as a personal resume-prompt. Adapting that "read git activity, generate an AI digest" pattern into a single-user "here's where you left off, here's what to do next" nudge is the single biggest lever this project has for actually getting nudges acted on | MEDIUM | Requires: fetch last commit (message, diff stat, files touched) + prompt an LLM (Hermes' built-in LLM access) for a short "suggested next step." This is the direct implementation of PROJECT.md's stated differentiator — treat as the flagship feature, not a nice-to-have |
| Per-repo independent staleness clocks | Beeminder-style: each goal/repo has its own line/threshold, not one global "you've been idle" alert. This is required for "single nudge per project per day" to be meaningful across a multi-repo tracked list | LOW-MEDIUM | Falls naturally out of per-project state persistence already required |
| Tone calibration (encouraging, not shaming) | Notification-fatigue research is explicit: guilt/negative-reinforcement nudges have measurably higher opt-out/ignore rates once the underlying activity becomes "a chore to avoid failure" rather than something wanted. An LLM-composed nudge can vary tone/wording run-to-run (avoiding staleness of the message itself) while staying encouraging | LOW-MEDIUM | Cheap to do since messages are already LLM-generated for the "next step" — just needs an explicit prompt instruction to avoid guilt framing (see anti-features below) |
| Threshold tuned to actual behavior, not an arbitrary global number | Beeminder's "steepness under your control" and adaptive-reminder research suggest thresholds work best when they reflect genuine intent (20–48h in PROJECT.md is already a deliberately chosen range, not copied from elsewhere) | LOW | No action needed now — just don't let this get "improved" into complex ML-driven adaptive timing; simple fixed threshold per project is sufficient and matches PROJECT.md scope |

### Anti-Features (Commonly Requested, Often Problematic)

Every one of these is explicitly excluded in PROJECT.md's "Out of Scope" — research confirms the exclusions are sound, not just convenient. Documented here so they aren't accidentally re-proposed during roadmap/requirements work.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|------------------|-------------|
| Streaks / gamification (badges, streak counters, "don't break the chain") | Surface appeal: streak trackers (Streaker, github-streak, GitHub Readme Streak Stats) are the most common form this domain takes, so it feels like the "obvious" feature | Research is explicit here: streak mechanics measurably increase opt-out once the streak itself — not the underlying work — becomes the thing being protected. Several surveyed tools (Contribution Streak Maintainer, github-streaker) exist specifically to auto-fake commits just to preserve the number — a streak framing actively invites gaming/fake-productivity, the opposite of Project Nudge's goal | Nudge on genuine GitHub activity only; no streak counter, no "days since last miss" display; success metric is projects actually shipped, not consecutive days touched |
| Guilt-based / shaming copy ("You're slacking again") | Feels motivating in theory, mirrors real self-talk | Notification-UX research: guilt-tripping and negative reinforcement produce higher opt-out and turns the reminder into a thing to avoid/mute rather than act on — self-defeating for an accountability tool whose only job is to get read and acted on | LLM-composed nudges should default to neutral-to-encouraging tone with a concrete next step, per the context-rich differentiator above |
| Interactive bot commands (snooze, mark-done, add/remove repo from chat) | Every mature standup/habit bot (Geekbot, HabitBuilder, streaks bots) supports some two-way interaction, so it feels like table stakes for "a real bot" | PROJECT.md explicitly defers this — v1 is one-way, tracked list is config-edited. Adding two-way commands multiplies surface area (parsing, auth, state mutation from chat) for a single-user tool where editing a config file is strictly simpler and equally fast | Config-file edits for tracked-list changes in v1; revisit snooze/done commands only if v1 nudges prove reliable and the config-edit friction becomes a real complaint |
| Auto-discovery of repos to track (e.g., "track anything I touched this month") | Feels like it removes setup friction | PROJECT.md is explicit: auto-tracking defeats the "deliberate commitment" mechanic that Beeminder-style products rely on (you choose to put a project at stake, and that choice is the point) — auto-discovery also multiplies noise across dozens of repos, undermining the "max 1/day" quiet-hours discipline | Manual config list only; adding a repo is a deliberate 30-second edit, matching Beeminder's explicit-goal-creation pattern |
| Local file-change / uncommitted-work detection | Feels like it catches "I worked but forgot to commit" | PROJECT.md excludes this by design — cloud-only agent, and uncommitted work isn't verifiable progress; also every surveyed tool (actions/stale, streak trackers) uses push/commit as the sole signal, confirming this is the domain-standard boundary, not a gap | If uncommitted-work anxiety becomes a real problem, the fix is "commit more often," not "detect uncommitted diffs" |
| Team/multi-user digest or leaderboard features | Async-standup tools (Steady, Geekbot, Gitmore) are built around team digests and social visibility, which is the majority of what's findable in this space | Project Nudge is explicitly single-user self-accountability; team digest/leaderboard mechanics (social proof, comparison) are a different product with different psychology and no reason to build for an audience of one | None needed — if this bot is ever shared, it becomes a different product with different requirements |
| Adaptive/ML-tuned reminder timing (learn user's rhythm and time nudges dynamically) | Some habit-bot research praises bots that "time reminders based on your patterns, not arbitrary schedules" | For a single user with an explicit, already-deliberate 20-hour threshold and a fixed quiet-hours window, adaptive timing is unjustified complexity for negligible gain — this is a solved problem with a fixed rule, not a personalization problem | Fixed threshold + fixed quiet-hours window (as PROJECT.md already specifies) is sufficient; revisit only if nudges are frequently arriving at genuinely bad times despite the quiet-hours rule |

## Feature Dependencies

```
Manual tracked-repo config list
    └──requires──> Per-repo persistent state (last activity seen, last nudge sent)
                       └──requires──> Staleness detection (GitHub API activity check)
                                          └──enables──> Threshold-crossing trigger (~20h)
                                                            └──enables──> Rate limiting (max 1/project/day)
                                                            └──enables──> Quiet-hours gating (9am-10pm SGT)
                                                            └──enables──> Context-rich nudge composition (last commit + LLM next-step)
                                                                              └──requires──> Telegram delivery (Hermes gateway)

Streaks/gamification ──conflicts──> Encouraging, non-guilt tone (differentiator)
Interactive bot commands ──conflicts──> "One-way v1, config-edited list" (explicit PROJECT.md scope)
Auto-discovery of repos ──conflicts──> Manual tracked list (deliberate-commitment device)
```

### Dependency Notes

- **Per-repo state requires staleness detection, which requires the GitHub API check:** this is the critical path — nothing else in the system (rate limiting, quiet hours, nudge content) can be built or tested until "did this repo get touched, and when" is answered reliably per project.
- **Context-rich nudge composition requires Telegram delivery to matter:** an LLM-written "next step" suggestion is worthless if delivery silently fails — PROJECT.md's stated Core Value explicitly ties "detection and delivery must never silently fail" together; do not build richer nudge content before delivery reliability is solid.
- **Rate limiting and quiet-hours gating both sit downstream of the threshold-crossing trigger, not of each other:** they are independent guards on the same trigger (both must pass before a send), not sequential steps — a repo can cross the 20h threshold at 3am; quiet-hours defers it, rate-limiting doesn't yet apply since nothing was sent yet.
- **Streaks/gamification conflicts with the tone differentiator:** research shows streak framing measurably pushes toward guilt/opt-out; deliberately do not add a streak counter even as a "harmless" display feature, since it reframes the goal from "resume the project" to "protect the number."
- **Interactive commands conflict with the explicit v1 scope boundary:** config-list edits and one-way delivery are cheaper and sufficient; do not let "just add a /snooze command, it's easy" creep in during planning — PROJECT.md marks this Out of Scope for a reason (surface area vs. single-user value).

## MVP Definition

### Launch With (v1)

Minimum viable product — matches PROJECT.md's Active requirements almost exactly; research confirms none of these can be cut without breaking the core value.

- [ ] Manual tracked-repo config list — the commitment device; without it there's nothing to check
- [ ] GitHub push/commit activity check per tracked repo (scheduled poll via Hermes cron) — the single source-of-truth signal
- [ ] Threshold-crossing detection (~20h inactivity) — the trigger condition
- [ ] Persistent per-project state (last activity seen, last nudge sent) — prevents double-fire and survives restarts; table stakes per every tool surveyed
- [ ] Rate limiting (max 1 nudge/project/day) — table stakes; prevents becoming ignorable spam
- [ ] Quiet hours (9am-10pm SGT) — table stakes; baseline notification hygiene
- [ ] Context-rich nudge content (last commit message + inactivity duration + LLM-suggested next step) — the stated differentiator; this is what makes a nudge get acted on rather than dismissed
- [ ] Telegram delivery via Hermes gateway — the chosen, correct channel (meets user where they already are)

### Add After Validation (v1.x)

Features to consider only once v1 nudges are proven reliable and actually get acted on.

- [ ] Interactive Telegram commands (snooze, mark-done) — trigger: if editing the config file to pause a repo becomes a genuine daily annoyance
- [ ] Weekly/periodic digest across all tracked repos (not per-threshold-crossing) — trigger: if Kaleb wants a lower-frequency "state of all projects" view distinct from individual stale-nudges; async-standup-bot digests are the model to borrow from
- [ ] Tone/wording variation tuning — trigger: if nudges start feeling repetitive or start being ignored despite being technically correct

### Future Consideration (v2+)

Features to defer indefinitely or only reconsider if the product's purpose changes.

- [ ] Auto-discovery of active repos — defer permanently; conflicts with the deliberate-commitment mechanic that makes tracking meaningful
- [ ] Streaks/gamification/badges — defer permanently; research shows this actively works against the goal (invites gaming the metric instead of doing the work)
- [ ] Local uncommitted-work detection — defer permanently while the agent stays cloud-only; would require a local companion process, contradicting the "works when the Mac is off" requirement
- [ ] Multi-user/team digest or leaderboard — out of scope entirely unless the product's audience changes from "just Kaleb" to a team

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| GitHub activity/staleness detection | HIGH | LOW | P1 |
| Per-project persistent state | HIGH | LOW | P1 |
| Rate limiting (1/day) | HIGH | LOW | P1 |
| Quiet hours | HIGH | LOW | P1 |
| Telegram delivery | HIGH | LOW | P1 |
| Context-rich LLM nudge content | HIGH | MEDIUM | P1 |
| Manual tracked-repo config | HIGH | LOW | P1 |
| Interactive snooze/done commands | MEDIUM | MEDIUM | P3 |
| Weekly cross-repo digest | MEDIUM | LOW-MEDIUM | P2 |
| Tone variation | LOW-MEDIUM | LOW | P3 |
| Streaks/gamification | LOW (net-negative per research) | LOW | Do not build |
| Auto-discovery of repos | LOW (conflicts with core mechanic) | MEDIUM | Do not build |

**Priority key:**
- P1: Must have for launch
- P2: Should have, add when possible
- P3: Nice to have, future consideration

## Competitor Feature Analysis

| Feature | Streak trackers (Streaker, github-streaker) | Async standup bots (Geekbot, Gitmore, Steady) | Beeminder | Our Approach |
|---------|---------------------------------------------|-----------------------------------------------|-----------|--------------|
| Activity signal | Git log / GitHub contribution graph | GitHub/Jira commit+PR metadata | Manual + integrated data feeds (incl. GitHub) | GitHub push/commit API only (matches domain standard) |
| Trigger | Daily streak break | Scheduled digest time | Approaching derailment on the Yellow Brick Road | Per-project 20h inactivity threshold |
| Message content | Bare "keep your streak" ping | AI-generated team summary (TL;DR, blockers) | Progress graph + stakes reminder | Last commit + inactivity duration + LLM next-step suggestion |
| Stakes/consequence | None (or fake commits to cheat it) | Social visibility to team | Real money on derailment | None — self-accountability via a genuinely useful nudge, not financial stakes (explicitly simpler, matches single-user scope) |
| Delivery channel | Menu bar / email / push | Slack/Teams | Web + integrations | Telegram (already where the user is) |
| Frequency control | Minimal/none | Scheduled (daily/weekly) | Escalating near deadline | Max 1/project/day + quiet hours |

## Sources

- [streaker (GitHub)](https://github.com/jamieweavis/streaker)
- [github-readme-streak-stats](https://github.com/DenverCoder1/github-readme-streak-stats)
- [github-streaker](https://github.com/motdotla/github-streaker)
- [contribution-streak-maintainer](https://github.com/devful/contribution-streak-maintainer)
- [Git Streak Tracker (App Store)](https://apps.apple.com/us/app/git-streak-tracker/id1663708723)
- [Beeminder overview](https://www.beeminder.com/overview)
- [Beeminder FAQ](https://www.beeminder.com/faq)
- [Beeminder Review 2025](https://productivity.directory/beeminder)
- [habits-bot-telegram (GitHub)](https://github.com/dmitru/habits-bot-telegram)
- [Habit Tracking in Telegram — Buffy Agent Blog](https://www.buffyai.org/blog/habit-tracking-in-telegram)
- [I Built a Habit-Tracking Telegram Bot in Two Days (Medium)](https://medium.com/krimrak-blogs/i-built-a-habit-tracking-telegram-bot-in-two-days-four-bugs-cost-me-a-morning-63310520ba39)
- [Steady async standups (RunSteady)](https://runsteady.com/integrations/slack/)
- [11 Best Async Standup Tools 2026 (Gitmore)](https://gitmore.io/blog/best-async-standup-tools)
- [Geekbot](https://geekbot.com/)
- [Kollabe](https://kollabe.com/posts/best-free-standup-tools)
- [The UX of Notifications: Helpful or Harmful? (Medium)](https://medium.com/@blessingokpala/the-ux-of-notifications-helpful-or-harmful-cf9b1fe8e4fe)
- [How to Use Daily Reminders Without Getting Notification Fatigue (Akiflow)](https://akiflow.com/blog/daily-reminder-habits-without-fatigue)
- [Notifications: How Apps Emotionally Manipulate You](https://bitskingdom.com/blog/app-notifications-reminders-guilt-trap/)
- [4 tips for preventing notification fatigue (Opensource.com)](https://opensource.com/article/21/1/alert-fatigue)
- [actions/stale (GitHub)](https://github.com/actions/stale)
- [Announcing the Stale Repos Action (GitHub Blog)](https://github.blog/open-source/maintainers/announcing-the-stale-repos-action/)
- [stale-repos (GitHub Marketplace)](https://github.com/marketplace/actions/stale-repos)

---
*Feature research for: Personal GitHub-activity accountability/nudge bot*
*Researched: 2026-07-08*
