#!/usr/bin/env bash
set -euo pipefail
cd <ANON>
source .venv/bin/activate
export PYTHONPATH="$PWD/openhands-sdk:$PWD/openhands-tools:$PWD"
python -c "from pydantic import BaseModel, ConfigDict; from openhands.sdk.logger import get_logger; print('OH_IMPORT_OK')"
