#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
source "$HOME/oh001-venv/bin/activate"
OH=<ANON>
cd "$OH"
uv sync --python "$HOME/oh001-venv/bin/python"
python -V
python -c "import openhands.sdk; print('SDK_OK', openhands.sdk.__file__)"
python tests/integration/run_infer.py --help | head -50
echo END
