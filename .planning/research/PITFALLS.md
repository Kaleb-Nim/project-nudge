# Pitfalls Research

**Domain:** LLM-driven scheduled accountability agent (Hermes Agent cron + Telegram + GitHub API, 1 GiB ECS)
**Researched:** 2026-07-08
**Confidence:** HIGH (grounded in Hermes Agent's own GitHub issues/docs, GitHub REST API docs, and Telegram Bot API docs — not generic advice)

## Critical Pitfalls

### Pitfall 1: LLM-driven cron jobs are non-deterministic — double-sends, missed sends, or hangs

**What goes wrong:**
An agent-loop cron job (LLM decides "should I nudge, and what do I say") can hang mid-tool-call and never deliver, can decide differently run-to-run given identical input, or can re-evaluate and re-send because the model's judgment of "already nudged today" isn't a hard guarantee. Hermes Agent's own tracker has a closed P1 bug (`NousResearch/hermes-agent#5209`) where a cron session "gets stuck in the inference loop after the last tool call" and never reaches Telegram delivery — the job runs, tools execute, but nothing is sent and nothing errors either. Another open P1 (`#13653`) shows cron-triggered agent runs failing outright with malformed tool-schema errors that don't occur in normal chat — i.e., the exact same prompt/tools combination behaves differently when invoked via the scheduler vs. interactively.

**Why it happens:**
Treating "detect staleness AND decide whether to nudge" as one LLM judgment call conflates a deterministic yes/no check (is `pushed_at` > threshold, was a nudge already sent today) with a creative task (write a good next-step suggestion). When both live inside one agent loop, a stall or model quirk in the creative part silently swallows the deterministic part too.

**How to avoid:**
Split the job into a **script-only staleness gate** (bash/Python, zero LLM calls, deterministic) that checks GitHub activity + local state and decides pass/fail — and only invoke the LLM for the second step (composing the nudge text) when the gate says "yes, nudge now," with the actual Telegram send also happening deterministically (not left to the agent to "decide" to call a tool). Hermes Agent explicitly documents and recommends this pattern (`docs/guides/cron-script-only`): "No LLM call. Zero tokens, zero agent loop... the script decides whether to alert." Reserve the LLM strictly for text generation, called as a sub-step with its own timeout and a template fallback if it fails or hangs.

**Warning signs:**
Cron job shows as "ran successfully" in Hermes logs but no Telegram message arrived; nudges sent at inconsistent times relative to the schedule; two nudges for the same project on the same day.

**Phase to address:**
Phase covering "nudge decision + delivery pipeline" — architecture should be decided before first cron job is written, not retrofitted.

---

### Pitfall 2: Notification fatigue — this is the product's #1 failure mode, not a side effect

**What goes wrong:**
The moment nudges feel arbitrary, repetitive, or low-value, Kaleb mutes the chat or starts auto-dismissing — at which point the entire agent is dead weight that still consumes ECS resources and API quota while providing zero value. Industry data backs the severity: ~52% of users who disable push notifications for an app end up churning from it entirely, and alert fatigue's core mechanism is desensitization — once a user starts ignoring a channel, even the important alerts on that channel stop landing.

**Why it happens:**
Once-per-project daily caps feel safe in isolation, but with even 5-10 tracked repos, worst-case is 5-10 near-identical "you haven't touched X" messages arriving close together, especially if they're all triggered by the same daily cron tick. Generic phrasing ("you're slacking on X") reads as nagging rather than useful, so it gets the same "ignore" reflex regardless of frequency.

**How to avoid:**
1. Cap isn't just "1 per project per day" — cap total daily nudge volume across all tracked projects too, and stagger delivery (don't fire all overdue nudges in the same tick).
2. Every nudge must clear a "would I want to read this" bar: concrete last-commit context + one specific actionable next step, never a generic scold. This is already a stated requirement — treat it as a hard gate in the composition step, not a nice-to-have (e.g., regenerate/fallback-to-template if the LLM output is generic).
3. Track "nudge sent → user resumed work within N hours" as an implicit feedback signal even in v1 (resumed = new commit landed) so drift toward ignored-spam is visible from GitHub activity data alone, no Telegram bot commands needed.

**Warning signs:**
Same wording pattern across nudges; multiple nudges landing within the same few minutes; no correlation between nudge timestamp and subsequent commit timestamp on that repo over a 2-week window.

