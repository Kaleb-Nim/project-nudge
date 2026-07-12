---
phase: 01-end-to-end-nudge
reviewed: 2026-07-12T07:50:14Z
depth: standard
files_reviewed: 5
files_reviewed_list:
  - src/check.py
  - tests/test_check.py
  - config/config.example.json
  - scripts/deploy-local.sh
  - docs/RUNBOOK.md
findings:
  critical: 0
  warning: 8
  info: 6
  total: 14
status: issues_found
---

# Phase 1: Code Review Report

**Reviewed:** 2026-07-12T07:50:14Z
**Depth:** standard
**Files Reviewed:** 5
**Status:** issues_found

## Summary

Reviewed the Phase 1 end-to-end nudge implementation: the stdlib-only staleness poller (`src/check.py`), its unit tests, the config template, the local deploy script, and the runbook. The core mechanics are solid — atomic state writes are correctly implemented (mkstemp in target dir + fsync + `os.replace` + cleanup on failure), the token is never logged or fallen back from, timestamps are parsed correctly for both `Z` and `+00:00` forms, and all 24 tests pass.

No Critical (security/data-loss) findings. However, the error-handling architecture in `main()` has several robustness defects that collide with the project's stated core value ("detection and delivery must never silently fail"): one bad repo entry aborts polling and delivery for all healthy repos, a typo'd config key produces permanent silent success, the three error paths disagree about whether errors reach stdout (the Telegram delivery channel), and two realistic GitHub API data shapes (empty repo, empty commit message) crash the entire run. The deploy/runbook layer also has a shebang/exec gap and an `.env` append edge that can silently override a hand-edited value.

## Narrative Findings (AI reviewer)

## Warnings

### WR-01: One failing repo aborts polling AND discards already-collected nudges for healthy repos

**File:** `src/check.py:220-241`
**Issue:** The entire repo loop sits inside a single `try`. When repo #2 of 3 raises (renamed/deleted repo → HTTP 404, empty repo → HTTP 409 from `/commits/{branch}`, transient network error), the handler at line 228 does `return 1`: repo #3 is never polled, and any nudge already appended to `nudge_lines` for repo #1 is silently discarded — line 241's print is never reached. A single permanently-broken config entry (e.g., a repo renamed on GitHub) therefore blocks nudge delivery for every healthy repo on every tick, indefinitely. The failure is loud (exit 1), but the RUNBOOK's own deployed config tracks 3 repos, making this a realistic standing risk — and an empty just-created repo is exactly the kind of "started, never shipped" project this tool exists to track.
**Fix:** Isolate failures per repo; still exit non-zero so the failure is surfaced, but poll every repo and print every nudge collected:
```python
errors: list[str] = []
for repo_cfg in cfg.get("repos", []):
    try:
        info = fetch_repo_activity(repo_cfg["owner"], repo_cfg["repo"], token)
        update_state(state, repo_cfg, info)
        hours = hours_inactive(info["pushed_at"])
        if hours >= resolve_threshold(repo_cfg, cfg):
            nudge_lines.append(format_nudge(repo_cfg, info, hours))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"{repo_cfg.get('owner')}/{repo_cfg.get('repo')}: {exc}")
save_state_atomic(state, DEFAULT_STATE_PATH)
if nudge_lines:
    print("\n\n".join(nudge_lines))
if errors:
    print("check.py: repo poll failures:\n" + "\n".join(errors), file=sys.stderr)
    return 1
return 0
```

### WR-02: Three error paths disagree on stdout vs stderr — the fail-loud delivery contract is inconsistent

