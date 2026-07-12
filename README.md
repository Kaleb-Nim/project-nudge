# Project Nudge

**An AI accountability agent that notices when you've abandoned a project — and nudges you back to it on Telegram.**

Every developer has a graveyard of half-finished repos. To-do apps don't fix it because reminders are context-free and easy to ignore. Project Nudge uses **real GitHub activity as ground truth**: when a repo you've committed to goes untouched for ~20 hours, you get a Telegram message naming the repo, quoting your last commit, saying how long it's been quiet — and (Phase 3) an LLM-written concrete next step that makes resuming effortless.

> Built for **BUIDL_QUESTS 2026 · BUIDL_OPC_SG_0712** (offline hackathon, Singapore).

## How it works

```mermaid
flowchart LR
    A[config.json<br/>tracked repos] --> B[check.py<br/>deterministic gate]
    G[GitHub REST API<br/>pushed_at + last commit] --> B
    B -->|stale repo found| C[Hermes Agent<br/>cron job]
    B -->|nothing stale| S[silent tick<br/>empty stdout]
    C --> D[LLM composes nudge<br/>Phase 3]
    D --> T[Telegram<br/>your phone]
    B <--> ST[state.json<br/>atomic write-then-rename]
```

The design principle is **determinism-first, LLM-last**:

- A plain-stdlib Python script (`src/check.py`) polls the GitHub API, decides staleness, and persists state atomically. **Code decides *whether* to nudge** — so the agent can never spam you, double-fire, or hallucinate a reminder.
- The LLM (via the [Hermes Agent](https://github.com/NousResearch) runtime) owns only what it's uniquely good at: **composing the message** — grounded in your last commit, encouraging in tone, with a concrete suggested next step.
- It runs as a `hermes cron` job on an always-on cloud box (Alibaba ECS, Singapore), so detection works even when your laptop is off. Uncommitted work deliberately doesn't count — if you didn't push it, you didn't ship it.

## What a nudge looks like

```
Kaleb-Nim/project-nudge has been quiet for 26h.
Last commit: "feat(01-02): implement nudge text formatting and main stdout contract"
```

Delivered to Telegram by the Hermes gateway. Phase 3 adds the LLM-composed next-step suggestion on top of this deterministic core.

## Demo video

[Watch the demo](https://youtu.be/G1eiyXSVKZY)

## Quick demo (no 20-hour wait)

The staleness threshold is config, not code — so the whole real pipeline (GitHub poll → staleness decision → atomic state write → Telegram delivery) can be demoed live in seconds:

```bash
# One command: temporarily sets the threshold to 0h, fires the cron job
# once through the real Hermes delivery path, then restores your config.
bash scripts/demo-nudge.sh
```

Your phone buzzes with a real Telegram message a few seconds later. Nothing is mocked — only the threshold changes.

## Run it yourself

**Prerequisites:** [Hermes Agent](https://github.com/NousResearch) v0.17.0+ with Telegram pairing done (`hermes gateway setup`), and a fine-grained GitHub PAT (Contents: Read-only, scoped to your tracked repos).

```bash
# 1. Token (the name matters — Hermes strips GITHUB_TOKEN from cron subprocesses)
echo 'NUDGE_GITHUB_TOKEN=github_pat_...' >> ~/.hermes/.env && chmod 600 ~/.hermes/.env

# 2. Track your repos
cp config/config.example.json config/config.json   # edit owner/repo/stale_hours

# 3. Deploy the script into Hermes and register the cron job
bash scripts/deploy-local.sh
hermes cron create "every 30m" --name project-nudge --no-agent \
  --script project-nudge/check.py --deliver telegram

# 4. Fire it once to verify
hermes cron list          # note the job id
hermes cron run <job_id>
```

Full operational detail (env-var quirks, fail-loud verification, multi-repo tracking): [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

## Reliability by design

The core value is "detection and delivery must never silently fail":

- **Atomic state** — `state.json` is written temp-file + fsync + `os.replace`, so a crash mid-write can never corrupt it; restarts lose nothing and never double-fire.
- **Fail loud** — a missing token, bad config, or API failure exits non-zero and surfaces as a visible Hermes error alert, never silence.
- **Silent ticks** — when nothing is stale, stdout is empty and no message (and later, no LLM call) happens. Nudges stay welcome, not spam.
- **Tested** — the decision logic (staleness thresholds, state persistence, message formatting, stdout contract) is covered in `tests/test_check.py`; run with `PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'`.

## Status & roadmap

| Phase | Scope | Status |
|---|---|---|
| 1. End-to-end nudge | GitHub poll → staleness → atomic state → real Telegram delivery via `hermes cron` | ✅ **Complete — proven live** |
| 2. Deterministic gating | Max one nudge per repo per day, quiet hours 9am–10pm SGT, decided entirely in code | Planned |
| 3. Context-rich LLM nudges | LLM-written suggested next step grounded in commit context, with a hand-written fallback | Planned |
| 4. Ops hardening + ECS deploy | systemd service on the always-on box, external heartbeat, failure-delivery alerts, memory caps | Planned |

Planning artifacts (requirements, roadmap, research) live in [`.planning/`](.planning/).

## Repo layout

```
src/check.py        # the deterministic gate: poller, staleness, state, formatting
config/             # tracked-repos config (example + demo variants)
scripts/            # deploy-local.sh, demo-nudge.sh
tests/test_check.py # unit tests for the decision logic
docs/RUNBOOK.md     # deploy + verify runbook
```

## Team

**Kaleb Nim** ([@Kaleb-Nim](https://github.com/Kaleb-Nim)) — kaleb.nim@gmail.com — Singapore-based software engineer building AI agent infrastructure. Solo build: architecture, gating logic, GitHub integration, Telegram delivery, and cloud ops.
