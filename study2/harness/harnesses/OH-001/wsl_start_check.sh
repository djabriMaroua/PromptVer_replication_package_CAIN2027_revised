#!/usr/bin/env bash
# Verify OpenHands can start under WSL with the frozen Groq model.
# Latest observed: Python 3.12.14 prints; import openhands hangs while uv sync copies onto /mnt/c.
# Does NOT run scored eval-ids / OLD/NEW tasks.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
export UV_LINK_MODE=copy
OH=<ANON>
cd "$OH"
if [ -f .venv/bin/activate ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
elif [ -f "$HOME/oh001-venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source "$HOME/oh001-venv/bin/activate"
fi
python -V
python -c "import openhands.sdk; print('SDK_OK', openhands.sdk.__file__)"
python tests/integration/run_infer.py --help | head -60
python - <<'PY'
import json, os
model = "groq/qwen/qwen3.8-27b"
print("FROZEN_MODEL", model)
print("GROQ_API_KEY_SET", bool(os.environ.get("GROQ_API_KEY")))
# Construct the official --llm-config JSON only; do not call run_infer on t01.
cfg = {"model": model, "native_tool_calling": False}
print("LLM_CONFIG_JSON", json.dumps(cfg, separators=(",", ":")))
try:
    from openhands.sdk.llm import LLM
    llm = LLM(model=model, native_tool_calling=False)
    print("LLM_OBJECT_OK", type(llm).__name__, getattr(llm, "model", model))
except Exception as e:
    print("LLM_OBJECT_SKIP", type(e).__name__, str(e)[:300])
print("START_CHECK_END")
PY
echo END
