"""Unit tests for src/check.py — stdlib-only, mocked HTTP layer.

Run with: PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import check

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_EXAMPLE_PATH = REPO_ROOT / "config" / "config.example.json"


class TestConfigState(unittest.TestCase):
    def test_load_config_reads_example_template(self):
        cfg = check.load_config(CONFIG_EXAMPLE_PATH)
        self.assertEqual(cfg["default_stale_hours"], 20)
        self.assertIsInstance(cfg["repos"], list)
        self.assertGreater(len(cfg["repos"]), 0)
        for repo in cfg["repos"]:
            self.assertIn("owner", repo)
            self.assertIn("repo", repo)
        self.assertTrue(any(r["owner"] == "Kaleb-Nim" for r in cfg["repos"]))

    def test_load_state_missing_file_returns_empty_dict(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing_path = Path(tmp) / "state.json"
            state = check.load_state(missing_path)
            self.assertEqual(state, {})

    def test_save_state_atomic_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            original = {
                "Kaleb-Nim/project-nudge": {
                    "last_seen_sha": "abc123",
                    "last_activity_at": "2026-07-08T03:12:00Z",
                    "last_nudge_attempted_at": None,
                    "last_nudge_date_sgt": None,
                }
            }
            check.save_state_atomic(original, path)
            loaded = check.load_state(path)
            self.assertEqual(loaded, original)

    def test_save_state_atomic_leaves_no_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            check.save_state_atomic({"a": 1}, path)
            leftovers = list(Path(tmp).glob(".state-*.tmp"))
            self.assertEqual(leftovers, [])
            all_files = list(Path(tmp).iterdir())
            self.assertEqual(all_files, [path])

    def test_per_repo_state_entry_shape_has_forward_compatible_null_fields(self):
        entry = {
            "last_seen_sha": "abc123",
            "last_activity_at": "2026-07-08T03:12:00Z",
            "last_nudge_attempted_at": None,
            "last_nudge_date_sgt": None,
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            check.save_state_atomic({"owner/repo": entry}, path)
            loaded = check.load_state(path)
            self.assertIn("last_nudge_attempted_at", loaded["owner/repo"])
            self.assertIn("last_nudge_date_sgt", loaded["owner/repo"])
            self.assertIsNone(loaded["owner/repo"]["last_nudge_attempted_at"])
            self.assertIsNone(loaded["owner/repo"]["last_nudge_date_sgt"])

    def test_state_survives_restart_no_forgotten_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            state = {
                "Kaleb-Nim/project-nudge": {
                    "last_seen_sha": "abc123",
                    "last_activity_at": "2026-07-08T03:12:00Z",
                    "last_nudge_attempted_at": None,
                    "last_nudge_date_sgt": None,
                },
                "Kaleb-Nim/other-repo": {
                    "last_seen_sha": "def456",
                    "last_activity_at": "2026-07-07T10:00:00Z",
                    "last_nudge_attempted_at": None,
                    "last_nudge_date_sgt": None,
                },
            }
            check.save_state_atomic(state, path)
            # Simulate a restart: fresh load must not forget or duplicate entries.
            reloaded = check.load_state(path)
            self.assertEqual(set(reloaded.keys()), set(state.keys()))
            self.assertEqual(reloaded, state)


if __name__ == "__main__":
    unittest.main()
