#!/usr/bin/env bash
# demo-nudge.sh — fire a real Telegram nudge on demand, for live demos.
#
# The staleness threshold is config, not code. This script:
#   1. backs up the deployed config (~/.hermes/scripts/project-nudge/config.json)
#   2. sets every threshold to 0h (everything is instantly "stale")
#   3. fires the project-nudge cron job once through the REAL Hermes
#      delivery path (hermes cron run — same env sanitization as a
#      scheduled fire, so this is an honest end-to-end demo)
#   4. restores the original config, even on failure (trap)
#
# Usage:
#   bash scripts/demo-nudge.sh [job_id]
# job_id is optional — when omitted, it is looked up from `hermes cron list`
# by the job name "project-nudge".
set -euo pipefail

DEPLOY_DIR="$HOME/.hermes/scripts/project-nudge"
CONFIG="$DEPLOY_DIR/config.json"
BACKUP="$DEPLOY_DIR/config.json.pre-demo"

if ! command -v hermes >/dev/null 2>&1; then
  echo "ERROR: hermes CLI not found on PATH." >&2
  exit 1
fi

if [[ ! -f "$CONFIG" ]]; then
  echo "ERROR: deployed config not found at $CONFIG" >&2
  echo "Run 'bash scripts/deploy-local.sh' first (see docs/RUNBOOK.md)." >&2
  exit 1
fi

JOB_ID="${1:-}"
if [[ -z "$JOB_ID" ]]; then
  # Look the job id up by name from `hermes cron list`. The id is the first
  # whitespace-delimited token on the line naming the job.
  JOB_ID="$(hermes cron list 2>/dev/null | awk '/project-nudge/ {print $1; exit}')"
fi
if [[ -z "$JOB_ID" ]]; then
  echo "ERROR: could not find a 'project-nudge' cron job in 'hermes cron list'." >&2
  echo "Register it first (see docs/RUNBOOK.md), or pass the job id explicitly:" >&2
  echo "  bash scripts/demo-nudge.sh <job_id>" >&2
  exit 1
fi

cp "$CONFIG" "$BACKUP"
restore() {
  if [[ -f "$BACKUP" ]]; then
    mv "$BACKUP" "$CONFIG"
    echo "[demo] original config restored."
  fi
}
trap restore EXIT

python3 - "$CONFIG" <<'PY'
import json, sys
path = sys.argv[1]
with open(path) as f:
    cfg = json.load(f)
cfg["default_stale_hours"] = 0
for repo in cfg.get("repos", []):
    if "stale_hours" in repo:
        repo["stale_hours"] = 0
with open(path, "w") as f:
    json.dump(cfg, f, indent=2)
PY
echo "[demo] thresholds set to 0h — every tracked repo is now 'stale'."

echo "[demo] firing cron job $JOB_ID through the real Hermes delivery path..."
hermes cron run "$JOB_ID"

echo "[demo] done — check Telegram. (Config restore happens automatically.)"
