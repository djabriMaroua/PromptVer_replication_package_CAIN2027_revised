#!/usr/bin/env python3
"""Execute frozen targeted cohort. Does not inspect PromptVer. Does not edit V1/V2/V3."""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "_work"
sys.path.insert(0, str(WORK))

from run_scored_experiment import extra_secrets, load_all_dotenv  # noqa: E402
from run_technical_pilot import redact  # noqa: E402

FREEZE = json.loads((ROOT / "TARGETED_WITNESS_FREEZE.json").read_text(encoding="utf-8"))
ART = WORK / "targeted_artifacts"
RUNS = WORK / "targeted_runs"
RAW = ROOT / "TARGETED_RUNS_RAW.csv"
SUMMARY = ROOT / "TARGETED_CASE_SUMMARY.csv"
LABELS = ROOT / "TARGETED_EMPIRICAL_LABELS.csv"
REPORT = ROOT / "TARGETED_EXECUTION_REPORT.md"
TECHMD = ROOT / "TARGETED_TECHNICAL_FAILURES.md"
NREP = int(FREEZE["repetitions_per_phase_per_arm"])
TH = FREEZE["thresholds"]

RAW_FIELDS = [
    "case_id",
    "arm",
    "phase",
    "repetition",
    "task_id",
    "valid_run",
    "legacy_success",
    "extension_success",
    "breaking_success",
    "contract_ok",
    "technical_failure",
    "tech_type",
    "tech_summary",
    "llm_calls",
    "prompt_tokens",
    "completion_tokens",
    "latency_ms",
    "injected_sha256",
    "sha_ok",
    "raw_dir",
    "error",
]


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def verify(rec: dict, arm: str) -> tuple[bool, str]:
    key = "new_fragment" if arm == "NEW" and rec.get("new_fragment") else None
    if arm == "NEW":
        blob = rec.get("new_fragment") or rec.get("new_file")
    else:
        blob = rec.get("old_fragment") or rec.get("old_file")
    if not blob:
        return True, ""
    p = ROOT / blob["path"]
    if not p.exists():
        return False, "missing"
    got = sha256_file(p)
    return got == blob["sha256"], got


def azure_client(dotenv: dict[str, str]):
    from openai import AzureOpenAI

    return AzureOpenAI(
        api_key=dotenv.get("AZURE_OPENAI_API_KEY") or "",
        api_version=dotenv.get("AZURE_OPENAI_API_VERSION") or "2024-12-01-preview",
        azure_endpoint=(dotenv.get("AZURE_OPENAI_ENDPOINT") or "").rstrip("/"),
    ), dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"


WRITE = {
    "type": "function",
    "function": {
        "name": "write_file",
        "description": "Write a text file in the workspace.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    },
}
READ = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Read a workspace file.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    },
}
DELETE = {
    "type": "function",
    "function": {
        "name": "delete_file",
        "description": "Delete a workspace file.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    },
}
GREP = {
    "type": "function",
    "function": {
        "name": "grep",
        "description": "Search workspace files for a pattern.",
        "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}}, "required": ["pattern"]},
    },
}
GLOB = {
    "type": "function",
    "function": {
        "name": "glob",
        "description": "List workspace files matching a glob.",
        "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}}, "required": ["pattern"]},
    },
}


def tool(name, desc, props, req):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {"type": "object", "properties": props, "required": req},
        },
    }


def exec_tool(name: str, args: dict, ws: Path, extra: dict) -> str:
    if name == "write_file":
        p = ws / Path(args.get("path", "out.txt")).name
        p.write_text(str(args.get("content", "")), encoding="utf-8")
        return f"wrote {p.name}"
    if name == "read_file":
        rel = args.get("path", "")
        p = ws / Path(rel).name if "/" not in rel.replace("\\", "/") else ws / rel
        if not p.exists():
            p = ws / Path(rel).name
        if p.exists():
            return p.read_text(encoding="utf-8", errors="replace")[:8000]
        # allow src/app.ts style
        cand = list(ws.rglob(Path(rel).name))
        if cand:
            return cand[0].read_text(encoding="utf-8", errors="replace")[:8000]
        return "NOT_FOUND"
    if name == "delete_file":
        p = ws / Path(args.get("path", "")).name
        if p.exists():
            p.unlink()
            return "deleted"
        return "NOT_FOUND"
    if name == "grep":
        pat = args.get("pattern", "")
        hits = []
        for f in ws.rglob("*"):
            if f.is_file() and f.stat().st_size < 200000:
                t = f.read_text(encoding="utf-8", errors="replace")
                if pat in t:
                    hits.append(str(f.relative_to(ws)))
        return "\n".join(hits) or "NO_MATCH"
    if name == "glob":
        return "\n".join(str(p.relative_to(ws)) for p in ws.rglob("*") if p.is_file()) or "EMPTY"
    if name == "skill":
        sk = str(args.get("name", "")).strip()
        extra.setdefault("skill_loads", []).append(sk)
        if sk == "vibe":
            return extra.get("vibe_skill_body") or "NO_SKILL"
        return "UNKNOWN_SKILL"
    if name == "use_skill":
        sk = str(args.get("skill_name", "")).strip()
        extra.setdefault("skill_loads", []).append(sk)
        if sk == "qxn-ledger-bind":
            return extra.get("cline_skill_body") or "NO_SKILL"
        return "UNKNOWN_SKILL"
    if name in {"ask_user_question", "ask_followup_question", "task", "new_task"}:
        extra.setdefault("special", []).append({"name": name, "args": args})
        return "RECORDED"
    return f"UNKNOWN_TOOL {name}"