**Phase to address:**
Nudge composition/rate-limiting phase; revisit after first 1-2 weeks of live data as a tuning pass.

---

### Pitfall 3: `pushed_at` / commit activity is a leakier signal than it looks

**What goes wrong:**
Using a repo's `pushed_at` timestamp (or latest commit date on the default branch) as "last touched" has real edge cases: a force-push rewrites history and can leave `pushed_at` unchanged or jump depending on what was rewritten; work pushed to a non-default branch (a common WIP pattern) doesn't move the default-branch signal at all; a repo whose default branch was renamed or whose branch protection blocks force-push can behave inconsistently across GitHub's cached vs. live values; and `pushed_at` reflects *any* push (including GitHub Actions bots, Dependabot, or a collaborator), not necessarily Kaleb's own activity.

**Why it happens:**
`pushed_at` is a convenience field, not an audit log — it's cheap to read (one field on the repo object) which makes it tempting to poll, but it conflates "someone pushed something" with "Kaleb worked on this."

**How to avoid:**
For single-owner personal repos this is low-risk (no bots, no collaborators, one branch), so `pushed_at` on the default branch is an acceptable v1 signal — document this assumption explicitly. If any tracked repo has CI/bots that push (e.g., auto-formatting commits, Dependabot), either exclude it from tracking or fall back to the commits API filtered by author (`?author=Kaleb-Nim`) for that repo specifically, at the cost of one extra API call. Always compare against the *default branch's* latest commit, fetched via `GET /repos/{owner}/{repo}` (which returns `default_branch`) rather than assuming `main`.

**Warning signs:**
A repo shows as "active" in Project Nudge but Kaleb hasn't opened it in weeks (bot/CI pushes); a repo nudges even though Kaleb pushed to a feature branch that day.

**Phase to address:**
GitHub activity detection phase — decide and document the exact field/endpoint used and its known blind spots before building the staleness threshold logic on top of it.

---

### Pitfall 4: GitHub API rate limits and polling cadence

**What goes wrong:**
Authenticated REST API requests are capped at 5,000/hour per token. That's generous for a handful of repos polled a few times a day, but secondary rate limits also cap concurrent requests (100) and per-minute request "points" (900/min) — easy to blow through accidentally if a bug causes a tight retry loop or if the same job fans out N requests per repo per tick without backoff.

**Why it happens:**
It's easy to write "poll every repo, every tick" without adding conditional requests or backoff, and a silent bug (e.g., a retry-on-error loop with no delay) can spike request volume fast on a resource-constrained box where you're not watching logs closely.

**How to avoid:**
Use conditional requests (`If-None-Match` / ETag) so unchanged repos cost a cheap 304 rather than a full payload — GitHub doesn't count conditional 304 responses against the primary rate limit the same way. Check `X-RateLimit-Remaining` on every response and back off if it drops unexpectedly. With a handful of tracked repos polled hourly or a few times a day, you'll use well under 1% of the hourly budget — but add a circuit breaker (stop polling and alert-once if remaining < 50) so a runaway loop fails loud instead of quietly hammering GitHub for hours on a box no one is watching.

**Warning signs:**
`X-RateLimit-Remaining` dropping faster than expected between polls; 403 responses with `Retry-After` headers.

**Phase to address:**
GitHub activity detection phase — build the poller with ETag caching and remaining-limit checks from the start, not as a later hardening pass.

---

### Pitfall 5: Telegram MarkdownV2 escaping breaks message delivery — silently or loudly

