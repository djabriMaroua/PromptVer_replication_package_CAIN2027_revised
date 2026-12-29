"""Loopback OpenAI-v1 shim that forwards Cline chat to frozen Azure GPT-4.1.

Harness-only. Does not change smoke command, artifacts, or executor mapping.
Rewrites smoke model id azure/gpt-4.1 to the frozen Azure deployment name.
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

DEFAULT_PORT = 13308
MODEL_ALIASES = {
    "azure/gpt-4.1",
    "gpt-4.1",
    "<ANON>",
    "openai/gpt-4.1",
}


def _load_dotenv() -> None:
    env_path = Path(__file__).resolve().parents[3] / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def _deployment() -> str:
    return os.environ.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or os.environ.get(
        "AZURE_OPENAI_DEPLOYMENT_NAME"
    ) or "<ANON>"


def _azure_chat_url() -> str:
    endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT", "").rstrip("/")
    api_version = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21")
    return (
        f"{endpoint}/openai/deployments/{_deployment()}/chat/completions"
        f"?api-version={api_version}"
    )


def _forward_azure_chat(body: dict[str, Any]) -> dict[str, Any]:
    key = os.environ.get("AZURE_OPENAI_API_KEY", "")
    if not key:
        raise RuntimeError("AZURE_OPENAI_API_KEY is not set")
    payload = dict(body)
    payload.pop("stream", None)
    model = str(payload.get("model") or "")
    if model.lower() in {m.lower() for m in MODEL_ALIASES} or not model:
        payload["model"] = _deployment()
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
    req = Request(
        _azure_chat_url(),
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "api-key": key},
        method="POST",
    )
    try:
        with urlopen(req, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"azure_http={exc.code} body={raw}") from exc


class ShimHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[cline-shim] {self.address_string()} {fmt % args}")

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
        if path.endswith("/models") or path.endswith("/v1/models"):
            dep = _deployment()
            self._json(
                200,
                {
                    "object": "list",
                    "data": [
                        {"id": dep, "object": "model", "owned_by": "azure-shim"},
                        {"id": "gpt-4.1", "object": "model", "owned_by": "azure-shim"},
                        {"id": "azure/gpt-4.1", "object": "model", "owned_by": "azure-shim"},
                    ],
                },
            )
            return
        self._json(200, {"status": "ok"})

    def _sse(self, payload: dict[str, Any]) -> None:
        raw = ("data: " + json.dumps(payload) + "\n\n" + "data: [DONE]\n\n").encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/")
        body = self._read_json()
        if path.endswith("/chat/completions"):
            want_stream = bool(body.get("stream"))
            try:
                result = _forward_azure_chat(body)
            except Exception as exc:  # pylint: disable=broad-except
                self._json(502, {"error": {"message": str(exc), "type": "shim_azure"}})
                return
            if want_stream:
                choice = (result.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                delta = {k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")}
                chunk = {
                    "id": result.get("id") or "cline-shim",
                    "object": "chat.completion.chunk",
                    "model": result.get("model") or _deployment(),
                    "choices": [
                        {
                            "index": 0,
                            "delta": delta,
                            "finish_reason": choice.get("finish_reason") or "stop",
                        }
                    ],
                }
                self._sse(chunk)
            else:
                self._json(200, result)
            return
        self._json(404, {"error": f"unknown POST {path}"})


if __name__ == "__main__":
    _load_dotenv()
    port = int(os.environ.get("CLINE_SHIM_PORT", str(DEFAULT_PORT)))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), ShimHandler)
    print(f"CLINE_AZURE_SHIM 127.0.0.1:{port} deployment={_deployment()}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
