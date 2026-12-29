"""Local Lemonade-compat shim that forwards chat to frozen Azure GPT-4.1.

Harness-only. Does not edit the GAIA checkout, prompts, oracles, or task set.
Binds loopback so EmailAgentConfig AC3 allowlist is satisfied.

No scored OLD/NEW benchmark is started by this module.
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


CTX_SIZE = 32768
DEFAULT_PORT = 13307
MODEL_ID = "gpt-4.1"


def _load_dotenv() -> None:
    env_path = Path(__file__).resolve().parents[3] / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


def _azure_chat_url() -> str:
    endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT", "").rstrip("/")
    if not endpoint:
        raise RuntimeError("AZURE_OPENAI_ENDPOINT is not set")
    api_version = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21")
    deployment = os.environ.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or os.environ.get(
        "AZURE_OPENAI_DEPLOYMENT", MODEL_ID
    )
    return (
        f"{endpoint}/openai/deployments/{deployment}/chat/completions"
        f"?api-version={api_version}"
    )


def _forward_azure_chat(body: dict[str, Any]) -> dict[str, Any]:
    key = os.environ.get("AZURE_OPENAI_API_KEY", "")
    if not key:
        raise RuntimeError("AZURE_OPENAI_API_KEY is not set")
    url = _azure_chat_url()
    payload = dict(body)
    payload.pop("stream", None)
    allowed = {
        "messages",
        "model",
        "temperature",
        "max_tokens",
        "max_completion_tokens",
        "top_p",
        "n",
        "stop",
        "presence_penalty",
        "frequency_penalty",
        "logit_bias",
        "user",
        "tools",
        "tool_choice",
        "response_format",
        "seed",
    }
    payload = {k: v for k, v in payload.items() if k in allowed}
    payload["model"] = os.environ.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or payload.get(
        "model", MODEL_ID
    )
    req = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "api-key": key,
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        for ch in result.get("choices") or []:
            msg = ch.get("message")
            if isinstance(msg, dict) and msg.get("content") is None:
                msg["content"] = ""
        usage = result.get("usage")
        if not isinstance(usage, dict):
            result["usage"] = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            }
        return result
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"azure_http={exc.code} body={raw}") from exc
    except Exception as exc:  # pylint: disable=broad-except
        raise RuntimeError(f"azure_exc={type(exc).__name__}") from exc


def _health_payload(model_id: str, ctx_size: int) -> dict[str, Any]:
    return {
        "status": "ok",
        "version": "shim-azure-gpt-4.1",
        "context_size": ctx_size,
        "all_models_loaded": [
            {
                "model_name": model_id,
                "id": model_id,
                "type": "llm",
                "checkpoint": model_id,
                "recipe_options": {"ctx_size": ctx_size},
            }
        ],
    }


def _models_payload(model_id: str) -> dict[str, Any]:
    return {
        "object": "list",
        "data": [
            {
                "id": model_id,
                "object": "model",
                "owned_by": "azure-shim",
                "labels": [],
            }
        ],
    }


class ShimHandler(BaseHTTPRequestHandler):
    server_version = "GAIALemonadeAzureShim/1.0"
    model_id = MODEL_ID
    ctx_size = CTX_SIZE

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[shim] {self.address_string()} {fmt % args}")

    def _json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/")
        if path.endswith("/health"):
            self._json(200, _health_payload(self.model_id, self.ctx_size))
            return
        if path.endswith("/models"):
            self._json(200, _models_payload(self.model_id))
            return
        if path.endswith("/system-info"):
            self._json(
                200,
                {
                    "devices": {
                        "cpu": {"available": True, "name": "shim"},
                        "amd_igpu": {"available": False},
                        "amd_dgpu": [],
                        "amd_npu": {"available": False},
                    }
                },
            )
            return
        if path.endswith("/stats"):
            self._json(200, {"time_to_first_token": 0.0, "tokens_per_second": 0.0})
            return
        self._json(404, {"error": f"unknown GET {path}"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/")
        body = self._read_json()
        if path.endswith("/load"):
            name = body.get("model_name") or body.get("model") or self.model_id
            ctx = int(body.get("ctx_size") or self.ctx_size)
            type(self).model_id = str(name)
            type(self).ctx_size = ctx
            self._json(200, {"status": "success", "model_name": name, "ctx_size": ctx})
            return
        if path.endswith("/chat/completions"):
            try:
                result = _forward_azure_chat(body)
            except Exception as exc:  # pylint: disable=broad-except
                self._json(502, {"error": str(exc)})
                return
            self._json(200, result)
            return
        if path.endswith("/embeddings"):
            texts = body.get("input") or [""]
            if isinstance(texts, str):
                texts = [texts]
            self._json(
                200,
                {
                    "object": "list",
                    "data": [
                        {"object": "embedding", "index": i, "embedding": [0.0] * 8}
                        for i, _ in enumerate(texts)
                    ],
                },
            )
            return
        self._json(404, {"error": f"unknown POST {path}"})


def serve(host: str = "127.0.0.1", port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    _load_dotenv()
    httpd = ThreadingHTTPServer((host, port), ShimHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


if __name__ == "__main__":
    _load_dotenv()
    port = int(os.environ.get("GAIA_SHIM_PORT", str(DEFAULT_PORT)))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), ShimHandler)
    print(f"GAIA_SHIM_LISTEN 127.0.0.1:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