**What goes wrong:**
Telegram's MarkdownV2 parse mode requires escaping 18 special characters (`_ * [ ] ( ) ~ \` > # + - = | { } . !`) anywhere they appear outside formatting markers, including inside dynamic content like commit messages or file paths. An unescaped `.` or `-` in an LLM-generated commit summary (e.g., "fix bug in v1.2-beta.") causes `sendMessage` to fail with `400: Bad Request: can't parse entities`. If that error isn't caught and handled, the nudge for that repo silently never arrives that day — no crash, just a failed API call the cron job may not surface loudly.

**Why it happens:**
Commit messages, filenames, and branch names are arbitrary user-authored text that will contain Markdown special characters unpredictably (version numbers, bullet dashes, parentheses). Composing the Telegram message by simply interpolating commit text into a MarkdownV2 template is the natural-looking approach and it breaks the first time a commit message contains a period or hyphen outside a sentence-safe position.

**How to avoid:**
Either (a) use `parse_mode: HTML` instead — only `< > &` need escaping, far simpler and less brittle for dynamic content — or (b) if MarkdownV2 is kept for nicer formatting, run all dynamically-inserted text (commit messages, repo names) through a dedicated escape function before interpolating, and never escape the literal formatting characters you intentionally added. Always check the Telegram API response for `ok: false` and log/alert on failure — never assume `sendMessage` succeeded just because the cron job didn't throw.

**Warning signs:**
A tracked repo mysteriously "never gets nudged" — check Hermes/Telegram logs for `400` responses on `sendMessage`, not just whether the cron job "ran."

**Phase to address:**
Nudge delivery phase — decide parse mode and build the escape/validation step alongside the message template, test with real historical commit messages from the tracked repos (they will contain periods, dashes, brackets).

---

### Pitfall 6: Telegram sends can fail silently for reasons unrelated to message formatting

**What goes wrong:**
Beyond markdown parse errors, `sendMessage` can fail with `403: Forbidden: bot was blocked by the user` (if Kaleb ever mutes/blocks the bot, intentionally or by fat-fingering it), or with a wrong/stale `chat_id` if the bot is ever re-paired or the gateway config drifts. In long-polling setups this can even crash the bot process entirely in some libraries; in Hermes' case, a failed delivery inside a cron job should raise a documented error alert, but only if the calling code actually checks the response rather than fire-and-forget.

**Why it happens:**
Telegram send failures don't look like infrastructure failures (the process is still running, the ECS box is still up) — they look identical to "nothing happened" from the outside, which is the worst failure mode for an accountability tool whose entire value proposition is "reliable delivery."

**How to avoid:**
Treat every `sendMessage` call as needing an explicit success check. On failure, don't just log to a file no one reads on a 1 GiB box — fall back to a secondary channel if one is cheap to add (even a `logger.error` line that a periodic self-health-check cron job reads and escalates). At minimum, keep a persisted "last successful Telegram send" timestamp and have a separate lightweight watchdog job alert (even to a different channel, or just a very visible log) if no successful send has happened in an unexpectedly long window while nudges should have fired.

**Warning signs:**
Gaps in the "last nudge sent" state file with no corresponding "no repos were stale" explanation.

**Phase to address:**
Nudge delivery phase (error handling) + a lightweight "watch the watcher" phase (see Pitfall 9).

---

### Pitfall 7: Hermes gateway memory footprint can OOM-kill the process on a 1 GiB box

**What goes wrong:**
This is a documented, real issue in the exact runtime this project depends on. Hermes Agent's gateway process combines a Python backend (~500 MB) with a Node/TUI component (~1 GB), totaling ~1.5 GB under normal operation — already over budget on a 1 GiB instance before any update or workload spike. A confirmed upstream bug (`NousResearch/hermes-agent#26770`) shows the kernel OOM-killing the Node process during a routine `hermes update` (git pull + pip install running concurrently with the still-live gateway), which crashes the gateway and interrupts the update. Separately, a residual gateway memory leak under heavy scheduled workload (`#19251`) has been observed pushing one gateway instance to ~8 GB resident after ~50 hours of uptime before a fix reduced (but did not eliminate) the growth.

**Why it happens:**
Hermes was primarily developed/tested against larger boxes; the 1 GiB ECS instance in this project is well below the ~1.5-2 GB the gateway alone can consume, with essentially zero headroom for the OS, GitHub API client, or any concurrent update operation.

**How to avoid:**
- Provision swap (even 1-2 GB of swap on the ECS disk) as a safety net so memory spikes degrade performance rather than trigger a hard OOM kill — this is a 5-minute mitigation with outsized payback on a 1 GiB box.
- Never run `hermes update` while relying on it for delivery-critical timing — do updates manually during a window where a missed nudge is acceptable, and verify the gateway is back up afterward (the upstream-recommended fix is to stop the gateway before update steps, not yet automatic in all versions).
- Set a memory cap (`systemd` `MemoryMax`) on the Hermes service and pair it with an actual restart policy, so a leak degrades into a periodic restart rather than an unbounded climb that eventually takes down the whole box (including unrelated processes via OOM killer picking victims somewhat unpredictably).
- Schedule a low-traffic periodic restart of the gateway (e.g., nightly during quiet hours) as a blunt but effective mitigation for the known residual leak, until upstream fully resolves it.
- Check installed Hermes Agent version against the changelog for these two issues before deploying — a newer version may have partially or fully fixed them.

