"""Deterministic, stdlib-only fallback nudge composer (Phase 3 plan 03-02).

This is the never-empty safety net that scripts/nudge/SKILL.md (plan 03-01)
delegates to when the LLM-composed nudge is missing or too generic. Every
candidate dict here has the same shape as an element of check.py's stdout
`candidates[]` (repo, last_commit_message, hours_inactive, default_branch).

Stdlib only per ./.claude/CLAUDE.md ("Nothing beyond stdlib") — no runtime
dependencies.
"""

MAX_COMMIT_CHARS = 120
MAX_MESSAGE_CHARS = 900

# Guilt/shame/blame vocabulary the fallback must never contain, and that flags
# LLM-generated output as bad tone (NUDG-03).
FORBIDDEN_TONE_WORDS = [
    "lazy",
    "failure",
    "ashamed",
    "disappointed",
    "slacking",
    "behind",
    "should have",
    "neglect",
    "neglected",
    "abandoned",
    "guilty",
    "embarrassing",
    "unacceptable",
    "falling behind",
    "giving up",
]


def _truncate(text, max_chars):
    """Truncate text to max_chars, appending '...' when it was shortened."""
    if text is None:
        return ""
    text = str(text).strip()
    if len(text) <= max_chars:
        return text
    # Reserve room for the trailing marker so the result never exceeds max_chars.
    marker = "..."
    keep = max(0, max_chars - len(marker))
    return text[:keep].rstrip() + marker


def compose_fallback_nudge(candidate):
    """Build a deterministic, grounded, tone-clean nudge from a candidate dict.

    Guarantees (ROADMAP Phase 3 crit 4, NUDG-02, NUDG-03, T-03-03):
    - Never empty.
    - Contains the repo short name, the (possibly truncated) last commit
      message, the integer hours inactive, and one concrete next step
      grounded in the commit + default branch.
    - Never contains FORBIDDEN_TONE_WORDS.
    - Length capped at MAX_MESSAGE_CHARS.
    """
    repo = candidate.get("repo", "") or ""
    repo_short = repo.split("/")[-1] if "/" in repo else repo
    default_branch = candidate.get("default_branch") or "main"
    hours_inactive = candidate.get("hours_inactive", 0) or 0
    hours_display = int(round(float(hours_inactive)))

    commit_message = _truncate(
        candidate.get("last_commit_message", ""), MAX_COMMIT_CHARS
    )

    message = (
        f"{repo_short} has been quiet for about {hours_display} hours. "
        f'The last commit was "{commit_message}". '
        f"A concrete next step: pick up where that commit left off on "
        f"{default_branch} with one small follow-up commit."
    )

    return _truncate(message, MAX_MESSAGE_CHARS)


def is_too_generic(text, candidate):
    """Return True when text is not a usable, grounded, tone-clean nudge.

    Flags (any one is sufficient to return True):
    - text is None or blank after strip.
    - stripped length < 40 chars.
    - the repo short name is absent from text (case-insensitive) -> ungrounded.
    - text (lowercased) contains any FORBIDDEN_TONE_WORDS entry.
    """
    if text is None:
        return True

    stripped = text.strip()
    if not stripped:
        return True

    if len(stripped) < 40:
        return True

    repo = candidate.get("repo", "") or ""
    repo_short = repo.split("/")[-1] if "/" in repo else repo
    text_lower = text.lower()

    if repo_short and repo_short.lower() not in text_lower:
        return True

    for word in FORBIDDEN_TONE_WORDS:
        if word in text_lower:
            return True

    return False
