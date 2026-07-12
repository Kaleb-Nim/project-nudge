"""Unit tests for src/check.py — stdlib-only, mocked HTTP layer.

Run with: PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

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


class _FakeResponse:
    def __init__(self, payload):
        self._payload = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


REPO_PAYLOAD = {
    "default_branch": "master",
    "pushed_at": "2026-07-08T03:12:00Z",
}

COMMIT_PAYLOAD = {
    "sha": "abc123def456",
    "commit": {
        "message": "Fix the thing\n\nLonger body explaining details.",
        "author": {"date": "2026-07-08T03:10:00Z"},
    },
}


class TestPoller(unittest.TestCase):
    def test_get_builds_authenticated_request_headers(self):
        captured = {}

        def fake_urlopen(req, timeout=None):
            captured["req"] = req
            captured["timeout"] = timeout
            return _FakeResponse({"ok": True})

        with mock.patch("urllib.request.urlopen", fake_urlopen):
            check._get("https://api.github.com/repos/o/r", "sekret-token")

        req = captured["req"]
        self.assertEqual(req.get_header("Authorization"), "Bearer sekret-token")
        self.assertEqual(req.get_header("Accept"), "application/vnd.github+json")
        self.assertEqual(req.get_header("X-github-api-version"), check.API_VERSION)
        self.assertTrue(req.get_header("User-agent"))
        self.assertEqual(captured["timeout"], 15)

    def test_fetch_repo_activity_uses_default_branch_not_hardcoded_main(self):
        calls = []

        def fake_urlopen(req, timeout=None):
            calls.append(req.full_url)
            if req.full_url.endswith("/commits/master"):
                return _FakeResponse(COMMIT_PAYLOAD)
            return _FakeResponse(REPO_PAYLOAD)

        with mock.patch("urllib.request.urlopen", fake_urlopen):
            info = check.fetch_repo_activity("Kaleb-Nim", "project-nudge", "sekret-token")

        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], "https://api.github.com/repos/Kaleb-Nim/project-nudge")
        self.assertTrue(calls[1].endswith("/commits/master"))
        self.assertNotIn("/commits/main", calls[1])
        self.assertEqual(info["sha"], "abc123def456")
        self.assertEqual(info["message"], "Fix the thing")
        self.assertEqual(info["commit_date"], "2026-07-08T03:10:00Z")
        self.assertEqual(info["pushed_at"], "2026-07-08T03:12:00Z")
        self.assertEqual(info["default_branch"], "master")

    def test_get_github_token_raises_when_unset_names_the_var(self):
        env = dict(os.environ)
        env.pop("NUDGE_GITHUB_TOKEN", None)
        with mock.patch.dict(os.environ, env, clear=True):
            with self.assertRaises(check.MissingTokenError) as ctx:
                check.get_github_token()
        self.assertIn("NUDGE_GITHUB_TOKEN", str(ctx.exception))

    def test_missing_token_env_var_fails_loud_never_unauthenticated(self):
        called = {"urlopen": False}

        def fake_urlopen(req, timeout=None):
            called["urlopen"] = True
            return _FakeResponse(REPO_PAYLOAD)

        env = dict(os.environ)
        env.pop("NUDGE_GITHUB_TOKEN", None)

        with mock.patch.dict(os.environ, env, clear=True), mock.patch(
            "urllib.request.urlopen", fake_urlopen
        ):
            exit_code = check.main()

        self.assertNotEqual(exit_code, 0)
        self.assertFalse(called["urlopen"])

    def test_update_state_sets_sha_and_activity_leaves_nudge_fields_null(self):
        state = {}
        repo_cfg = {"owner": "Kaleb-Nim", "repo": "project-nudge", "stale_hours": 20}
        info = {
            "sha": "abc123def456",
            "message": "Fix the thing",
            "commit_date": "2026-07-08T03:10:00Z",
            "pushed_at": "2026-07-08T03:12:00Z",
            "default_branch": "master",
        }
        check.update_state(state, repo_cfg, info)
        entry = state["Kaleb-Nim/project-nudge"]
        self.assertEqual(entry["last_seen_sha"], "abc123def456")
        self.assertEqual(entry["last_activity_at"], "2026-07-08T03:12:00Z")
        self.assertIsNone(entry["last_nudge_attempted_at"])
        self.assertIsNone(entry["last_nudge_date_sgt"])


class TestStaleness(unittest.TestCase):
    def test_hours_inactive_handles_trailing_z(self):
        ts = (datetime.now(timezone.utc) - timedelta(hours=5)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        hours = check.hours_inactive(ts)
        self.assertGreater(hours, 0)
        self.assertAlmostEqual(hours, 5, delta=0.01)

    def test_hours_inactive_z_and_offset_forms_are_equal(self):
        instant = datetime.now(timezone.utc) - timedelta(hours=3)
        z_form = instant.strftime("%Y-%m-%dT%H:%M:%SZ")
        offset_form = instant.strftime("%Y-%m-%dT%H:%M:%S+00:00")
        self.assertAlmostEqual(
            check.hours_inactive(z_form),
            check.hours_inactive(offset_form),
            delta=0.001,
        )

    def test_resolve_threshold_uses_per_repo_override(self):
        repo_cfg = {"owner": "o", "repo": "r", "stale_hours": 8}
        cfg = {"default_stale_hours": 20}
        self.assertEqual(check.resolve_threshold(repo_cfg, cfg), 8)

    def test_resolve_threshold_falls_back_to_default(self):
        repo_cfg = {"owner": "o", "repo": "r"}
        cfg = {"default_stale_hours": 20}
        self.assertEqual(check.resolve_threshold(repo_cfg, cfg), 20)

    def test_boundary_19_9_hours_is_not_stale(self):
        ts = (datetime.now(timezone.utc) - timedelta(hours=19.9)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        hours = check.hours_inactive(ts)
        self.assertFalse(hours >= 20)

    def test_boundary_20_1_hours_is_stale(self):
        ts = (datetime.now(timezone.utc) - timedelta(hours=20.1)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        hours = check.hours_inactive(ts)
        self.assertTrue(hours >= 20)

    def test_staleness_driven_by_pushed_at_not_commit_date(self):
        info = {
            "pushed_at": (datetime.now(timezone.utc) - timedelta(hours=1)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "commit_date": (
                datetime.now(timezone.utc) - timedelta(hours=100)
            ).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        hours = check.hours_inactive(info["pushed_at"])
        self.assertFalse(hours >= 20)


class TestNudgeContent(unittest.TestCase):
    def test_format_nudge_contains_repo_hours_and_subject(self):
        repo_cfg = {"owner": "Kaleb-Nim", "repo": "project-nudge"}
        info = {"message": "Fix the thing"}
        text = check.format_nudge(repo_cfg, info, 24.3)
        self.assertIn("Kaleb-Nim/project-nudge", text)
        self.assertRegex(text, r"\d+h")
        self.assertIn("Fix the thing", text)

    def test_format_nudge_has_no_markdownv2_escaping(self):
        repo_cfg = {"owner": "o", "repo": "r"}
        info = {"message": "Fix *the* thing"}
        text = check.format_nudge(repo_cfg, info, 20.0)
        self.assertNotIn("\\", text)

    @staticmethod
    def _make_config_and_state_paths(tmp, repos):
        config_path = Path(tmp) / "config.json"
        state_path = Path(tmp) / "state.json"
        cfg = {
            "default_stale_hours": 20,
            "repos": [{"owner": o, "repo": r} for o, r, _, _ in repos],
        }
        config_path.write_text(json.dumps(cfg))
        return config_path, state_path

    def _run_main(self, repos, tmp):
        """repos: list of (owner, repo, hours_ago, message) tuples."""
        config_path, state_path = self._make_config_and_state_paths(tmp, repos)

        info_by_repo = {}
        for owner, repo, hours_ago, message in repos:
            pushed_at = (
                datetime.now(timezone.utc) - timedelta(hours=hours_ago)
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
            info_by_repo[(owner, repo)] = {
                "sha": "abc123",
                "message": message,
                "commit_date": pushed_at,
                "pushed_at": pushed_at,
                "default_branch": "main",
            }

        def fake_fetch(owner, repo, token):
            return info_by_repo[(owner, repo)]

        with mock.patch.dict(
            os.environ, {"NUDGE_GITHUB_TOKEN": "sekret-token"}
        ), mock.patch("check.DEFAULT_CONFIG_PATH", config_path), mock.patch(
            "check.DEFAULT_STATE_PATH", state_path
        ), mock.patch(
            "check.fetch_repo_activity", fake_fetch
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                exit_code = check.main()
        return exit_code, buf.getvalue(), state_path

    def test_main_all_fresh_prints_empty_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            exit_code, out, _ = self._run_main(
                [("Kaleb-Nim", "project-nudge", 1, "Fresh commit")], tmp
            )
        self.assertEqual(exit_code, 0)
        self.assertEqual(out, "")

    def test_main_one_stale_repo_prints_one_nudge_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            exit_code, out, _ = self._run_main(
                [("Kaleb-Nim", "project-nudge", 25, "Old commit")], tmp
            )
        self.assertEqual(exit_code, 0)
        self.assertIn("Kaleb-Nim/project-nudge", out)
        self.assertIn("Old commit", out)

    def test_main_two_stale_repos_prints_two_blocks_separated_by_blank_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            exit_code, out, _ = self._run_main(
                [
                    ("Kaleb-Nim", "project-nudge", 25, "Old commit A"),
                    ("Kaleb-Nim", "other-repo", 30, "Old commit B"),
                ],
                tmp,
            )
        self.assertEqual(exit_code, 0)
        blocks = out.split("\n\n")
        self.assertEqual(len(blocks), 2)
        self.assertIn("Old commit A", blocks[0])
        self.assertIn("Old commit B", blocks[1])

    def test_state_saved_even_when_no_repo_is_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, state_path = self._run_main(
                [("Kaleb-Nim", "project-nudge", 1, "Fresh commit")], tmp
            )
            self.assertTrue(state_path.exists())
            state = check.load_state(state_path)
            self.assertIn("Kaleb-Nim/project-nudge", state)
            self.assertIsNotNone(
                state["Kaleb-Nim/project-nudge"]["last_activity_at"]
            )


if __name__ == "__main__":
    unittest.main()
