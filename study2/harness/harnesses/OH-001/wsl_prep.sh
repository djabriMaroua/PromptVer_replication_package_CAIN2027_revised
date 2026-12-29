#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
echo "START $(date -Iseconds)"
echo "python3=$(command -v python3) $(python3 --version 2>&1)"
if ! command -v uv >/dev/null 2>&1; then
  curl --max-time 60 -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$PATH"
uv --version
uv python install 3.12 --preview || uv python install 3.12
OH=<ANON>
VENV="$HOME/oh001-venv"
if [ ! -d "$VENV" ]; then
  uv venv "$VENV" --python 3.12
fi
# shellcheck disable=SC1091
source "$VENV/bin/activate"
python -V
uv pip install -e "$OH" --python "$VENV/bin/python" || true
python -c "import sys; print('PY', sys.version)"
python "$OH/tests/integration/run_infer.py" --help | head -40 || true
echo "END $(date -Iseconds)"
