# DESIGN — "Graveyard of Side Projects" (Project Nudge hackathon demo)

## Style Prompt

Shadow Cut-derived film-noir graveyard with deadpan developer humor. Elements emerge
from darkness; the reveal IS the story. Carved-stone monumentality (tombstones, slab
type) collides with living terminal text (monospace, toxic green) — death vs. running
code. Slow creeping entrances in the graveyard, a violent glitch when the nudge
arrives, warm-free palette throughout. Humor comes from the copy, never the visuals.

## Colors

- `#0a0a0a` — canvas black (all scene backgrounds)
- `#1b1b1d` — tombstone / card surface
- `#3a3a3a` — stone grey (borders, dividers, dead metadata)
- `#e8e4da` — bone white (primary text)
- `#9a958a` — faded bone (secondary text, epitaphs)
- `#39FF14` — toxic green (resurrection, live data, Project Nudge accent)

## Typography

- **Alfa Slab One** — display/headlines, tombstone "RIP" register. The carved monument voice.
- **JetBrains Mono** — repo names, dates, counters, chat message, stack line. The living-code voice.
- Tension: monumental death vs. terminal life. Numbers always `tabular-nums`.

## Motion

- Entrances: `power3.out` reveals from darkness; tombstones rise slow (`0.9s+`).
- The pause before the hit matters — hold the graveyard before the nudge slams in.
- Transitions: blur crossfade (primary), glitch (nudge reveal only), color dip to black (outro).
- Exits banned except final scene (house rule).

## What NOT to Do

- No warm colors, no gradients spanning the frame (H.264 banding), no cartoon ghosts.
- The nudge scene shows a Telegram-style dark-theme chat on a phone mockup (user
  decision — it demonstrates the real delivery channel). Keep it recognizable but
  hand-built: no screenshots or Telegram logo assets.
- No more than one glitch moment; overuse kills the hit.
- No fonts outside the two above; no font sizes under 16px.
