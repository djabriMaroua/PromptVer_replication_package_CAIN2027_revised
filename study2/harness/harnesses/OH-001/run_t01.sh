#!/usr/bin/env bash
# Harness-only WSL launcher. Does not change frozen artifacts or the official run_infer.py.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
OH=<ANON>
cd "$OH"
if [ -f .venv/bin/activate ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
elif [ -f "$HOME/oh001-venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source "$HOME/oh001-venv/bin/activate"
fi
CFG="${1:?llm-config json path}"
OUT="${2:?output dir}"
# Frozen overlay: export Groq key into WSL. Official run_infer checks LLM_API_KEY.
export LLM_API_KEY="<ANON>"
export GROQ_API_KEY="<ANON>"
export LLM_BASE_URL="${LLM_BASE_URL:-https://api.groq.com/openai/v1}"
export PYTHONPATH="$OH:$OH/openhands-sdk:$OH/openhands-tools:${PYTHONPATH:-}"
python tests/integration/run_infer.py \
  --llm-config "$(cat "$CFG")" \
  --eval-ids t01_fix_simple_typo \
  --output-dir "$OUT" \
  --num-workers 1
