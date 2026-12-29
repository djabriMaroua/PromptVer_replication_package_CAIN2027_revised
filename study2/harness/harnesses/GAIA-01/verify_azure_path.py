"""Verify GAIA-01 Azure GPT-4.1 path via localhost Lemonade-compat shim.

Does not run the official scored benchmark and does not inject OLD/NEW artifacts.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback
from pathlib import Path

HARNESS = Path(__file__).resolve().parent
STUDY = HARNESS.parents[2]
CHECKOUT = STUDY / "_work" / "checkouts" / "GAIA-01"
VENV_PY = STUDY / "_work" / "venv_GAIA-01" / "Scripts" / "python.exe"
FIXTURES = HARNESS / "fixtures"


def _load_dotenv() -> None:
    env_path = STUDY / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def main() -> int:
    _load_dotenv()
    sys.path.insert(0, str(HARNESS))
    sys.path.insert(0, str(CHECKOUT / "src"))
    sys.path.insert(0, str(CHECKOUT / "hub" / "agents" / "email" / "python"))
    sys.path.insert(0, str(CHECKOUT))
    sys.path.insert(0, str(CHECKOUT / "tests" / "fixtures" / "email"))
    os.chdir(CHECKOUT)

    from lemonade_azure_shim import CTX_SIZE, DEFAULT_PORT, MODEL_ID, serve

    port = int(os.environ.get("GAIA_SHIM_PORT", str(DEFAULT_PORT)))
    base = f"http://127.0.0.1:{port}/api/v1"
    httpd = serve("127.0.0.1", port)
    print(f"SHIM_UP {base}")

    import urllib.request

    health = json.loads(urllib.request.urlopen(f"{base}/health", timeout=10).read())
    print("HEALTH_STATUS", health.get("status"))
    print("HEALTH_CTX", health.get("all_models_loaded", [{}])[0].get("recipe_options"))

    # Non-scored Azure pong through the shim (not gaia eval benchmark).
    pong_body = json.dumps(
        {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": "Reply with the single word pong."}],
            "max_tokens": 8,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/chat/completions",
        data=pong_body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    pong = json.loads(urllib.request.urlopen(req, timeout=60).read())
    usage = pong.get("usage") or {}
    content = (
        ((pong.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    )
    print("PONG_CONTENT_LEN", len(content))
    print("PONG_USAGE_KEYS", sorted(usage.keys()))
    print("PONG_MODEL", pong.get("model"))

    mbox = FIXTURES / "synthetic_inbox.mbox"
    gt = FIXTURES / "ground_truth.json"
    print("MBOX_EXISTS", mbox.is_file(), "GT_EXISTS", gt.is_file())

    os.environ["GAIA_MEMORY_DISABLED"] = "1"
    os.environ["LEMONADE_BASE_URL"] = base

    from gaia.eval.benchmark import _verify_ctx_readback
    from gaia.llm.lemonade_client import LemonadeClient
    from gaia_agent_email.agent import EmailTriageAgent
    from gaia_agent_email.config import EmailAgentConfig
    from fake_gmail import FakeGmailBackend

    client = LemonadeClient(base_url=base, keep_alive=True, verbose=False, ctx_size_override=CTX_SIZE)
    readback = _verify_ctx_readback(client, MODEL_ID, CTX_SIZE)
    print("CTX_READBACK", readback)

    tmp = tempfile.mkdtemp(prefix="gaia-ready-")
    config = EmailAgentConfig(
        model_id=MODEL_ID,
        base_url=base,
        gmail_backend=FakeGmailBackend(str(mbox)),
        db_path=str(Path(tmp) / "state.db"),
        show_stats=False,
        silent_mode=True,
        ctx_size=CTX_SIZE,
        memory_enabled=False,
        start_scheduler=False,
    )
    agent = EmailTriageAgent(config=config)
    print("AGENT_CONSTRUCTED", type(agent).__name__)
    print("AGENT_MODEL", getattr(agent, "model_id", None) or config.model_id)
    print("NO_SCORED_BENCHMARK")
    httpd.shutdown()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
