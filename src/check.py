"""check.py — deterministic GitHub-staleness poller and state manager.

Phase 1 (Plan 01-01): config/state I/O plus atomic state persistence.
Phase 1 (Plan 01-02) extends this module with staleness decision + message
formatting; Phase 1 (Plan 01-03) wires it into a `hermes cron` job.

Standard library only — no third-party imports (allowed: json, os, sys,
tempfile, pathlib, datetime, zoneinfo, urllib.request).
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_VERSION = "2022-11-28"

# Repo root: src/check.py -> src/ -> repo root. Overridable via env vars so
# a deployed copy (e.g. ~/.hermes/scripts/project-nudge/check.py) can point
# at its own sibling config.json / state.json without code changes.
_REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = Path(
    os.environ.get("NUDGE_CONFIG_PATH", str(_REPO_ROOT / "config" / "config.json"))
)
DEFAULT_STATE_PATH = Path(
    os.environ.get("NUDGE_STATE_PATH", str(_REPO_ROOT / "state.json"))
)


class MissingTokenError(RuntimeError):
    """Raised when NUDGE_GITHUB_TOKEN is unset. Never fall back to an
    unauthenticated GitHub request — private-repo access requires auth and
    the unauthenticated rate limit is far lower.
    """


def load_config(path) -> dict:
    """Read the tracked-repo config JSON file.

    Top-level keys: default_stale_hours (int), repos (list of
    {owner, repo, optional stale_hours}).
    """
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_state(path) -> dict:
    """Read state.json. Returns {} when the file does not exist (fresh
    install) rather than raising.
    """
    path = Path(path)
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_state_atomic(state: dict, path) -> None:
    """Write state.json atomically: temp file in the same directory,
    fsync, then os.replace (POSIX-atomic rename). A mid-write crash
    leaves either the complete old file or the complete new file —
    never a truncated one. The temp file is unlinked on any failure
    before the exception is re-raised.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=path.parent, prefix=".state-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        Path(tmp_path).unlink(missing_ok=True)
        raise


def get_github_token() -> str:
    """Read the tracked-repo PAT from NUDGE_GITHUB_TOKEN (NOT GITHUB_TOKEN —
    Hermes strips its own GITHUB_TOKEN from cron subprocesses, since that
    var is reserved for Hermes' own Skills Hub). Fails loudly when unset;
    never falls back to an unauthenticated request.
    """
    token = os.environ.get("NUDGE_GITHUB_TOKEN")
    if not token:
        raise MissingTokenError(
            "NUDGE_GITHUB_TOKEN is not set. Set it in ~/.hermes/.env "
            "(a fine-grained GitHub PAT, Contents: Read-only). "
            "check.py never falls back to unauthenticated GitHub calls."
        )
    return token


def _get(url: str, token: str) -> dict:
    """Authenticated GET against the GitHub REST API. 15s timeout is
    mandatory so a network stall cannot exceed Hermes' 120s cron script
    timeout.
    """
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "project-nudge/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())


def fetch_repo_activity(owner: str, repo: str, token: str) -> dict:
    """Two-call, default_branch-explicit fetch. Never assumes the default
    branch is 'main' — always reads repo_obj['default_branch'] and uses it
    for the second (commits) call.
    """
    repo_obj = _get(f"https://api.github.com/repos/{owner}/{repo}", token)
    branch = repo_obj["default_branch"]
    commit_obj = _get(
        f"https://api.github.com/repos/{owner}/{repo}/commits/{branch}", token
    )
    return {
        "sha": commit_obj["sha"],
        "message": commit_obj["commit"]["message"].splitlines()[0],
        "commit_date": commit_obj["commit"]["author"]["date"],
        "pushed_at": repo_obj["pushed_at"],
        "default_branch": branch,
    }


def update_state(state: dict, repo_cfg: dict, info: dict) -> dict:
    """Update (or create) the "owner/repo" state entry with the latest
    poll result. Preserves the forward-compatible null nudge fields —
    Phase 1 never reads them, but writing them now avoids a Phase 2
    migration.
    """
    key = f"{repo_cfg['owner']}/{repo_cfg['repo']}"
    entry = state.get(key) or {
        "last_seen_sha": None,
        "last_activity_at": None,
        "last_nudge_attempted_at": None,
        "last_nudge_date_sgt": None,
    }
    entry["last_seen_sha"] = info["sha"]
    entry["last_activity_at"] = info["pushed_at"]
    state[key] = entry
    return state


def hours_inactive(iso_timestamp: str) -> float:
    """Hours elapsed between now (UTC) and the given ISO-8601 UTC timestamp.

    Accepts both a trailing "Z" suffix (GitHub's format) and an explicit
    "+00:00" offset — both parse to the same instant and yield equal
    results. Staleness is always computed from this function against
    pushed_at (the TRCK-02 "last touched" signal), never commit_date.
    """
    ts = iso_timestamp
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    parsed = datetime.fromisoformat(ts)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    delta = datetime.now(timezone.utc) - parsed
    return delta.total_seconds() / 3600


def resolve_threshold(repo_cfg: dict, cfg: dict) -> float:
    """Per-repo stale_hours override when present, else the config-wide
    default_stale_hours.
    """
    return repo_cfg.get("stale_hours", cfg["default_stale_hours"])


def format_nudge(repo_cfg: dict, info: dict, hours: float) -> str:
    """Build the plain-text nudge body for one stale repo: names
    {owner}/{repo}, states how long it has been quiet, and quotes the
    last commit subject line. Plain text only — no MarkdownV2 markup or
    manual escaping; Hermes' Telegram adapter owns escaping and falls
    back to plain text on parse failure.
    """
    owner = repo_cfg["owner"]
    repo = repo_cfg["repo"]
    subject = info["message"]
    return (
        f"{owner}/{repo} has been quiet for {hours:.0f}h.\n"
        f'Last commit: "{subject}"'
    )


def main() -> int:
    """Poll every tracked repo, persist state, and print the joined
    nudge blocks for any stale repos (empty stdout when nothing is
    stale — the Hermes --no-agent silent-tick contract).
    """
    try:
        token = get_github_token()
    except MissingTokenError as exc:
        print(str(exc), file=sys.stderr)
        print(str(exc))
        return 1

    try:
        cfg = load_config(DEFAULT_CONFIG_PATH)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        msg = f"check.py failed: could not load config at {DEFAULT_CONFIG_PATH}: {exc}"
        print(msg, file=sys.stderr)
        print(msg)
        return 1

    state = load_state(DEFAULT_STATE_PATH)
    nudge_lines: list[str] = []

    try:
        for repo_cfg in cfg.get("repos", []):
            info = fetch_repo_activity(repo_cfg["owner"], repo_cfg["repo"], token)
            update_state(state, repo_cfg, info)
            hours = hours_inactive(info["pushed_at"])
            threshold = resolve_threshold(repo_cfg, cfg)
            if hours >= threshold:
                nudge_lines.append(format_nudge(repo_cfg, info, hours))
    except Exception as exc:  # noqa: BLE001 - deliberately broad: any
        # unexpected failure must surface as a visible cron error alert
        # (non-zero exit) rather than fail silently.
        msg = f"check.py failed unexpectedly: {exc}"
        print(msg, file=sys.stderr)
        return 1
    finally:
        # Always persist whatever state we gathered, even on a mid-loop
        # failure, so a transient error on one repo doesn't lose progress
        # already made on others.
        save_state_atomic(state, DEFAULT_STATE_PATH)

    if nudge_lines:
        print("\n\n".join(nudge_lines))

    return 0


if __name__ == "__main__":
    sys.exit(main())