**Warning signs:**
`dmesg` / `journalctl -k` showing `Out of memory: Killed process ... (node)`; gateway RSS climbing steadily across days without restart; nudges stop arriving with no error visible because the whole gateway process is gone.

**Phase to address:**
Deployment/infrastructure phase — this must be addressed *before* "always-on" is declared done, since it directly threatens the core promise ("nudges arrive reliably regardless of whether the Mac is on").

---

### Pitfall 8: State corruption or races between cron ticks

**What goes wrong:**
Project Nudge needs its own persisted state (last activity seen per repo, last nudge sent per repo) beyond what Hermes' built-in cron job state provides. If that state file is written non-atomically (e.g., naive overwrite) and the process is killed mid-write (OOM kill from Pitfall 7, ECS reboot, `hermes update` restart), the state file can be left truncated or corrupted, causing either a false "never nudged" (leading to duplicate nudges) or a crash on next read (leading to missed nudges for every repo, not just one).

**Why it happens:**
Hermes' own `jobs.json` uses atomic writes specifically to avoid this ("atomic file writes so interrupted writes do not leave a partially written job file behind") — this is a known-necessary pattern in this exact codebase, so an app-level state file that doesn't follow the same discipline is a regression, not a novel risk. Hermes also documents a `.tick.lock` file preventing concurrent scheduler ticks — but that only protects Hermes' own scheduler, not any custom state file Project Nudge maintains on top of it.

**How to avoid:**
Write state via write-to-temp-file-then-atomic-rename (same pattern Hermes uses internally), never in-place. On read, validate schema/shape and fail loud (alert) rather than silently treating malformed state as "no prior state" (which would cause a burst of duplicate nudges for every tracked repo). Keep the state file dead simple (flat JSON keyed by repo) so corruption is easy to hand-inspect and repair on a 1 GiB box without needing a database.

**Warning signs:**
A restart (from OOM, update, or reboot) is immediately followed by a burst of nudges for repos that were already nudged recently.

