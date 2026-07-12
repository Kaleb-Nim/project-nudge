---
quick_id: 260712-mqs
description: Build hackathon demo video 'Graveyard of Side Projects' (HyperFrames, ~45s, 1920x1080)
date: 2026-07-12
status: complete
commit: 7d18fc4
---

# Summary

Built `demo-video/` — a 45s, 1920x1080 standalone HyperFrames composition for the hackathon submission.

## What was built

- `demo-video/DESIGN.md` — Shadow Cut-derived "grave humor" identity: `#0a0a0a`/`#e8e4da`/`#39FF14`, Alfa Slab One (carved slab) vs JetBrains Mono (terminal) type tension.
- `demo-video/index.html` — 5 scenes:
  1. Hook (0–7s): "Every developer has a graveyard."
  2. Graveyard (7–19s): 5 tombstones with real repo names/epitaphs (pistoBot, Machine-Learning-Journey, GPT-is-you, snake-typescript, lifehack2023) and timeline-driven days-dead counters; drifting fog ambient.
  3. Nudge (19–30s): glitch transition into a Project Nudge chat card — days stale, where-you-left-off context, green suggested-next-step block.
  4. Resurrection (30–37s): GPT-is-you tombstone 3D-flips into a live green repo card with rising commit bars.
  5. End card (37–45s): "PROJECT NUDGE." tagline + stack line, fade to black.
- `demo-video/assets/fonts/alfa-slab-one.woff2` — local @font-face (not in the renderer's auto-resolve list).

## Verification

- `bunx hyperframes lint` — 0 errors, 0 warnings (fixed 3 missing scene visibility kills + font-face error).
- `bunx hyperframes validate` — no console errors, 47/47 text elements pass WCAG AA.
- animation-map.mjs skipped: the skill script itself fails with ERR_MODULE_NOT_FOUND (missing dep in skill dir), not a composition issue.

## Follow-ups (optional)

- Preview: `cd demo-video && bunx hyperframes preview`; render: `bunx hyperframes render`.
- Could add Kokoro TTS voiceover + karaoke captions for extra polish.
