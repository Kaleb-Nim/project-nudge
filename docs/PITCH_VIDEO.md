# Pitch video — script & shot list (~2:30)

Target: the "Demo Video Link" field on the OpenArena submission + the live pitch fallback.

## Recording setup (Mac)

1. **Phone mirror**: connect iPhone by cable → QuickTime → File → New Movie Recording → camera dropdown → your iPhone. Telegram open on the bot chat.
2. **Screen capture**: QuickTime → New Screen Recording (or Screen Studio if installed) capturing a clean desktop: terminal left, QuickTime phone window right.
3. **Mic**: record voiceover live or re-record after (HyperFrames `tts`/`transcribe` can polish captions later).
4. **Rehearse the money shot once**: `bash scripts/demo-nudge.sh` — confirm the phone buzzes on camera. Have a pre-recorded take as backup for the live pitch.

## Script

### 1. Hook — 0:00–0:20
*Visual: scroll your GitHub repositories page (dozens of repos).*

> "This is my GitHub. Forty-something projects started. Three shipped. Every developer I know has this graveyard — and no to-do app has ever fixed it, because reminders that don't know what you actually did are easy to ignore."

### 2. Insight — 0:20–0:50
*Visual: cut to title card "Project Nudge", then the README architecture diagram.*

> "Project Nudge is an AI accountability agent with one rule: your commits are the ground truth. It watches the repos you've deliberately committed to, and when one goes quiet for twenty hours, it messages me on Telegram — with the last commit I made and a concrete next step to pick the work back up."

### 3. Live demo — 0:50–1:50
*Visual: terminal + mirrored phone side by side.*

> "It runs as a cron job on an always-on cloud box in Singapore, so it works even when my laptop is off. The threshold is twenty hours — but it's config, not code, so let me demo the real pipeline right now."

*Type and run:* `bash scripts/demo-nudge.sh`

> "That just polled the GitHub API for real, decided the repo is stale, wrote state atomically, and handed the message to the Telegram gateway…"

*Phone buzzes on camera. Open the message, read it out.*

> "Repo name, hours quiet, my actual last commit. Nothing here was mocked — only the threshold changed."

### 4. Architecture / AI angle — 1:50–2:20
*Visual: architecture diagram, highlight the gate → LLM split.*

> "The design is determinism-first, LLM-last. Plain Python decides *whether* to nudge — so the AI can never spam me, never double-fire, and quiet hours are enforced in code. The LLM only does what it's uniquely good at: reading my recent commits and writing a message worth acting on. AI that respects a noise budget is AI you don't mute."

### 5. Close — 2:20–2:40
*Visual: roadmap table from README, then repo URL card.*

> "Phase one is live end-to-end today — tested, deployed, delivering. Next: once-a-day gating, LLM-composed next steps, and hardening on the always-on box. Project Nudge — because the hardest part of shipping is coming back tomorrow. Repo's on GitHub: Kaleb-Nim/project-nudge."

## Edit checklist

- [ ] Trim dead air around the `demo-nudge.sh` wait; keep the buzz genuine
- [ ] Captions (HyperFrames `transcribe` → burned-in captions)
- [ ] Title card + end card with repo URL
- [ ] Export ≤ 1080p, upload (YouTube unlisted works), paste link into the form's Demo Video Link field
