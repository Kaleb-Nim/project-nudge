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
import tempfile
from pathlib import Path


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
