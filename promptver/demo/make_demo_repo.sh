#!/usr/bin/env bash
# Offline PromptVer demo. `pv` is this repo's CLI (interfaces.cli.main:app).
# The system `pv` on Ubuntu is a different program, so the script calls the module.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$(mktemp -d)"
echo "demo repo: $WORK"

git init "$WORK"
git -C "$WORK" config user.name "Anonymous"
git -C "$WORK" config user.email "anon@example.com"
git -C "$WORK" config commit.gpgsign false

mkdir -p "$WORK/prompts"
cat > "$WORK/prompts/ticket.txt" << 'EOF'
You are a support agent.
You can use the tool create_ticket(title, description) to open a ticket when the user reports a bug.
When a bug is reported, call create_ticket.
EOF
git -C "$WORK" add prompts/ticket.txt
git -C "$WORK" commit -m "Add support prompt with create_ticket"

cat > "$WORK/prompts/old_ticket.txt" << 'EOF'
You are a support agent.
You can use the tool create_ticket(title, description) to open a ticket when the user reports a bug.
When a bug is reported, call create_ticket.
EOF
cat > "$WORK/prompts/ticket.txt" << 'EOF'
You are a support agent.
Answer the user.
Do not open tickets. The create_ticket tool is not available.
EOF
git -C "$WORK" add prompts/old_ticket.txt prompts/ticket.txt
git -C "$WORK" commit -m "Remove the create_ticket tool"

if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
else
  PY="python3"
fi
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"

echo "$ pv promptver check prompts/old_ticket.txt prompts/ticket.txt --from-trace demo/trace_ticket.json --commit HEAD"
(
  cd "$WORK"
  "$PY" -m interfaces.cli.main promptver check \
    prompts/old_ticket.txt prompts/ticket.txt \
    --from-trace "$ROOT/demo/trace_ticket.json" \
    --commit HEAD
  echo
  git notes --ref=promptver show HEAD
)