**Phase to address:**
State persistence phase — should be one of the first things built and given its own explicit test (kill the process mid-write, verify next run doesn't double-nudge or crash).

---

### Pitfall 9: Timezone / quiet-hours bugs (SGT vs UTC) — undocumented in the runtime itself

**What goes wrong:**
The requirement is quiet hours 9am-10pm SGT (UTC+8), but Hermes Agent's cron documentation does not specify whether schedules are interpreted in UTC or the host system's local time — this is a confirmed documentation gap, not just an assumption. If the ECS instance's system timezone is UTC (the common default for cloud images) and the cron logic doesn't explicitly convert, quiet hours will silently shift by 8 hours — nudges could start firing at 1am SGT and go silent at 2pm SGT, exactly inverted-ish from intent, with no error, just wrong-feeling behavior that's easy to misattribute to something else.

**Why it happens:**
Cloud VM images default to UTC; developers testing locally on a Mac set to SGT get correct-looking behavior in dev and only discover the mismatch once deployed, often not immediately since the bug doesn't crash anything, it just nudges at "weird" times.

**How to avoid:**
Never rely on system/cron implicit timezone. Explicitly convert to SGT (`Asia/Singapore`, UTC+8, no DST) inside the quiet-hours check itself, using the timestamp source (GitHub API timestamps are UTC/ISO 8601) rather than assuming the box's local clock matches. Write one deliberate test: feed the quiet-hours function timestamps at 8:59am/9:01am/9:59pm/10:01pm SGT expressed as their UTC equivalents and confirm the boundary behaves correctly. Verify `timedatectl` on the ECS box at deploy time regardless (belt and suspenders), but the code must not depend on it being correct.

**Warning signs:**
Nudges arriving during expected quiet hours (e.g., a 3am Telegram ping) or not arriving during the day when a repo has clearly been stale for 20+ hours.

**Phase to address:**
Nudge scheduling/rate-limiting phase — write the timezone conversion as an explicit, tested unit, not inline in the cron script.

---

### Pitfall 10: ECS instance expiry and "who watches the watcher" — single point of failure with no monitoring

**What goes wrong:**
The entire premise ("nudges arrive reliably regardless of whether the Mac is on") depends on one ECS instance that (a) is currently set to expire Jul 12, 2026, and (b) has no external monitor — if Hermes crashes, the box reboots and Hermes doesn't restart, or the instance itself is suspended/deleted at expiry, there is nothing external to Project Nudge that would notice or alert. An accountability tool that goes dark without telling anyone is worse than no tool at all, because Kaleb will assume "no nudge = nothing is stale" rather than "the watcher died."

**Why it happens:**
Single-box deployments naturally have this gap — the thing you'd use to alert on the monitor's failure (the monitor itself) is exactly what's down. It's also easy to treat "renew the instance" as a one-time task rather than a recurring operational responsibility, and to treat "the cron job ran" as sufficient evidence of health when it says nothing about whether the *next* tick will run.

**How to avoid:**
1. **Immediate/hard prerequisite:** enable auto-renewal (or a sufficiently long renewal term + a calendar reminder well before Jul 12) on the Alibaba ECS instance — this is a documented blocking risk in PROJECT.md and should be resolved before any other phase is considered "done."
2. **External dead-man's switch:** use a free third-party uptime/heartbeat service (e.g., a cron-monitoring ping service, or even a second, unrelated always-on surface Kaleb already has, like a personal external cron or a free-tier monitor) that Project Nudge's cron job pings on every successful tick; if the external service doesn't see a ping within an expected window (say, 26 hours), *it* alerts Kaleb via a channel independent of the ECS box (email, a different bot, SMS) — because anything hosted only on the same box that might be down cannot alert about its own downness.
3. Configure `systemd` to restart Hermes on crash (`Restart=always`) and on boot (`WantedBy=multi-user.target`), so a process crash or instance reboot self-heals without manual intervention — verify this with an actual `kill -9` test and an actual `reboot` test before declaring deployment done, not just by reading the systemd unit file.

**Warning signs:**
No way to detect this from inside the system — that's the point. The only warning sign is the absence of an external check.

**Phase to address:**
Deployment/infrastructure phase — this is arguably the single highest-priority pitfall given the Jul 12 deadline; treat "external heartbeat monitor exists and has been tested to actually alert" as an explicit phase completion criterion, not an afterthought.

---

### Pitfall 11: GitHub token expiry breaks detection silently

**What goes wrong:**
Fine-grained GitHub PATs support (and GitHub recommends) expiration up to 366 days; a classic PAT can be set to "no expiration" but that's discouraged and organizations increasingly enforce max lifetimes. If the token used for repo polling expires and the poller doesn't distinguish "401 Unauthorized" from "repo temporarily unreachable," the system can silently stop detecting activity — every repo looks "stale forever" (never sees a fresh commit because polling itself is failing), which could ironically cause a *flood* of nudges (treating "can't check" as "definitely stale") rather than silence, depending on how the failure is handled.

**Why it happens:**
Token expiration is a "set it and forget it until it breaks" risk — nobody remembers to rotate a token 11 months after setup, especially for a side project, and a 401 response is easy to conflate with other transient API errors if error handling isn't explicit about auth failures.

**How to avoid:**
Use a fine-grained PAT scoped to only the tracked repos (least privilege, especially since some tracked repos are private) with a 1-year expiration, and add a calendar reminder (or, better, a monthly self-check cron job that calls `GET /rate_limit` or similar and checks the token's remaining validity / alerts if a 401 is ever seen) well before expiry. Explicitly branch on 401 vs. other errors in the poller: a 401 should trigger an immediate distinct alert ("GitHub token needs renewal") rather than being treated as "repo is stale" or silently retried forever.

**Warning signs:**
All tracked repos suddenly nudge simultaneously despite genuinely differing activity levels; poller logs show consistent 401s.

**Phase to address:**
GitHub activity detection phase (error handling) — build the 401-specific alert path alongside the happy-path poller, don't bolt it on later.

---

### Pitfall 12: Unpinned cron job silently breaks when defaults change (prompt/model drift)

**What goes wrong:**
Hermes Agent documents that unpinned cron jobs "snapshot the global default model/provider at creation and fail if defaults change later." If Kaleb later changes his default LLM provider/model for unrelated reasons (a different project, a price change, an outage fallback), the Project Nudge cron job can start failing silently on the next tick with no obvious connection to "I changed something in Hermes."

**Why it happens:**
Global defaults feel like a convenience at setup time, but they create hidden coupling between unrelated jobs — a change made for reason A breaks job B with no visible link between cause and effect.

**How to avoid:**
Explicitly pin the model/provider on the Project Nudge cron job definition at creation time rather than relying on "whatever the default is." Revisit the pin deliberately (not implicitly) if the provider needs to change.

**Warning signs:**
Nudges stop after an unrelated Hermes config change; job history shows failures starting exactly at a config-change timestamp.

**Phase to address:**
Deployment/setup phase — pin explicitly when the cron job is first created, verify it survives a default-provider change (test this once during setup).

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|--------------------|-----------------|------------------|
| Let the LLM decide "nudge or not" inside one agent loop instead of a script-gate + LLM-compose split | Less code, faster to prototype | Non-deterministic misses/dupes (Pitfall 1); much harder to debug "why didn't it fire" | Never for v1 production — acceptable only for a throwaway first demo |
| Skip the state-file atomic-write pattern ("it's just JSON, overwrite is fine") | Simpler code | Corruption on crash/OOM causes duplicate-nudge bursts (Pitfall 8) | Never — the atomic-rename pattern costs ~5 lines, no excuse to skip |
| Rely on `pushed_at` without checking `default_branch` explicitly (assume `main`) | One field, no extra call | Silent wrong-branch detection if default branch is renamed or is `master`/other | Acceptable only if you've manually verified every tracked repo's default branch and it never changes |
| No swap on the 1 GiB ECS box | Nothing to configure | Hard OOM kills instead of graceful degradation under memory pressure (Pitfall 7) | Never on this box — 5-minute fix, huge payback |
| Treat "cron job ran without throwing" as "nudge was delivered" | No extra error-handling code | Telegram send failures (markdown parse errors, blocked bot) go completely unnoticed | Never — always check the Telegram API response explicitly |

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|-----------------|-------------------|
| GitHub REST API | Polling every repo on every tick with no conditional requests, risking rate-limit and wasted bandwidth on a metered/small box | Use ETag/`If-None-Match` conditional requests; check `X-RateLimit-Remaining`; circuit-break on low remaining |
| GitHub REST API | Reading `pushed_at` without confirming `default_branch`, or trusting it for repos with bot/CI pushers | Fetch `default_branch` explicitly; exclude or special-case any repo with automated pushers |
| Telegram Bot API | Interpolating raw commit messages/text into a MarkdownV2 template | Escape all dynamic content per MarkdownV2 rules, or switch to `parse_mode: HTML` (only 3 chars to escape) |
| Telegram Bot API | Fire-and-forget `sendMessage` with no response check | Always inspect `ok`/error fields; alert on `403` (blocked) and `400` (parse error) distinctly |
| Hermes cron | Leaving cron job unpinned to model/provider defaults | Pin model/provider explicitly at job creation (Pitfall 12) |
| Hermes cron | Running `hermes update` without stopping the gateway first, on a box already near its memory ceiling | Manually stop gateway before update steps; do updates during a window where a missed nudge is tolerable |
| Alibaba ECS | Treating instance renewal as done once, not recurring | Enable auto-renew if available; if not, calendar-remind well before each expiry and verify manually |

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|-----------------|
| Hermes gateway (Python + Node/TUI, ~1.5 GB combined) on a 1 GiB box | Slow responses, then OOM kills | Add swap; cap memory via systemd; restart gateway periodically | Confirmed to break at exactly this scale — this is the target deployment, not a hypothetical future one |
| Gateway memory leak under heavy scheduled workload (`#19251`) | RSS climbs steadily over days/weeks of uptime | Scheduled low-traffic restart (e.g., nightly) as mitigation until upstream fix lands | Observed reaching ~8 GB after ~50 hours in the wild — will exhaust a 1 GiB box far sooner |
| Tight retry loops on transient GitHub/Telegram API errors | Rate-limit exhaustion, CPU spin on a 2 vCPU box | Exponential backoff with a max retry count, never an unbounded loop | Breaks as soon as any transient outage occurs without backoff |

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| Using a broad classic PAT (full repo scope, no expiration) instead of a fine-grained token scoped to only tracked repos | If leaked (e.g., committed to a repo, logged), attacker gets full access to all of Kaleb's repos including private ones | Fine-grained PAT scoped to the specific tracked repos only, with a 1-year expiration |
| Storing GitHub token / Telegram bot token in plaintext in a config file committed to the tracked repo or logged in cron output | Credential leak via git history or Hermes log files | Keep secrets in Hermes' config/env mechanism outside any git-tracked path; verify cron output logs don't echo secrets |
| Logging full commit messages/diffs (which may reference other private context) into log files world-readable on a shared box | Minor info leak if the ECS box is ever compromised or shared | Keep logs scoped to metadata (repo name, timestamp), not full diff content |

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-------------------|
| Generic "you haven't touched X in 20 hours" nudge with no context | Feels like nagging, gets muted (Pitfall 2) | Always include last commit message + a concrete, specific suggested next step |
| Nudging exactly at the 20-hour mark every single time with clockwork regularity | Becomes background noise, predictable enough to ignore | Still respect the cap, but the human just needs it to feel earned/contextual, not mechanical (LLM-composed variation already planned per project decisions) |
| All overdue repos nudging in the same batch at the same tick | Feels like an inbox dump, overwhelming, easy to swipe-away as a group | Stagger delivery across the day rather than firing every overdue nudge in one tick |
| No indication that the *system itself* is alive vs. "nothing is stale right now" | Kaleb can't distinguish "all good" from "the agent died" (Pitfall 10) | Optional: a rare, low-frequency heartbeat or the external dead-man's-switch design doubles as implicit confidence the system is running |

## "Looks Done But Isn't" Checklist

- [ ] **Staleness detection:** Often missing explicit `default_branch` lookup — verify it doesn't assume `main`/`master`
- [ ] **Nudge delivery:** Often missing a check on the Telegram API response — verify a forced MarkdownV2-breaking commit message (e.g., "fix v1.2-beta.") doesn't silently swallow the send
- [ ] **State persistence:** Often missing atomic writes — verify by killing the process mid-write and confirming next run doesn't double-nudge or crash
- [ ] **Quiet hours:** Often implemented against the box's system clock — verify with explicit UTC-to-SGT test cases at the 9am/10pm boundaries, don't trust `timedatectl` alone
- [ ] **"Always-on" deployment:** Often missing a genuinely external monitor — verify by manually killing the Hermes process and confirming systemd restarts it, then verify by simulating a missed tick and confirming an external alert actually fires (not just that the mechanism exists in code)
- [ ] **Token lifecycle:** Often missing an expiry alert path — verify the poller explicitly distinguishes 401 from other errors and alerts distinctly
- [ ] **ECS renewal:** Often treated as resolved once — verify auto-renew is actually enabled (not just "instance is currently running"), and that the Jul 12 deadline has an actual calendar/monitoring hook, not just awareness

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|-----------------|-----------------|
| State file corrupted after a crash | LOW | Restore from last-known-good backup (keep a rolling copy on each successful write) or rebuild from GitHub's actual current activity (re-baseline "last seen" to now, accept one day of reduced accuracy) |
| Gateway OOM-killed mid-operation | LOW | systemd auto-restart; verify Hermes' own job state (`jobs.json`) survived via its atomic-write guarantee |
| GitHub token expired | LOW-MEDIUM | Generate new fine-grained PAT, update Hermes config, restart gateway; no data loss since GitHub is the source of truth for activity |
| ECS instance expired/suspended | HIGH | Requires manual renewal + possible reinstall of Hermes if instance was reclaimed; mitigated entirely by Pitfall 10's prevention (auto-renew) |
| Notification fatigue already set in (Kaleb muted the bot) | MEDIUM | Requires an explicit "re-onboarding" moment — can't be silently fixed by better nudges alone since the channel itself was tuned out; may need a manual conversation/reset, not just a code fix |

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|-------------------|----------------|
| LLM non-determinism (double/missed sends, hangs) | Detection + delivery pipeline architecture phase | Script-only gate produces identical pass/fail for identical input across 10 runs; LLM only touches text composition |
| Notification fatigue | Nudge composition/rate-limit phase | Manual review: would you personally want to receive this exact message? Batch/stagger logic tested with 5+ simultaneous stale repos |
| `pushed_at` signal caveats | GitHub activity detection phase | Verified against every tracked repo's actual `default_branch`; documented exclusion list for any bot-pushing repos |
| GitHub rate limits | GitHub activity detection phase | ETag conditional requests implemented; `X-RateLimit-Remaining` logged each poll |
| Telegram markdown escaping | Nudge delivery phase | Test message containing periods/dashes/brackets in a real commit message sends successfully |
| Telegram silent failures | Nudge delivery phase | `sendMessage` response explicitly checked; forced-failure test (invalid chat_id) produces a visible alert |
| Hermes gateway OOM on 1 GiB | Deployment/infrastructure phase | Swap configured; `kill -9` and `reboot` tests confirm auto-restart; memory monitored for 48+ hrs without unbounded growth |
| State corruption between runs | State persistence phase | Kill-mid-write test confirms no duplicate nudges or crash on next run |
| Timezone/quiet-hours bugs | Nudge scheduling phase | Unit test at 8:59am/9:01am/9:59pm/10:01pm SGT boundaries using UTC-equivalent inputs |
| ECS expiry / silent process death | Deployment/infrastructure phase | Auto-renew confirmed enabled; external heartbeat monitor tested to actually fire an alert when ticks stop |
| GitHub token expiry | GitHub activity detection phase (error handling) | Forced-401 test produces a distinct "renew token" alert, not treated as "repo is stale" |
| Unpinned model/provider drift | Deployment/setup phase | Cron job definition explicitly pins model/provider; survives a test change of Hermes' global default |

## Sources

- [Rate limits for the REST API — GitHub Docs](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
- [Force push to default branch is allowed in GitHub — docs.prismacloud.io](https://docs.prismacloud.io/en/enterprise-edition/policy-reference/ci-cd-pipeline-policies/github-cicd-pipeline-policies/force-push-default-branch-allowed-gh)
- [Telegram Bot API — core.telegram.org/bots/api](https://core.telegram.org/bots/api)
- [Telegram MarkdownV2 Special Characters — Complete Escape Guide — botnamefinder.com](https://botnamefinder.com/blog/telegram-markdownv2-escape-characters)
- [how to handle "Forbidden: bot was blocked by the user"? — irazasyed/telegram-bot-sdk#363](https://github.com/irazasyed/telegram-bot-sdk/issues/363)
- [Managing your personal access tokens — GitHub Docs](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- [New PAT rotation policies preview and optional expiration for fine-grained PATs — GitHub Changelog](https://github.blog/changelog/2024-10-18-new-pat-rotation-policies-preview-and-optional-expiration-for-fine-grained-pats/)
- [How to prevent duplicate cron jobs from running — cronitor.io](https://cronitor.io/guides/how-to-prevent-duplicate-cron-executions)
- [How to Help Users Avoid Notification Fatigue — magicbell.com](https://www.magicbell.com/blog/help-your-users-avoid-notification-fatigue)
- [hermes update restarts gateway during update, causing OOM on low-memory servers — NousResearch/hermes-agent#26770](https://github.com/NousResearch/hermes-agent/issues/26770)
- [Investigate residual gateway memory leak under heavy scheduled workload — NousResearch/hermes-agent#19251](https://github.com/NousResearch/hermes-agent/issues/19251)
- [Cron jobs hang after agent produces output — never reaches delivery — NousResearch/hermes-agent#5209](https://github.com/NousResearch/hermes-agent/issues/5209)
- [Cron jobs fail every time — NousResearch/hermes-agent#13653](https://github.com/NousResearch/hermes-agent/issues/13653)
- [Script-Only Cron Jobs (No LLM) — Hermes Agent docs](https://hermes-agent.nousresearch.com/docs/guides/cron-script-only)
- [Scheduled Tasks (Cron) — Hermes Agent docs](https://hermes-agent.nousresearch.com/docs/user-guide/features/cron)
- [Managing RAM, Swap And The OOM Killer On VPS Servers — dchost.com](https://www.dchost.com/blog/en/managing-ram-swap-and-the-oom-killer-on-vps-servers/)

---
*Pitfalls research for: LLM-driven scheduled cron/reminder agent (Hermes Agent + Telegram + GitHub API)*
*Researched: 2026-07-08*
