#!/usr/bin/env bash
# Recovery-only WSL launcher. Does not change frozen artifacts or official run_infer.py.
set -euo pipefail
OH=<ANON>
cd "$OH"
if [ -f .venv/bin/activate ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
elif [ -f ${OH001_VENV:-./oh001-venv}/bin/activate ]; then
  # shellcheck disable=SC1091
  source ${OH001_VENV:-./oh001-venv}/bin/activate
fi
CFG="${1:?llm-config json path}"
OUT="${2:?output dir}"
export LLM_API_KEY="<ANON>"
export GROQ_API_KEY="<ANON>"
export LLM_BASE_URL="${LLM_BASE_URL:-https://api.groq.com/openai/v1}"
export PYTHONPATH="<ANON>"
WRAPPER=<ANON>
python "$WRAPPER" \
  --llm-config "$(cat "$CFG")" \
  --eval-ids t01_fix_simple_typo \
  --output-dir "$OUT" \
  --num-workers 1
