#!/usr/bin/env bash
# Open the Prompt Versioning web UI. Works from any directory — does NOT require `source .venv`.
#
# Usage:
#   ./scripts/pv-ui.sh                    # use current directory as the Git repo to manage
#   ./scripts/pv-ui.sh /path/to/repo    # use that repo
#
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOL_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_BIN="$TOOL_ROOT/.venv/bin"
for name in pvt prompt-version pv; do
  if [[ -x "$VENV_BIN/$name" ]]; then
    CLI="$VENV_BIN/$name"
    break
  fi
done
if [[ -z "${CLI:-}" ]]; then
  echo "No CLI in $VENV_BIN. Install with:" >&2
  echo "  cd $TOOL_ROOT && python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'" >&2
  exit 1
fi
REPO="${1:-$PWD}"
cd "$REPO"
exec "$CLI" ui