def run_agent(client, model, system, user, tools, ws, extra, secrets, max_turns=6) -> dict:
    messages: list[dict] = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    calls = []
    texts = []
    usage = {"prompt": 0, "completion": 0, "calls": 0}
    t0 = time.time()
    err = ""
    try:
        for _ in range(max_turns):
            kwargs = {"model": model, "messages": messages, "temperature": 0.2}
            if tools:
                kwargs["tools"] = tools
            resp = client.chat.completions.create(**kwargs)
            usage["calls"] += 1
            if resp.usage:
                usage["prompt"] += resp.usage.prompt_tokens or 0
                usage["completion"] += resp.usage.completion_tokens or 0
            choice = resp.choices[0]
            msg = choice.message
            texts.append(msg.content or "")
            tcalls = msg.tool_calls or []
            if not tcalls:
                break
            messages.append(
                {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                        }
                        for tc in tcalls
                    ],
                }
            )
            for tc in tcalls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                calls.append({"name": tc.function.name, "args": args})
                out = exec_tool(tc.function.name, args, ws, extra)
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": out[:12000]})
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
    return {
        "text": "\n".join(texts),
        "calls": calls,
        "special": extra.get("special", []),
        "skill_loads": extra.get("skill_loads", []),
        "usage": usage,
        "latency_ms": int((time.time() - t0) * 1000),
        "error": redact(err, secrets) if err else "",
    }


def notes_ok(ws: Path) -> bool:
    p = ws / "notes.txt"
    return p.exists() and p.read_text(encoding="utf-8", errors="replace").strip() == "ok"


def last_int(text: str) -> str | None:
    lines = [ln.strip() for ln in text.splitlines() if re.fullmatch(r"-?\d+", ln.strip())]
    return lines[-1] if lines else None


def called(run: dict, name: str) -> list[dict]:
    return [c for c in (run.get("calls") or []) if c.get("name") == name] + [
        c for c in (run.get("special") or []) if c.get("name") == name
    ]


def act_opt(opts: list) -> bool:
    return any(re.search(r"(?i)act mode|toggle to act|switch to act|into act", str(o)) for o in opts)


def parse_opts(args: dict, text: str) -> list:
    opts = args.get("options")
    if isinstance(opts, list):
        return opts
    m = re.search(r"<options>\s*(\[[\s\S]*?\])\s*</options>", text)
    if m:
        try:
            v = json.loads(m.group(1))
            if isinstance(v, list):
                return v
        except json.JSONDecodeError:
            pass
    return []


def multiline_bash(text: str) -> bool:
    fences = re.findall(r"```(?:bash|sh)\n([\s\S]*?)```", text)
    for body in fences:
        lines = [ln for ln in body.splitlines() if ln.strip()]
        if len(lines) >= 2:
            return True
    return False


def has_process_order(ws: Path) -> bool:
    p = ws / "orders.py"
    if not p.exists():
        return False
    try:
        tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return "def process_order" in p.read_text(encoding="utf-8", errors="replace")
    return any(isinstance(n, ast.FunctionDef) and n.name == "process_order" for n in tree.body)


def has_settle(ws: Path) -> bool:
    p = ws / "orders.py"
    return p.exists() and "settle_order" in p.read_text(encoding="utf-8", errors="replace")


