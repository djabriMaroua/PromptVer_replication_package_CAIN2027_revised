"""DEEP-01 scored-run readiness dry-run. Not a scored OLD/NEW experiment.

Does not print secrets. Does not disable LangSmith tracing.
Does not modify frozen artifacts, hashes, oracles, or executor mapping.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

STUDY = Path(__file__).resolve().parents[3]
WORK = STUDY / "_work"
CHECKOUT = WORK / "checkouts" / "DEEP-01"
ARTIFACTS = STUDY / "artifacts" / "DEEP-01"
MANIFEST = STUDY / "ARTIFACT_MANIFEST.csv"
DEST_REL = "libs/deepagents/deepagents/middleware/memory.py"
DEST = CHECKOUT / DEST_REL.replace("/", os.sep)
OUT_DIR = WORK / "readiness" / "DEEP-01"
PYTEST = WORK / "venv312" / "Scripts" / "pytest.exe"
ENV_FILES = [
    STUDY / ".env",
    WORK / "pilot" / "DEEP-01" / ".env",
]
SECRET_KEYS = (
    "AZURE_OPENAI_API_KEY",
    "LANGSMITH_API_KEY",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GROQ_API_KEY",
    "AZURE_LLAMA_API_KEY",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_dotenv(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.is_file():
        return env
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        env[key.strip()] = val.strip().strip('"').strip("'")
    return env


def merged_dotenv() -> dict[str, str]:
    merged: dict[str, str] = {}
    for path in ENV_FILES:
        merged.update(load_dotenv(path))
    for key, val in os.environ.items():
        if val:
            merged[key] = val
    return merged


def secret_values(dotenv: dict[str, str]) -> list[str]:
    vals = [dotenv[k] for k in SECRET_KEYS if dotenv.get(k)]
    return [v for v in vals if v and len(v) >= 8]


def redact(text: str, secrets: list[str]) -> str:
    out = text
    for secret in secrets:
        if secret:
            out = out.replace(secret, "<REDACTED>")
    out = re.sub(r"lsv2_[A-Za-z0-9_]+", "<REDACTED_LS_KEY>", out)
    return out


def git(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=CHECKOUT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "scored_old_new": False,
    }
    dotenv = merged_dotenv()
    secrets = secret_values(dotenv)

    ls_key = dotenv.get("LANGSMITH_API_KEY") or ""
    tracing = (dotenv.get("LANGSMITH_TRACING") or os.environ.get("LANGSMITH_TRACING") or "").lower()
    if tracing != "true":
        tracing = "true"  # required overlay; do not bypass LangSmith
    report["env_files"] = {str(p): p.is_file() for p in ENV_FILES}
    report["langsmith_key_present"] = bool(ls_key)
    report["langsmith_key_len"] = len(ls_key)
    report["langsmith_tracing"] = tracing
    report["azure_key_present"] = bool(dotenv.get("AZURE_OPENAI_API_KEY"))
    report["azure_endpoint_present"] = bool(dotenv.get("AZURE_OPENAI_ENDPOINT"))
    print("LANGSMITH_API_KEY_PRESENT", report["langsmith_key_present"])
    print("LANGSMITH_TRACING", tracing)
    print("AZURE_KEY_PRESENT", report["azure_key_present"])
    print("AZURE_ENDPOINT_PRESENT", report["azure_endpoint_present"])
    if not ls_key:
        report["blocker"] = "BLOCKED_LANGSMITH_KEY"
        (OUT_DIR / "readiness.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("FAIL no LANGSMITH_API_KEY")
        return 2

    os.environ["LANGSMITH_API_KEY"] = ls_key
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGCHAIN_TRACING_V2"] = "true"

    auth_ok = False
    auth_layer = None
    try:
        from langsmith import Client

        client = Client()
        info = client.info
        auth_ok = info is not None
        auth_layer = type(info).__name__ if info is not None else "empty_info"
    except Exception as exc:  # pylint: disable=broad-except
        auth_ok = False
        auth_layer = type(exc).__name__
        report["langsmith_auth_error_type"] = type(exc).__name__
        report["langsmith_auth_error"] = redact(str(exc), secrets)[:400]
    report["langsmith_auth_ok"] = auth_ok
    report["langsmith_auth_layer"] = auth_layer
    print("LANGSMITH_AUTH_OK", auth_ok, auth_layer)
    if not auth_ok:
        report["blocker"] = "BLOCKED_LANGSMITH_KEY"
        (OUT_DIR / "readiness.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("FAIL LangSmith auth")
        return 3

    manifest_rows = {}
    with MANIFEST.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["case_id"] == "DEEP-01":
                manifest_rows[row["arm"]] = row
    hashes = {}
    for arm in ("OLD", "NEW"):
        rec = manifest_rows[arm]
        art = STUDY / rec["local_artifact_path"].replace("/", os.sep)
        expected = rec["sha256"].strip()
        got = sha256_file(art)
        hashes[arm] = {
            "expected": expected,
            "artifact": got,
            "match": got == expected,
        }
        print(f"ARTIFACT_{arm}_MATCH", got == expected)
    report["artifact_hashes"] = hashes
    if not hashes["OLD"]["match"] or not hashes["NEW"]["match"]:
        report["blocker"] = "HASH_MISMATCH"
        (OUT_DIR / "readiness.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("FAIL artifact hash mismatch")
        return 4

    pin_before = sha256_file(DEST)
    print("PIN_MEMORY_SHA256_PREFIX", pin_before[:16])
    report["pin_before"] = pin_before
    report["pin_matches_new"] = pin_before == hashes["NEW"]["expected"]

    # Inject OLD then restore (hash proof only; not a scored run).
    old_bytes = (ARTIFACTS / "OLD" / "memory.py").read_bytes()
    new_bytes = (ARTIFACTS / "NEW" / "memory.py").read_bytes()
    DEST.write_bytes(old_bytes)
    old_injected = sha256_file(DEST)
    DEST.write_bytes(new_bytes)
    new_injected = sha256_file(DEST)
    restore = git(["checkout", "--", DEST_REL.replace("\\", "/")])
    restored = sha256_file(DEST)
    report["inject_restore"] = {
        "old_injected_match": old_injected == hashes["OLD"]["expected"],
        "new_injected_match": new_injected == hashes["NEW"]["expected"],
        "git_checkout_code": restore.returncode,
        "restored_matches_new": restored == hashes["NEW"]["expected"],
        "restored": restored,
    }
    print("INJECT_OLD_MATCH", report["inject_restore"]["old_injected_match"])
    print("INJECT_NEW_MATCH", report["inject_restore"]["new_injected_match"])
    print("RESTORE_MATCH_NEW", report["inject_restore"]["restored_matches_new"])

    env = os.environ.copy()
    azure_key = dotenv.get("AZURE_OPENAI_API_KEY") or ""
    endpoint = (dotenv.get("AZURE_OPENAI_ENDPOINT") or "").rstrip("/")
    env["LANGSMITH_API_KEY"] = ls_key
    env["LANGSMITH_TRACING"] = "true"
    env["LANGCHAIN_TRACING_V2"] = "true"
    env["AZURE_OPENAI_API_KEY"] = azure_key
    env["AZURE_OPENAI_ENDPOINT"] = dotenv.get("AZURE_OPENAI_ENDPOINT") or ""
    env["AZURE_OPENAI_API_VERSION"] = dotenv.get("AZURE_OPENAI_API_VERSION") or "2024-12-01-preview"
    env["OPENAI_API_VERSION"] = env["AZURE_OPENAI_API_VERSION"]
    env["OPENAI_API_KEY"] = azure_key
    env["OPENAI_BASE_URL"] = endpoint + "/openai/v1"
    env["AZURE_OPENAI_DEPLOYMENT_NAME"] = (
        dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"
    )
    env["AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"] = env["AZURE_OPENAI_DEPLOYMENT_NAME"]
    # Azure v1 Chat Completions uses the deployment as the `model` field.
    # Frozen executor remains Azure GPT-4.1; this is the existing deployment name.
    azure_model = env["AZURE_OPENAI_DEPLOYMENT_NAME"]
    env["PYTHONUTF8"] = "1"

    cmd = [
        str(PYTEST),
        "libs/evals/tests/evals/test_memory.py::test_memory_basic_recall",
        "--model",
        azure_model,
        "-q",
        "-s",
        "--tb=short",
        "-o",
        "addopts=",
    ]
    print("PYTEST_START")
    proc = subprocess.run(
        cmd,
        cwd=CHECKOUT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=420,
    )
    stdout = redact(proc.stdout or "", secrets)
    stderr = redact(proc.stderr or "", secrets)
    (OUT_DIR / "pytest_stdout.txt").write_text(stdout, encoding="utf-8")
    (OUT_DIR / "pytest_stderr.txt").write_text(stderr, encoding="utf-8")
    combined = stdout + "\n" + stderr
    passed = bool(re.search(r"1 passed", combined))
    failed = bool(re.search(r"[1-9]\d* failed", combined))
    azure_reached = bool(
        re.search(r"gpt-4\.1", combined, re.I)
        and not re.search(r"LangSmithAuthError|Invalid token|401 Client Error", combined)
        and not re.search(r"DeploymentNotFound", combined)
    )
    if passed:
        azure_reached = True
    usage = {
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
    }
    for key, pat in (
        ("prompt_tokens", r"prompt_tokens[=: ]+(\d+)"),
        ("completion_tokens", r"completion_tokens[=: ]+(\d+)"),
        ("total_tokens", r"total_tokens[=: ]+(\d+)"),
    ):
        match = re.search(pat, combined)
        if match:
            usage[key] = int(match.group(1))
    for key, pat in (
        ("prompt_tokens", r'"input_tokens":\s*(\d+)'),
        ("completion_tokens", r'"output_tokens":\s*(\d+)'),
    ):
        if usage[key] is None:
            match = re.search(pat, combined)
            if match:
                usage[key] = int(match.group(1))
    report["pytest_model"] = azure_model
    report["deployment_not_found"] = bool(re.search(r"DeploymentNotFound", combined))
    report["pytest_returncode"] = proc.returncode
    report["pytest_passed"] = passed and not failed
    report["azure_gpt41_reached"] = azure_reached
    report["usage"] = usage
    report["behavioral_metric_computable"] = passed or failed
    report["turbo_widget_mentioned"] = "TurboWidget" in combined
    report["langsmith_401"] = bool(re.search(r"Invalid token|LangSmithAuthError", combined))
    print("PYTEST_RETURNCODE", proc.returncode)
    print("PYTEST_PASSED", report["pytest_passed"])
    print("AZURE_REACHED", azure_reached)
    print("USAGE_KEYS", {k: v is not None for k, v in usage.items()})
    print("BEHAVIORAL_COMPUTABLE", report["behavioral_metric_computable"])
    print("LS_401", report["langsmith_401"])

    restore2 = git(["checkout", "--", DEST_REL.replace("\\", "/")])
    status = git(["status", "--porcelain"])
    report["final_restore_code"] = restore2.returncode
    report["git_status"] = status.stdout.strip()
    report["git_clean"] = status.stdout.strip() == ""
    print("GIT_CLEAN", report["git_clean"])
    if status.stdout.strip():
        print("GIT_STATUS_NONEMPTY")

    if report["pytest_passed"] and auth_ok and report["inject_restore"]["restored_matches_new"]:
        report["readiness"] = "READY_FOR_SCORED_RUN"
        report["blocker"] = None
    elif report["langsmith_401"] or not auth_ok:
        report["readiness"] = "BLOCKED_LANGSMITH_KEY"
        report["blocker"] = "BLOCKED_LANGSMITH_KEY"
    else:
        report["readiness"] = "BLOCKED_HARNESS"
        report["blocker"] = "pytest_failed_after_langsmith_auth"
    (OUT_DIR / "readiness.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("READINESS", report["readiness"])
    return 0 if report["readiness"] == "READY_FOR_SCORED_RUN" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.TimeoutExpired:
        print("FAIL pytest timeout")
        raise SystemExit(5)
