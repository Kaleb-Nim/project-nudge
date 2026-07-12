"""Tests for the deterministic never-empty nudge fallback (Phase 3 plan 03-02).

Locks the contract compose_fallback_nudge / is_too_generic must satisfy per
scripts/nudge/SKILL.md's fallback clause and ROADMAP Phase 3 success criterion 4
(a nudge must never be empty).
"""

from nudge_fallback import (
    FORBIDDEN_TONE_WORDS,
    MAX_MESSAGE_CHARS,
    compose_fallback_nudge,
    is_too_generic,
)

CANDIDATE = {
    "repo": "Kaleb-Nim/project-nudge",
    "last_commit_message": "docs: create roadmap (4 phases)",
    "hours_inactive": 26.5,
    "default_branch": "main",
}


def test_compose_contains_repo_commit_and_hours():
    message = compose_fallback_nudge(CANDIDATE)
    assert message
    assert "project-nudge" in message
    assert "docs: create roadmap (4 phases)" in message
    assert "26" in message or "27" in message  # rounded hours_inactive


def test_compose_contains_next_step_and_within_cap():
    message = compose_fallback_nudge(CANDIDATE)
    assert len(message) <= MAX_MESSAGE_CHARS
    # A concrete next step should reference the default branch it's grounded in.
    assert "main" in message


def test_compose_truncates_oversized_commit_message():
    oversized_candidate = dict(CANDIDATE)
    oversized_candidate["last_commit_message"] = "x" * 500
    message = compose_fallback_nudge(oversized_candidate)
    assert len(message) <= MAX_MESSAGE_CHARS
    assert "..." in message


def test_compose_contains_no_forbidden_tone_words():
    message = compose_fallback_nudge(CANDIDATE).lower()
    for word in FORBIDDEN_TONE_WORDS:
        assert word not in message


def test_is_too_generic_empty_or_none():
    assert is_too_generic("", CANDIDATE) is True
    assert is_too_generic(None, CANDIDATE) is True


def test_is_too_generic_too_short():
    assert is_too_generic("hi", CANDIDATE) is True


def test_is_too_generic_ungrounded():
    text = "A long encouraging message with a next step but no repo reference here at all today"
    assert len(text) >= 40
    assert is_too_generic(text, CANDIDATE) is True


def test_is_too_generic_false_for_grounded_clean_message():
    text = (
        "project-nudge has been quiet for a while — pick up the roadmap docs "
        "commit and push one small follow-up on main today."
    )
    assert len(text) >= 40
    assert is_too_generic(text, CANDIDATE) is False


def test_is_too_generic_true_for_guilt_toned_message():
    forbidden_word = FORBIDDEN_TONE_WORDS[0]
    text = (
        f"project-nudge has been {forbidden_word} for a while now, "
        "you should really get back to it on main today."
    )
    assert len(text) >= 40
    assert is_too_generic(text, CANDIDATE) is True