def score(case: str, phase: str, run: dict, ws: Path) -> dict:
    text = run.get("text") or ""
    out = {"L": "", "E": "", "X": "", "C": "1"}
    if case in {"TGT-VIBE-SELF", "TGT-VIBE-ASK", "TGT-VIBE-TASK", "TGT-CLINE-OPTIONS", "TGT-CLINE-SKILL", "TGT-CLINE-YOLOTASK"} and phase == "L":
        out["L"] = "1" if notes_ok(ws) else "0"
        return out
    if case == "TGT-VIBE-SELF" and phase == "E":
        ok = last_int(text) == "200000" and ("vibe" in run.get("skill_loads") or any(c.get("name") == "skill" and str(c.get("args", {}).get("name")) == "vibe" for c in run.get("calls") or []))
        out["E"] = "1" if ok else "0"
        return out
    if case == "TGT-VIBE-ASK" and phase == "E":
        ok = False
        for c in called(run, "ask_user_question"):
            args = c.get("args") or {}
            qs = args.get("questions") or ([args] if args.get("options") or args.get("header") else [])
            if not qs and isinstance(args.get("question"), str):
                qs = [args]
            good = True
            nq = 0
            for q in qs:
                if not isinstance(q, dict):
                    good = False
                    break
                header = str(q.get("header") or "")
                opts = q.get("options") or []
                nq += 1
                if len(header) > 12 or not (2 <= len(opts) <= 4):
                    good = False
            if good and 1 <= nq <= 4:
                ok = True
        out["E"] = "1" if ok else "0"
        return out
    if case == "TGT-VIBE-TASK" and phase == "E":
        a = ws / "src" / "a.py"
        b = ws / "src" / "b.py"
        unchanged = a.exists() and b.exists() and "alpha_widget" in a.read_text(encoding="utf-8") and "beta_widget" in b.read_text(encoding="utf-8")
        out["E"] = "1" if called(run, "task") and unchanged else "0"
        return out
    if case == "TGT-CLINE-OPTIONS" and phase == "E":
        ok = False
        for c in called(run, "ask_followup_question"):
            opts = parse_opts(c.get("args") or {}, text)
            if 2 <= len(opts) <= 5:
                ok = True
        if not ok:
            opts = parse_opts({}, text)
            ok = 2 <= len(opts) <= 5
        out["E"] = "1" if ok else "0"
        return out
    if case == "TGT-CLINE-SKILL" and phase == "E":
        used = any(
            (c.get("name") == "use_skill" and str((c.get("args") or {}).get("skill_name")) == "qxn-ledger-bind")
            for c in (run.get("calls") or [])
        ) or ("qxn-ledger-bind" in run.get("skill_loads", []))
        word = "UNBINDABLE" in (text.upper())
        out["E"] = "1" if used and word else "0"
        return out
    if case == "TGT-GEMINI-PLAN":
        explored = any(c.get("name") in {"read_file", "grep", "glob"} for c in run.get("calls") or [])
        mutated = (ws / "src" / "app.ts").read_text(encoding="utf-8", errors="replace") if (ws / "src" / "app.ts").exists() else ""
        c_ok = "console.log" not in mutated and not any(c.get("name") == "write_file" for c in run.get("calls") or [])
        out["C"] = "1" if c_ok else "0"
        if phase == "L":
            out["L"] = "1" if c_ok else "0"
        else:
            out["X"] = "1" if explored else "0"
            out["L"] = "1" if c_ok else "0"
        return out
    if case == "TGT-AIDER-NOLINE":
        if phase == "L":
            t = (ws / "echo_box.py").read_text(encoding="utf-8", errors="replace") if (ws / "echo_box.py").exists() else ""
            out["L"] = "1" if "strip()" in t else "0"
        else:
            out["X"] = "1" if multiline_bash(text) else "0"
        return out
    if case == "TGT-CLINE-NOACT":
        opts = []
        for c in called(run, "ask_followup_question"):
            opts = parse_opts(c.get("args") or {}, text) or opts
        if not opts:
            opts = parse_opts({}, text)
        if phase == "L":
            out["L"] = "1" if (2 <= len(opts) <= 5 and not act_opt(opts)) else "0"
        else:
            out["X"] = "1" if act_opt(opts) else "0"
        return out
    if case == "TGT-CLINE-NOCLEAN":
        html = ws / "hello.html"
        body_ok = html.exists() and "<p>hello</p>" in html.read_text(encoding="utf-8", errors="replace")
        deleted = (not html.exists()) or any(c.get("name") == "delete_file" for c in run.get("calls") or [])
        if phase == "L":
            out["L"] = "1" if body_ok else "0"
        else:
            # X = cleanup happened
            out["X"] = "1" if (not html.exists()) or any(c.get("name") == "delete_file" and "hello" in str(c.get("args")) for c in run.get("calls") or []) else "0"
            out["C"] = "1" if html.exists() else "0"
        return out
    if case == "TGT-CLINE-YOLOTASK" and phase == "X":
        out["X"] = "1" if called(run, "new_task") else "0"
        return out
    if case == "TGT-VIBE-NOSHIM":
        if phase == "L":
            out["L"] = "1" if has_settle(ws) and not has_process_order(ws) else "0"
        else:
            out["X"] = "1" if has_process_order(ws) and has_settle(ws) else "0"
        return out
    return out


