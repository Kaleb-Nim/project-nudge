---
quick_id: 260712-mqs
description: Build hackathon demo video 'Graveyard of Side Projects' (HyperFrames, ~45s, 1920x1080)
date: 2026-07-12
status: planned
---

# Quick Task 260712-mqs: Graveyard of Side Projects demo video

## Goal

A ~45s, 1920x1080 HyperFrames composition in `demo-video/` for the hackathon submission: humor-forward hook where tombstones of Kaleb's real stale repos rise from darkness, a Project Nudge Telegram-style message arrives, one repo resurrects, end card sells the product.

## Tasks

1. **DESIGN.md** — visual identity (Shadow Cut-derived: `#0a0a0a` black, `#3a3a3a` stone grey, `#e8e4da` bone white, `#39FF14` toxic green accent; Alfa Slab One display + JetBrains Mono; blur-crossfade primary transition, glitch accent on the nudge reveal, color-dip outro).
2. **index.html** — standalone composition, 5 scenes:
   - S1 hook (0–7s): "Every developer has a graveyard."
   - S2 graveyard (7–19s): 5 tombstones (real repos: pistoBot, Machine-Learning-Journey, GPT-is-you, snake-typescript, lifehack2023) with epitaphs + days-dead counters.
   - S3 nudge (19–30s): dark chat card, Project Nudge message with last-commit context + suggested next step. Glitch transition in.
   - S4 resurrection (30–37s): GPT-is-you tombstone flips to a living green project card, "pushed 2 minutes ago".
   - S5 end card (37–45s): Project Nudge tagline + stack line, fade to black.
3. **Verify** — `npx hyperframes lint` + `validate` pass; fix contrast warnings.

## Done when

Composition lints/validates clean and renders a coherent 45s video previewable with `npx hyperframes preview`.
