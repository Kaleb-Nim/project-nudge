#!/usr/bin/env bash
set -euo pipefail

# deploy-local.sh — stage src/check.py + a real config.json into
# ~/.hermes/scripts/project-nudge/ so it can be registered as a
# `hermes cron` job. Safe to re-run: never clobbers an existing
# hand-edited config.json.
#
# Deployment layout mismatch fix (see docs/RUNBOOK.md "Known deployment
# quirk"): check.py resolves its config/state paths relative to
# Path(__file__).resolve().parent.parent, which assumes the src/ layout
# of this repo (src/check.py -> repo root). The deployed copy has no
# such subdirectory (~/.hermes/scripts/project-nudge/check.py), so that
# same computation resolves one level too high, to
# ~/.hermes/scripts/ instead of ~/.hermes/scripts/project-nudge/.
# check.py already supports NUDGE_CONFIG_PATH / NUDGE_STATE_PATH env
# var overrides for exactly this situation, so this script points those
# at the deployed location via ~/.hermes/.env rather than hand-editing
# the deployed check.py out of sync with src/.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEPLOY_DIR="$HOME/.hermes/scripts/project-nudge"
ENV_FILE="$HOME/.hermes/.env"

mkdir -p "$DEPLOY_DIR"

cp "$REPO_ROOT/src/check.py" "$DEPLOY_DIR/check.py"
echo "Deployed check.py -> $DEPLOY_DIR/check.py"

if [ ! -f "$DEPLOY_DIR/config.json" ]; then
  cp "$REPO_ROOT/config/config.example.json" "$DEPLOY_DIR/config.json"
  echo "Deployed config.json -> $DEPLOY_DIR/config.json (from template — edit tracked repos before relying on it)"
else
  echo "config.json already exists at $DEPLOY_DIR/config.json — left untouched (never overwritten by re-runs)"
fi

if [ ! -f "$ENV_FILE" ]; then
  touch "$ENV_FILE"
  chmod 600 "$ENV_FILE"
fi

if ! grep -q '^NUDGE_CONFIG_PATH=' "$ENV_FILE"; then
  {
    echo ""
    echo "# project-nudge deploy layout fix: check.py's default path resolution"
    echo "# assumes a src/ subdirectory; the deployed copy has none, so these"
    echo "# overrides point it at the correct ~/.hermes/scripts/project-nudge/ files."
    echo "NUDGE_CONFIG_PATH=$DEPLOY_DIR/config.json"
    echo "NUDGE_STATE_PATH=$DEPLOY_DIR/state.json"
  } >> "$ENV_FILE"
  echo "Added NUDGE_CONFIG_PATH / NUDGE_STATE_PATH overrides to $ENV_FILE"
else
  echo "NUDGE_CONFIG_PATH already present in $ENV_FILE — left untouched"
fi

echo ""
echo "Deployed paths:"
echo "  $DEPLOY_DIR/check.py"
echo "  $DEPLOY_DIR/config.json"
echo "  (state will be written to $DEPLOY_DIR/state.json on first run)"