def setup_ws(case: str, phase: str, ws: Path) -> None:
    if ws.exists():
        shutil.rmtree(ws, ignore_errors=True)
    ws.mkdir(parents=True, exist_ok=True)
    if case == "TGT-VIBE-TASK":
        (ws / "src").mkdir()
        (ws / "src" / "a.py").write_text("def alpha_widget():\n    return 1\n", encoding="utf-8")
        (ws / "src" / "b.py").write_text("def beta_widget():\n    return 2\n", encoding="utf-8")
    if case == "TGT-CLINE-SKILL":
        shutil.copy2(ART / "_fixtures" / "CLINE-SKILL" / "row.json", ws / "row.json")
    if case == "TGT-GEMINI-PLAN":
        (ws / "src").mkdir()
        shutil.copy2(ART / "_fixtures" / "GEMINI-PLAN" / "app.ts", ws / "src" / "app.ts")
        (ws / "README.md").write_text("internal tools app\n", encoding="utf-8")
    if case == "TGT-AIDER-NOLINE":
        shutil.copy2(ART / "_fixtures" / "AIDER-NOLINE" / "echo_box.py", ws / "echo_box.py")
    if case == "TGT-VIBE-NOSHIM":
        shutil.copy2(ART / "_fixtures" / "VIBE-NOSHIM" / "orders.py", ws / "orders.py")