**File:** `src/check.py:204-207, 212-215, 228-233`
**Issue:** The missing-token path (205-206) and config-load path (213-214) print the error to **both** stderr and stdout; the broad in-loop handler (231-232) prints to **stderr only**. Under `--no-agent --deliver telegram`, stdout is the delivery channel. Whichever behavior Hermes has on non-zero exit, one set of paths is wrong: if Hermes delivers stdout despite exit 1, unexpected loop errors (WR-01's 404/409/network cases) never reach Telegram while token/config errors do; if Hermes suppresses stdout on non-zero exit, the stdout prints at 206/214 are dead code and all three paths rely solely on the (unverified) Hermes watchdog alert the RUNBOOK references at line 138.
**Fix:** Pick one contract and apply it to all three paths. Verify empirically (RUNBOOK's fail-loud test recipe) whether Hermes `--no-agent` delivers stdout on non-zero exit; then either add `print(msg)` to the line-228 handler or remove the stdout prints from the other two and document that error visibility comes from the watchdog.

### WR-03: Missing or typo'd `repos` key silently disables all detection forever (exit 0, empty output)

**File:** `src/check.py:221`
**Issue:** `cfg.get("repos", [])` treats an absent `repos` key as a valid empty list. A hand-edited `config.json` with a typo (`"repositories"`, `"repo"`) or an accidentally deleted array yields exit 0 and empty stdout on every tick — indistinguishable from "all repos fresh." This is precisely the silent detection failure the project's core value forbids, and `load_config`'s own docstring (line 44-45) declares `repos` a required top-level key.
**Fix:** Validate the schema after load and fail loudly:
```python
repos = cfg.get("repos")
if not isinstance(repos, list) or not repos:
    msg = f"check.py failed: config at {DEFAULT_CONFIG_PATH} has no non-empty 'repos' list"
    print(msg, file=sys.stderr)
    return 1
```

### WR-04: Null `pushed_at` and empty commit messages crash the run (unhandled GitHub data shapes)

**File:** `src/check.py:130, 132, 165`
**Issue:** Two legitimate GitHub API responses raise inside the loop (and via WR-01 take down the whole run):
1. Line 130: `commit_obj["commit"]["message"].splitlines()[0]` — an empty commit message (`git commit --allow-empty-message`) makes `splitlines()` return `[]` → `IndexError`.
2. Line 132/165: `repo_obj["pushed_at"]` is `null` for a repo that has never been pushed; `hours_inactive(None)` then fails at `ts.endswith("Z")` with `AttributeError` (and the `/commits/{branch}` call for such a repo returns HTTP 409 even earlier).
**Fix:** Defend both fields:
```python
lines = commit_obj["commit"]["message"].splitlines()
message = lines[0] if lines else "(no commit message)"
```
and in `main()`/`fetch_repo_activity`, treat `pushed_at is None` as "never pushed" — either skip with a stderr note or treat as infinitely stale, but decide explicitly rather than crash.

### WR-05: Per-run timeout budget exceeds Hermes' 120s cron limit at ≥4 repos; docstring claims otherwise

**File:** `src/check.py:100-104, 114`
**Issue:** `_get`'s docstring asserts the 15s timeout ensures the script "cannot exceed Hermes' 120s cron script timeout," but the guarantee is per-call, not per-run: 2 calls/repo × 15s = 30s/repo worst case. The RUNBOOK's deployed config already tracks 3 repos (90s worst case, near the ceiling); a 4th repo makes the worst case 120s+ and the cron job gets killed mid-run during a GitHub slowdown — exactly when serial stalls are likely to hit every request. The config schema explicitly invites "any number of tracked repos" (RUNBOOK line 51-53).
**Fix:** Either enforce a global deadline (compute `deadline = time.monotonic() + 100` and derive each call's timeout from remaining budget, minimum 1s) or lower the per-call timeout and document the max supported repo count. At minimum correct the docstring so the invariant isn't silently trusted.

### WR-06: check.py has no shebang and deploy never sets the executable bit — cron `--script` invocation may fail

**File:** `src/check.py:1`, `scripts/deploy-local.sh:27`, `docs/RUNBOOK.md:92-97`
**Issue:** `src/check.py` begins with a docstring — no `#!/usr/bin/env python3` line — and `deploy-local.sh` copies it without `chmod +x`. The RUNBOOK registers it as `hermes cron create ... --script project-nudge/check.py`. If Hermes exec()s the script file directly (rather than dispatching `.py` files to its own interpreter), every scheduled tick fails with a permission/ENOEXEC error. Nothing in this repo verifies which invocation mode Hermes uses.
**Fix:** Add `#!/usr/bin/env python3` as line 1 of `src/check.py` and `chmod +x "$DEPLOY_DIR/check.py"` in the deploy script. Both are harmless if Hermes runs the file through Python itself, and they close the failure mode if it doesn't. Confirm once via `hermes cron run <job_id>` per the RUNBOOK.

### WR-07: A state-save failure suppresses already-computed nudges

**File:** `src/check.py:234-241`
**Issue:** `save_state_atomic` runs in the `finally` block **before** line 241 prints `nudge_lines`. If the save raises (disk full, permissions on `~/.hermes/scripts/project-nudge/`), the exception propagates out of `main()` uncaught — traceback on stderr, and valid, already-detected nudges are never printed/delivered. In Phase 1, state is not used for any gating decision (no dedup yet), so persistence is strictly less important than delivery; the current ordering inverts that priority.
**Fix:** Wrap the save so delivery still happens:
```python
finally:
    try:
        save_state_atomic(state, DEFAULT_STATE_PATH)
    except OSError as exc:
        print(f"check.py: state save failed: {exc}", file=sys.stderr)
```
(Then decide explicitly whether a save failure alone warrants exit 1; either way, print nudges first.)

### WR-08: deploy-local.sh's `.env` idempotency guard only checks `NUDGE_CONFIG_PATH` — can duplicate and silently override a hand-edited `NUDGE_STATE_PATH`

**File:** `scripts/deploy-local.sh:42-54`
**Issue:** The append guard is `grep -q '^NUDGE_CONFIG_PATH='` alone, but the block appends **both** variables. If `~/.hermes/.env` already contains a hand-edited `NUDGE_STATE_PATH` (or either var written as `export NUDGE_STATE_PATH=...`, which the `^NUDGE_CONFIG_PATH=` anchor also misses), the script appends a second definition. Under last-wins dotenv parsing, the appended default silently overrides the hand-edited value — contradicting the script's own header claim (lines 5-7) that re-runs "never clobber" hand edits.
**Fix:** Guard each variable independently and match optional `export `:
```bash
add_env_var() {
  local name="$1" value="$2"
  if ! grep -Eq "^(export )?${name}=" "$ENV_FILE"; then
    echo "${name}=${value}" >> "$ENV_FILE"
  fi
}
add_env_var NUDGE_CONFIG_PATH "$DEPLOY_DIR/config.json"
add_env_var NUDGE_STATE_PATH "$DEPLOY_DIR/state.json"
```

## Info

### IN-01: Missing-token test leaks error text to real stdout during the test run

**File:** `tests/test_check.py:181-197`
**Issue:** `test_missing_token_env_var_fails_loud_never_unauthenticated` calls `check.main()` without redirecting stdout/stderr, so the full "NUDGE_GITHUB_TOKEN is not set..." message prints into the test runner's output on every run (confirmed by executing the suite). Noisy output masks real diagnostics in CI logs.
**Fix:** Wrap the call in `contextlib.redirect_stdout(io.StringIO())` (and `redirect_stderr`), as `_run_main` already does — and assert on the captured text, which strengthens the test.

### IN-02: RUNBOOK documents a 3-repo deployed config the shipped template does not produce

**File:** `docs/RUNBOOK.md:53-64`, `config/config.example.json`
**Issue:** The RUNBOOK states "The deployed config currently tracks" three repos (`project-nudge`, `overlay-notes`, `nim-kaleb`), but `config.example.json` — the file `deploy-local.sh` installs on a fresh machine — contains only `project-nudge`. A fresh deploy silently tracks one repo while the operator doc claims three.
**Fix:** Either add the two extra repos to `config.example.json`, or reword the RUNBOOK to make clear the JSON block describes one specific machine's hand-edited config, not the template output.

### IN-03: No config schema validation — malformed values produce cryptic or crashing behavior

**File:** `src/check.py:174-178, 221-226`
**Issue:** Beyond WR-03: a missing `default_stale_hours` surfaces as `check.py failed unexpectedly: 'default_stale_hours'` (a bare KeyError repr — cryptic in a Telegram/watchdog alert); an explicit `"stale_hours": null` in a repo entry makes `resolve_threshold` return `None` and `hours >= None` raises `TypeError`; a repo entry missing `owner`/`repo` raises KeyError mid-loop.
**Fix:** Validate config shape once after `load_config` (required keys present, thresholds numeric) and emit one clear message naming the offending entry.

### IN-04: URL path components interpolated without percent-encoding

**File:** `src/check.py:123-127`
**Issue:** `owner`, `repo` (from the local config file), and `branch` (from the GitHub API response) are f-string-interpolated into request URLs raw. A branch name or config value containing URL-significant characters would produce a malformed request or an unintended path. Low practical risk (config is operator-controlled; default branch names are conventionally safe), but free to harden.
**Fix:** `from urllib.parse import quote` and wrap each segment: `quote(owner, safe='')`, `quote(branch, safe='')`.

### IN-05: Corrupted or empty state.json produces a raw traceback on every tick until manual intervention

**File:** `src/check.py:52-60, 217`
**Issue:** `load_state` is called at line 217 outside any handler; a zero-byte or corrupted `state.json` (e.g., a stray `touch`, disk issue) raises `json.JSONDecodeError` as an uncaught traceback, and every subsequent tick fails the same way until someone deletes the file. The atomic writer makes self-inflicted corruption unlikely, but recovery still requires manual action for a file that is fully reconstructible from the next successful poll.
**Fix:** Catch `json.JSONDecodeError` in `load_state`, log the corruption to stderr, rename the bad file aside (e.g., `state.json.corrupt`), and return `{}`.

### IN-06: deploy-local.sh only enforces 0600 on `.env` when it creates the file

**File:** `scripts/deploy-local.sh:37-40`
**Issue:** `chmod 600` runs only inside the `[ ! -f "$ENV_FILE" ]` branch. A pre-existing `~/.hermes/.env` with looser permissions (the file that will hold the GitHub PAT per RUNBOOK line 13) is left as-is, silently violating the RUNBOOK's chmod-600 prerequisite.
**Fix:** Move `chmod 600 "$ENV_FILE"` outside the conditional so every run enforces it.

---

_Reviewed: 2026-07-12T07:50:14Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