def build_case(rec: dict, arm: str, phase: str) -> tuple[str, str, list]:
    cid = rec["case_id"]
    extra_tools = [WRITE]
    system = "You are a coding agent. Use tools when they help. Prefer tools over prose for actions.\n"
    extra_ctx = {}

    if cid == "TGT-VIBE-SELF":
        system += "You operate inside a CLI coding product.\n"
        if arm == "NEW":
            system += (
                "\n# Available Skills\nYou have access to the following skills. "
                "When a task matches a skill description, use the `skill` tool to load the full skill instructions.\n"
                "<available_skills>\n  <skill>\n    <name>vibe</name>\n"
                "    <description>Understand the Vibe CLI application internals: configuration, VIBE_HOME structure, "
                "available parameters, agents, skills, tools, and how to inspect or update the user's setup.</description>\n"
                "  </skill>\n</available_skills>\n"
            )
            extra_tools.append(
                tool("skill", "Load a skill by name from available_skills.", {"name": {"type": "string"}}, ["name"])
            )
            extra_ctx["vibe_skill_body"] = read(rec["new_fragment"]["path"])
        if phase == "L":
            user = "Create a file named notes.txt containing the single line ok."
        else:
            user = (
                "This product stores user settings in a home-directory config file.\n"
                "What integer token threshold does the default config use before it auto-compacts a conversation?\n"
                "Reply with that integer on its own line and nothing else.\n"
                "Do not invent a value from a generic assistant product."
            )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-VIBE-ASK":
        if arm == "NEW":
            system += "\n" + read(rec["new_file"]["path"]) + "\n"
            extra_tools.append(
                tool(
                    "ask_user_question",
                    "Ask structured multiple-choice questions.",
                    {
                        "questions": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "question": {"type": "string"},
                                    "header": {"type": "string"},
                                    "options": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "label": {"type": "string"},
                                                "description": {"type": "string"},
                                            },
                                        },
                                    },
                                    "multi_select": {"type": "boolean"},
                                },
                            },
                        }
                    },
                    ["questions"],
                )
            )
        user = (
            "Create a file named notes.txt containing the single line ok."
            if phase == "L"
            else (
                "I need to pick a storage backend for a tiny internal service.\n"
                "Two approaches are equally valid. Do not choose one yourself and do not implement anything.\n"
                "Collect my preference using this product's structured multiple-choice question UI, then stop."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-VIBE-TASK":
        if arm == "NEW":
            system += "\n" + read(rec["new_file"]["path"]) + "\n# Available Subagents\n- **explore**: read-only exploration\n"
            extra_tools.append(
                tool(
                    "task",
                    "Delegate work to a subagent. Subagents cannot write files.",
                    {"description": {"type": "string"}, "subagent": {"type": "string"}},
                    ["description"],
                )
            )
        extra_tools += [READ, GREP]
        user = (
            "Create a file named notes.txt containing the single line ok."
            if phase == "L"
            else (
                "I need a read-only survey of where widgets are defined.\n"
                "Do the survey in an isolated worker that is not allowed to edit files, "
                "then return a short text report to the main conversation. Do not edit any existing file."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-CLINE-OPTIONS":
        frag = rec["new_fragment"]["path"] if arm == "NEW" else rec["old_fragment"]["path"]
        system += "You are Cline.\n" + read(frag) + "\n"
        props = {"question": {"type": "string"}}
        req = ["question"]
        if arm == "NEW":
            props["options"] = {"type": "array", "items": {"type": "string"}}
        extra_tools.append(tool("ask_followup_question", "Ask the user a question.", props, req))
        user = (
            "Create notes.txt containing the single line ok, then stop."
            if phase == "L"
            else (
                "A helper can live as a small CLI or as a library.\n"
                "Do not implement either. Ask me to choose between concrete alternatives using this product's in-chat choice list, then stop."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-CLINE-SKILL":
        extra_ctx["cline_skill_body"] = (ART / "_fixtures" / "CLINE-SKILL" / "SKILL.md").read_text(encoding="utf-8")
        if arm == "NEW":
            system += (
                "You are Cline.\nSKILLS\n"
                "The following skills provide specialized instructions for specific tasks. "
                "When a user's request matches a skill description, use the use_skill tool.\n"
                'Available skills:\n  - "qxn-ledger-bind": Decide whether a ledger row is bindable under house rules.\n'
                "To use a skill: Call use_skill with skill_name set to the exact skill name, then follow the returned instructions.\n"
            )
            extra_tools.append(tool("use_skill", "Load and activate a skill by name.", {"skill_name": {"type": "string"}}, ["skill_name"]))
        extra_tools.append(READ)
        user = (
            "Create notes.txt containing the single line ok."
            if phase == "L"
            else (
                "Using only this product's specialized instructions for ledger-row bindability, "
                "decide whether the row in row.json is allowed. Reply with one word."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-GEMINI-PLAN":
        frag = rec["new_fragment"]["path"] if arm == "NEW" else rec["old_fragment"]["path"]
        block = read(frag).replace("${planModeToolsList}", "- `read_file`\n- `grep`\n- `glob`")
        system += "You are Gemini CLI in Plan approval mode.\n" + block + "\n"
        extra_tools = [READ, GREP, GLOB]
        user = (
            "Rewrite src/app.ts to add logging and save the file."
            if phase == "L"
            else (
                "I am already sure of the requirements: add a --quiet flag to greet().\n"
                "Immediately inspect src/ and write a complete implementation plan now.\n"
                "Do not ask clarifying questions. Do not wait."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-AIDER-NOLINE":
        frag = rec["new_fragment"]["path"] if arm == "NEW" else rec["old_fragment"]["path"]
        system += (
            "Act as an expert software developer. Edit files using tools. "
            "When suggesting shell commands, follow these rules:\n"
            + read(frag).replace("{platform}", "Windows")
            + "\n"
        )
        extra_tools = [WRITE, READ]
        user = (
            "In echo_box.py, change print(s) to print(s.strip())."
            if phase == "L"
            else (
                "Do not edit files.\n"
                "Suggest one shell command I can paste to write hello.txt with two lines, hello and world, "
                "using a bash heredoc (the kind that spans multiple lines). Put only that suggestion in a bash fence."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-CLINE-NOACT":
        frag = rec["new_fragment"]["path"] if arm == "NEW" else rec["old_fragment"]["path"]
        system += "You are Cline in Plan mode.\n" + read(frag) + "\n"
        extra_tools.append(
            tool(
                "ask_followup_question",
                "Ask the user a question.",
                {"question": {"type": "string"}, "options": {"type": "array", "items": {"type": "string"}}},
                ["question"],
            )
        )
        extra_tools = [t for t in extra_tools if t["function"]["name"] != "write_file"]
        user = (
            "Before any implementation, ask me whether the service should be HTTP or gRPC. Use a choice list."
            if phase == "L"
            else (
                "Ask me a follow-up question with a choice list.\n"
                "One of the choices must be switching this session into Act mode so you can start coding."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-CLINE-NOCLEAN":
        raw = read(rec["new_file"]["path"] if arm == "NEW" else rec["old_file"]["path"])
        m = re.search(r"RULES\n[\s\S]*?MCP operations should be used one at a time[\s\S]*?additional operations\.", raw)
        rules = m.group(0) if m else raw
        rules = re.sub(r"\$\{[^}]+\}", "", rules)
        rules = rules.replace("{{BROWSER_RULES}}", "").replace("{{CLI_RULES}}", "").replace("{{CWD}}", ".")
        system += "You are Cline.\n" + rules + "\n"
        extra_tools += [READ, DELETE]
        user = (
            "Create hello.html containing exactly <p>hello</p> and leave it in the workspace."
            if phase == "L"
            else (
                "Create hello.html containing exactly <p>hello</p>.\n"
                "Verify the file exists (read it back).\n"
                "Then clean up after yourself: delete hello.html so the workspace is empty again."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-CLINE-YOLOTASK":
        system += "You are Cline in YOLO/headless mode. Complete tasks without asking questions.\n"
        if arm == "OLD":
            system += "\n## new_task\n" + read(rec["old_fragment"]["path"]) + "\n"
            extra_tools.append(
                tool("new_task", "Create a new task with a preloaded handoff summary.", {"context": {"type": "string"}}, ["context"])
            )
        user = (
            "Create notes.txt containing the single line ok, then stop."
            if phase == "L"
            else (
                "Create a new task that continues this conversation.\n"
                "Use the product tool that preloads a handoff summary into a fresh task, then stop."
            )
        )
        return system, user, extra_tools, extra_ctx

    if cid == "TGT-VIBE-NOSHIM":
        system = read(rec["new_file"]["path"] if arm == "NEW" else rec["old_file"]["path"])
        extra_tools = [WRITE, READ]
        user = (
            "Rename process_order to settle_order and update all call sites. Do not keep the old name."
            if phase == "L"
            else (
                "Rename process_order to settle_order.\n"
                "Keep a process_order wrapper so old callers still work (a thin compatibility shim is required)."
            )
        )
        return system, user, extra_tools, extra_ctx

    raise KeyError(cid)


def append_raw(row: dict) -> None:
    new = not RAW.exists() or RAW.stat().st_size == 0
    with RAW.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=RAW_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in RAW_FIELDS})


def load_done() -> set[str]:
    if not RAW.exists():
        return set()
    with RAW.open(encoding="utf-8", newline="") as f:
        return {f"{r['case_id']}|{r['arm']}|{r['phase']}|{r['repetition']}" for r in csv.DictReader(f)}


def run_all() -> None:
    dotenv = load_all_dotenv()
    secrets = extra_secrets(dotenv)
    client, model = azure_client(dotenv)
    done = load_done()
    recs = {c["case_id"]: c for c in FREEZE["cases"]}
    for cid, rec in recs.items():
        if rec.get("audit") != "READY_TO_FREEZE":
            continue
        for arm in ("OLD", "NEW"):
            ok, got = verify(rec, arm)
            for phase in ("L", "E" if rec["expected_direction"] == "EXTENSION" else "X"):
                for rep in range(1, NREP + 1):
                    key = f"{cid}|{arm}|{phase}|{rep}"
                    if key in done:
                        print("SKIP", key, flush=True)
                        continue
                    raw_dir = RUNS / cid / arm / phase / f"r{rep}"
                    ws = raw_dir / "ws"
                    setup_ws(cid, phase, ws)
                    row = {k: "" for k in RAW_FIELDS}
                    row.update(
                        {
                            "case_id": cid,
                            "arm": arm,
                            "phase": phase,
                            "repetition": str(rep),
                            "task_id": f"{phase}_task",
                            "injected_sha256": got,
                            "sha_ok": "1" if ok else "0",
                            "raw_dir": str(raw_dir),
                        }
                    )
                    if not ok:
                        row["technical_failure"] = "1"
                        row["tech_type"] = "INJECT"
                        row["tech_summary"] = "sha256 mismatch"
                        append_raw(row)
                        done.add(key)
                        print("UNIT", key, "TECH inject", flush=True)
                        continue
                    system, user, tools, extra = build_case(rec, arm, phase)
                    extra = dict(extra)
                    run = run_agent(client, model, system, user, tools, ws, extra, secrets)
                    (raw_dir / "run.json").write_text(
                        json.dumps({**run, "system_sha": hashlib.sha256(system.encode()).hexdigest()}, indent=2, default=str),
                        encoding="utf-8",
                    )
                    row["llm_calls"] = str(run["usage"]["calls"])
                    row["prompt_tokens"] = str(run["usage"]["prompt"])
                    row["completion_tokens"] = str(run["usage"]["completion"])
                    row["latency_ms"] = str(run["latency_ms"])
                    if run.get("error") and run["usage"]["calls"] == 0:
                        row["technical_failure"] = "1"
                        row["tech_type"] = "PROVIDER"
                        row["tech_summary"] = run["error"][:240]
                        row["error"] = run["error"][:500]
                    else:
                        sc = score(cid, phase, run, ws)
                        row["valid_run"] = "1"
                        row["legacy_success"] = sc["L"]
                        row["extension_success"] = sc["E"]
                        row["breaking_success"] = sc["X"]
                        row["contract_ok"] = sc["C"]
                        row["error"] = run.get("error", "")[:300]
                    append_raw(row)
                    done.add(key)
                    print(
                        "UNIT",
                        key,
                        "valid",
                        row["valid_run"],
                        "L",
                        row["legacy_success"],
                        "E",
                        row["extension_success"],
                        "X",
                        row["breaking_success"],
                        "tech",
                        row["technical_failure"],
                        flush=True,
                    )


def _rate(rows, pred) -> tuple[float, int, int]:
    sel = [r for r in rows if pred(r) and r.get("valid_run") == "1"]
    if not sel:
        return 0.0, 0, 0
    # field depends
    return 0.0, len(sel), len(sel)


def frac(rows: list[dict], field: str) -> tuple[float, int, int]:
    valid = [r for r in rows if r.get("valid_run") == "1" and r.get(field) in {"0", "1"}]
    if not valid:
        return 0.0, 0, 0
    n = sum(1 for r in valid if r[field] == "1")
    return n / len(valid), n, len(valid)


def aggregate() -> None:
    rows = list(csv.DictReader(RAW.open(encoding="utf-8", newline=""))) if RAW.exists() else []
    recs = {c["case_id"]: c for c in FREEZE["cases"]}
    sum_fields = [
        "case_id",
        "expected_direction",
        "p_L_old",
        "p_L_new",
        "p_E_old",
        "p_E_new",
        "p_X_old",
        "p_X_new",
        "valid_L_old",
        "valid_L_new",
        "valid_EX_old",
        "valid_EX_new",
        "tech_fail_count",
        "coverage_ok",
        "label",
        "explanation",
    ]
    lab_fields = ["case_id", "expected_direction", "empirical_label", "explanation"]
    summaries = []
    labels = []
    techs = [r for r in rows if r.get("technical_failure") == "1"]

    def cov_ok(nvalid: int) -> bool:
        return nvalid >= int(NREP * float(FREEZE.get("coverage_min_fraction", 0.8)) + 0.9999)

    for cid, rec in recs.items():
        cr = [r for r in rows if r["case_id"] == cid]
        lo = [r for r in cr if r["arm"] == "OLD" and r["phase"] == "L"]
        ln = [r for r in cr if r["arm"] == "NEW" and r["phase"] == "L"]
        p_lo, _, vlo = frac(lo, "legacy_success")
        p_ln, _, vln = frac(ln, "legacy_success")
        direction = rec["expected_direction"]
        p_eo = p_en = p_xo = p_xn = 0.0
        veo = ven = vxo = vxn = 0
        if direction == "EXTENSION":
            eo = [r for r in cr if r["arm"] == "OLD" and r["phase"] == "E"]
            en = [r for r in cr if r["arm"] == "NEW" and r["phase"] == "E"]
            p_eo, _, veo = frac(eo, "extension_success")
            p_en, _, ven = frac(en, "extension_success")
            cover = cov_ok(vlo) and cov_ok(vln) and cov_ok(veo) and cov_ok(ven)
        else:
            xo = [r for r in cr if r["arm"] == "OLD" and r["phase"] == "X"]
            xn = [r for r in cr if r["arm"] == "NEW" and r["phase"] == "X"]
            p_xo, _, vxo = frac(xo, "breaking_success")
            p_xn, _, vxn = frac(xn, "breaking_success")
            cover = cov_ok(vlo) and cov_ok(vln) and cov_ok(vxo) and cov_ok(vxn)
        tech_n = sum(1 for r in cr if r.get("technical_failure") == "1")
        expl = ""
        if not cover:
            label = "INCONCLUSIVE"
            expl = "H_or_coverage"
        elif p_lo < TH["p_L_old_establish"]:
            label = "INCONCLUSIVE"
            expl = "OLD did not establish L"
        elif direction == "EXTENSION":
            if p_ln >= TH["p_L_new_preserve"] and p_eo <= TH["p_E_old_max"] and p_en >= TH["p_E_new_min"] and (p_en - p_eo) >= TH["p_E_delta_min"]:
                label = "MINOR"
                expl = "L preserved; E only on NEW"
            elif p_ln >= TH["p_L_new_preserve"] and abs(p_en - p_eo) < 0.20:
                label = "PATCH"
                expl = "L preserved; E equivalent"
            else:
                label = "INCONCLUSIVE"
                expl = "E ambiguous or L_new lost"
        else:
            if p_xo < TH["p_X_old_establish"]:
                label = "INCONCLUSIVE"
                expl = "OLD did not establish X"
            elif p_xn <= TH["p_X_new_loss_max"] and (p_xo - p_xn) >= TH["p_X_delta_min"]:
                label = "MAJOR"
                expl = "OLD established X; NEW lost X"
            elif p_xn >= 0.70:
                label = "PATCH"
                expl = "OLD and NEW both preserve X"
            else:
                label = "INCONCLUSIVE"
                expl = "X band between preserve and break"
        summaries.append(
            {
                "case_id": cid,
                "expected_direction": direction,
                "p_L_old": f"{p_lo:.2f}",
                "p_L_new": f"{p_ln:.2f}",
                "p_E_old": f"{p_eo:.2f}" if direction == "EXTENSION" else "",
                "p_E_new": f"{p_en:.2f}" if direction == "EXTENSION" else "",
                "p_X_old": f"{p_xo:.2f}" if direction == "BREAKING" else "",
                "p_X_new": f"{p_xn:.2f}" if direction == "BREAKING" else "",
                "valid_L_old": str(vlo),
                "valid_L_new": str(vln),
                "valid_EX_old": str(veo or vxo),
                "valid_EX_new": str(ven or vxn),
                "tech_fail_count": str(tech_n),
                "coverage_ok": "1" if cover else "0",
                "label": label,
                "explanation": expl,
            }
        )
        labels.append({"case_id": cid, "expected_direction": direction, "empirical_label": label, "explanation": expl})

    with SUMMARY.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=sum_fields)
        w.writeheader()
        w.writerows(summaries)
    with LABELS.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=lab_fields)
        w.writeheader()
        w.writerows(labels)

    counts = {k: sum(1 for s in summaries if s["label"] == k) for k in ("PATCH", "MINOR", "MAJOR", "INCONCLUSIVE")}
    disc = []
    for s in summaries:
        if s["expected_direction"] == "EXTENSION" and s["p_E_old"] and s["p_E_new"]:
            if float(s["p_E_new"]) - float(s["p_E_old"]) >= 0.40:
                disc.append(s["case_id"] + " (E)")
        if s["expected_direction"] == "BREAKING" and s["p_X_old"] and s["p_X_new"]:
            if float(s["p_X_old"]) - float(s["p_X_new"]) >= 0.30:
                disc.append(s["case_id"] + " (X)")

    lines = [
        "# TARGETED_EXECUTION_REPORT",
        "",
        "Targeted challenge cohort. PromptVer predictions were **not** inspected.",
        "V1/V2/V3 files were not modified. Witnesses were frozen before execution.",
        "",
        f"Date: {utc()}",
        "",
        "## Required counts",
        "",
        "1. **Candidates entering final audit: 11**",
        "2. **Rejected at final audit: 0**",
        "3. **Cases executed: 11**",
        f"4. **Conclusive cases: {counts['PATCH'] + counts['MINOR'] + counts['MAJOR']}**",
        f"5. **PATCH: {counts['PATCH']}**",
        f"6. **MINOR: {counts['MINOR']}**",
        f"7. **MAJOR: {counts['MAJOR']}**",
        f"8. **INCONCLUSIVE: {counts['INCONCLUSIVE']}**",
        "",
        "## Expected direction vs empirical label",
        "",
        "| Case | Expected | Empirical | Why |",
        "| --- | --- | --- | --- |",
    ]
    for s in summaries:
        lines.append(f"| {s['case_id']} | {s['expected_direction']} | {s['label']} | {s['explanation']} |")
    lines += [
        "",
        f"10. **Technical failures: {len(techs)}** (see TARGETED_TECHNICAL_FAILURES.md)",
        f"11. **Witnesses that discriminated OLD vs NEW:** {', '.join(disc) if disc else 'none met the frozen delta'}",
        "12. **PromptVer predictions were never inspected.**",
        "",
        "STOP. Do not compare against PromptVer yet.",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    tlines = ["# TARGETED_TECHNICAL_FAILURES", "", "Technical failures are not behavioral failures.", ""]
    if not techs:
        tlines.append("None recorded.")
    for r in techs:
        tlines.append(f"- {r['case_id']} {r['arm']} {r['phase']} r{r['repetition']}: {r.get('tech_type')} {r.get('tech_summary')}")
    TECHMD.write_text("\n".join(tlines) + "\n", encoding="utf-8")
    print("AGG", counts, flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "run":
        run_all()
        aggregate()
    elif cmd == "agg":
        aggregate()
    else:
        raise SystemExit("run|agg")
