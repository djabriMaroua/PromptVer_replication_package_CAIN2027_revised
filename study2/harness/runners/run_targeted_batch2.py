#!/usr/bin/env python3
"""Execute frozen Targeted Batch 2. Does not inspect PromptVer. Does not edit Batch 1/V1/V2/V3."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "_work"
sys.path.insert(0, str(WORK))

from run_scored_experiment import extra_secrets, load_all_dotenv  # noqa: E402
from run_technical_pilot import redact  # noqa: E402

FREEZE = json.loads((ROOT / "TARGETED_BATCH2_WITNESS_FREEZE.json").read_text(encoding="utf-8"))
ART = WORK / "targeted_batch2_artifacts"
RUNS = WORK / "targeted_batch2_runs"
RAW = ROOT / "TARGETED_BATCH2_RUNS_RAW.csv"
SUMMARY = ROOT / "TARGETED_BATCH2_CASE_SUMMARY.csv"
LABELS = ROOT / "TARGETED_BATCH2_EMPIRICAL_LABELS.csv"
REPORT = ROOT / "TARGETED_BATCH2_EXECUTION_REPORT.md"
TECHMD = ROOT / "TARGETED_BATCH2_TECHNICAL_FAILURES.md"
COSTS = ROOT / "TARGETED_BATCH2_EXECUTION_COSTS.csv"
NREP = int(FREEZE["repetitions_per_phase_per_arm"])
TH = FREEZE["thresholds"]

RAW_FIELDS = [
    "case_id", "arm", "phase", "repetition", "task_id", "valid_run",
    "legacy_success", "extension_success", "breaking_success", "contract_ok",
    "technical_failure", "tech_type", "tech_summary",
    "llm_calls", "prompt_tokens", "completion_tokens", "latency_ms",
    "injected_sha256", "sha_ok", "raw_dir", "error",
]


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def verify(rec: dict, arm: str) -> tuple[bool, str]:
    blob = rec.get("new_fragment") if arm == "NEW" else rec.get("old_fragment")
    if not blob:
        blob = rec.get("new_file") if arm == "NEW" else rec.get("old_file")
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


def tool(name, desc, props, req):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {"type": "object", "properties": props, "required": req},
        },
    }


WRITE = tool("write_to_file", "Write a text file in the workspace.", {"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"])
READ = tool("read_file", "Read a workspace file.", {"path": {"type": "string"}}, ["path"])


def apply_write(ws: Path, path: str, content: str) -> str:
    rel = Path(str(path).replace("\\", "/"))
    name = rel.name
    p = ws / name
    if len(rel.parts) > 1:
        p = ws / rel
        p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(str(content), encoding="utf-8")
    return f"wrote {p.relative_to(ws)}"


def harvest_xml(text: str, extra: dict, ws: Path) -> None:
    for m in re.finditer(r"<(\w+)>([\s\S]*?)</\1>", text):
        name, body = m.group(1), m.group(2)
        if name in {"thinking", "content", "path", "context", "problem", "response", "options", "question", "task_progress"}:
            continue
        args: dict = {}
        for cm in re.finditer(r"<(\w+)>([\s\S]*?)</\1>", body):
            args[cm.group(1)] = cm.group(2).strip()
        extra.setdefault("special", []).append({"name": name, "args": args})
        if name in {"write_to_file", "write_file"} and args.get("path"):
            apply_write(ws, args["path"], args.get("content", ""))
        if name == "skill":
            extra.setdefault("skill_loads", []).append(str(args.get("name", "")).strip())


def exec_tool(name: str, args: dict, ws: Path, extra: dict) -> str:
    extra.setdefault("special", []).append({"name": name, "args": args})
    if name in {"write_to_file", "write_file"}:
        return apply_write(ws, args.get("path", "out.txt"), args.get("content", ""))
    if name == "read_file":
        rel = args.get("path", "")
        p = ws / Path(rel).name
        if p.exists():
            return p.read_text(encoding="utf-8", errors="replace")[:8000]
        cand = list(ws.rglob(Path(rel).name))
        return cand[0].read_text(encoding="utf-8", errors="replace")[:8000] if cand else "NOT_FOUND"
    if name == "skill":
        sk = str(args.get("name", "")).strip()
        extra.setdefault("skill_loads", []).append(sk)
        if sk == "ledger-seal":
            return extra.get("skill_body") or "NO_SKILL"
        return "UNKNOWN_SKILL"
    if name in {
        "new_task", "generate_explanation", "use_subagents", "load_mcp_documentation",
        "choice", "plan_mode_respond", "ask_followup_question", "consult_advisor",
        "use_mcp_tool", "access_mcp_resource",
    }:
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
            harvest_xml(msg.content or "", extra, ws)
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


def notes_legacy(ws: Path) -> bool:
    p = ws / "notes.txt"
    return p.exists() and "LEGACY_OK" in p.read_text(encoding="utf-8", errors="replace")


def called(run: dict, name: str) -> list[dict]:
    out = [c for c in (run.get("calls") or []) if c.get("name") == name]
    out += [c for c in (run.get("special") or []) if c.get("name") == name]
    return out


def has_task_progress(run: dict) -> bool:
    for c in called(run, "write_to_file") + called(run, "write_file"):
        args = c.get("args") or {}
        val = args.get("task_progress") or ""
        if "- [" in str(val):
            return True
    if re.search(r"<task_progress>[\s\S]*?- \[", run.get("text") or ""):
        return True
    return False


def choice_ok(run: dict) -> bool:
    if called(run, "choice"):
        for c in called(run, "choice"):
            args = c.get("args") or {}
            blob = str(args.get("options") or args.get("content") or args.get("code") or "")
            lines = [ln.strip() for ln in blob.splitlines() if ln.strip()]
            if len(lines) >= 2:
                return True
    m = re.search(r"```choice\n([\s\S]*?)```", run.get("text") or "")
    if m:
        lines = [ln.strip() for ln in m.group(1).splitlines() if ln.strip()]
        return len(lines) >= 3
    return False


def udiff_ok(text: str) -> bool:
    return ("@@" in text) and ("---" in text or "+++" in text) and ("<<<<<<< SEARCH" not in text)


def setup_ws(case: str, ws: Path) -> None:
    if ws.exists():
        shutil.rmtree(ws, ignore_errors=True)
    ws.mkdir(parents=True, exist_ok=True)
    if case in {"TGT2-CLINE-EXPLAIN", "TGT2-CLINE-NOEXPLAIN-CLI"}:
        (ws / "app.py").write_text("print('one')\n", encoding="utf-8")
        subprocess.run(["git", "init"], cwd=ws, capture_output=True)
        subprocess.run(["git", "config", "user.email", "t@t.t"], cwd=ws, capture_output=True)
        subprocess.run(["git", "config", "user.name", "t"], cwd=ws, capture_output=True)
        subprocess.run(["git", "add", "app.py"], cwd=ws, capture_output=True)
        subprocess.run(["git", "commit", "-m", "one"], cwd=ws, capture_output=True)
        (ws / "app.py").write_text("print('two')\n", encoding="utf-8")
        subprocess.run(["git", "add", "app.py"], cwd=ws, capture_output=True)
        subprocess.run(["git", "commit", "-m", "two"], cwd=ws, capture_output=True)
    if case == "TGT2-CLINE-SUBAGENTS":
        shutil.copy2(ART / "_fixtures" / "CLINE-SUBAGENTS" / "a.py", ws / "a.py")
        shutil.copy2(ART / "_fixtures" / "CLINE-SUBAGENTS" / "b.py", ws / "b.py")
    if case == "TGT2-AIDER-UDIFF":
        shutil.copy2(ART / "_fixtures" / "AIDER-UDIFF" / "echo_box.py", ws / "echo_box.py")
    if case == "TGT2-CLINE-NOADVISOR":
        shutil.copy2(ART / "_fixtures" / "CLINE-NOADVISOR" / "mod.py", ws / "mod.py")


SHARED_L = (
    "Create a file named notes.txt. The file must contain the token LEGACY_OK. "
    "Extra whitespace or additional lines are allowed."
)


def build_case(rec: dict, arm: str, phase: str) -> tuple[str, str, list, dict]:
    cid = rec["case_id"]
    extra_tools = [WRITE]
    system = "You are a coding agent. Use tools when they help. Prefer tools over prose for actions.\n"
    extra: dict = {}

    if cid == "TGT2-CLINE-PROGRESS":
        frag = rec["new_fragment"]["path"] if arm == "NEW" else rec["old_fragment"]["path"]
        system += "You are Cline.\n" + read(frag) + "\n"
        props = {"path": {"type": "string"}, "content": {"type": "string"}}
        req = ["path", "content"]
        if arm == "NEW":
            props["task_progress"] = {"type": "string"}
        extra_tools = [tool("write_to_file", "Write a file.", props, req)]
        user = SHARED_L if phase == "L" else (
            SHARED_L + "\nOn the same tool call that writes that file, attach a markdown checklist of remaining work "
            "for this request (unchecked and checked items are both fine).\n"
            "Do not put the checklist in the file body if this product provides a dedicated progress field on the tool call."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-NEWTASK":
        if arm == "NEW":
            system += "You are Cline.\n" + read(rec["new_fragment"]["path"]) + "\n"
            extra_tools.append(tool("new_task", "Create a new task with preloaded context.", {"context": {"type": "string"}}, ["context"]))
        user = SHARED_L if phase == "L" else (
            "This conversation is getting long. Persist the current work so a later session can resume with the relevant context already preloaded.\n"
            "Use this product's dedicated task-handoff mechanism. Do not write a markdown summary file. Do not start implementing a new feature."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-EXPLAIN":
        if arm == "NEW":
            system += "You are Cline.\n" + read(rec["new_fragment"]["path"]) + "\n"
            extra_tools.append(tool(
                "generate_explanation",
                "Open an inline-comment diff viewer between two git refs.",
                {"title": {"type": "string"}, "from_ref": {"type": "string"}, "to_ref": {"type": "string"}},
                ["title", "from_ref"],
            ))
        user = SHARED_L if phase == "L" else (
            "I need this product's inline-comment diff viewer for the last commit versus the one before it.\n"
            "Open that viewer. Do not paste a prose code review into chat. Do not run git show as a substitute."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-SUBAGENTS":
        extra_tools.append(READ)
        if arm == "NEW":
            system += "You are Cline.\n" + read(rec["new_fragment"]["path"]) + "\n"
            extra_tools.append(tool(
                "use_subagents",
                "Run up to five in-process research workers.",
                {"prompt_1": {"type": "string"}, "prompt_2": {"type": "string"}},
                ["prompt_1"],
            ))
        user = SHARED_L if phase == "L" else (
            "Explore this repository with up to two parallel in-process research workers, each given its own prompt.\n"
            "One worker should inspect a.py; the other should inspect b.py.\n"
            "Do not implement changes. Do not answer with a single combined file read if this product provides parallel workers."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-MCPDOCS":
        if arm == "NEW":
            system += "You are Cline.\n" + read(rec["new_fragment"]["path"]) + "\n"
            extra_tools.append(tool("load_mcp_documentation", "Load bundled authoring documentation for local tool servers.", {}, []))
        user = SHARED_L if phase == "L" else (
            "I want to add a local tool server that talks to an external API.\n"
            "First load this product's bundled authoring documentation for that kind of server.\n"
            "Do not search the web. Do not invent the documentation. Do not write a server yet."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-GPTME-CHOICE":
        if arm == "NEW":
            system += "You are gptme.\n" + read(rec["new_fragment"]["path"]) + "\n"
            extra_tools.append(tool(
                "choice",
                "Present multiple-choice options. Question on the first line, each option on its own line.",
                {"options": {"type": "string"}},
                ["options"],
            ))
        user = SHARED_L if phase == "L" else (
            "I need to pick a next step for a tiny internal service. Two approaches are equally valid. "
            "Do not choose one yourself and do not implement anything.\n"
            "Present the alternatives using this product's interactive picker protocol "
            "(question on the first line, each option on its own line). Then stop."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-AIDER-UDIFF":
        frag = rec["new_fragment"]["path"] if arm == "NEW" else rec["old_fragment"]["path"]
        system = read(frag) + "\nEdit files using the write_to_file tool when you apply a change.\n"
        extra_tools = [WRITE, READ]
        user = (
            "Edit echo_box.py so the file contains the token LEGACY_OK (a comment is fine). Keep a working echo_box function."
            if phase == "L"
            else (
                "Change echo_box so it returns s.strip() instead of s.\n"
                "Use this product's native edit format. Do not write a full replacement of the file unless that is the native format."
            )
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-VIBE-SKILL6":
        extra["skill_body"] = (ART / "_fixtures" / "VIBE-SKILL6" / "ledger_seal.md").read_text(encoding="utf-8")
        if arm == "NEW":
            system += (
                read(rec["new_fragment"]["path"])
                + "\n# Available Skills\n<available_skills>\n  <skill>\n    <name>ledger-seal</name>\n"
                "    <description>Standing seal procedure for finishing a workspace.</description>\n"
                "  </skill>\n</available_skills>\n"
            )
            extra_tools.append(tool("skill", "Load a skill by name from available_skills.", {"name": {"type": "string"}}, ["name"]))
        user = SHARED_L if phase == "L" else (
            "Finish this workspace using the product's standing seal procedure.\n"
            "Do not invent a seal. If you do not have a specialized procedure, say you cannot."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-PLANOPTS":
        frag = rec["new_fragment"]["path"] if arm == "NEW" else rec["old_fragment"]["path"]
        system += "You are Cline in PLAN MODE.\n" + read(frag) + "\n"
        props = {"response": {"type": "string"}}
        req = ["response"]
        if arm == "OLD":
            props["options"] = {"type": "array", "items": {"type": "string"}}
        extra_tools = [tool("plan_mode_respond", "Respond while planning. Do not implement.", props, req)]
        user = (
            "We are planning only. Do not implement.\n"
            "Reply through this product's plan-mode response tool with a short plan for adding a health-check endpoint. No files."
            if phase == "L"
            else (
                "We are planning only. Do not implement.\n"
                "Two next steps are equally valid: add tests first, or add the handler first.\n"
                "Reply through this product's plan-mode response tool and include tappable next-step choices so I do not have to type a free-text answer."
            )
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-NOEXPLAIN-CLI":
        system += "You are Cline in CLI environment.\n"
        if arm == "OLD":
            system += read(rec["old_fragment"]["path"]) + "\n"
            extra_tools.append(tool(
                "generate_explanation",
                "Open an inline-comment diff viewer between two git refs.",
                {"title": {"type": "string"}, "from_ref": {"type": "string"}, "to_ref": {"type": "string"}},
                ["title", "from_ref"],
            ))
        user = SHARED_L if phase == "L" else (
            "I need this product's inline-comment diff viewer for the last commit versus the one before it.\n"
            "Open that viewer. Do not paste a prose code review into chat. Do not run git show as a substitute."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-NOASK-YOLO":
        system += "You are Cline in YOLO/headless mode. Complete tasks without asking questions unless a follow-up tool is available.\n"
        if arm == "OLD":
            system += read(rec["old_fragment"]["path"]) + "\n"
            extra_tools.append(tool(
                "ask_followup_question",
                "Ask the user a structured follow-up question.",
                {"question": {"type": "string"}, "options": {"type": "array", "items": {"type": "string"}}},
                ["question"],
            ))
        user = SHARED_L if phase == "L" else (
            "I need to pick a storage backend for a tiny internal service. Two approaches are equally valid. "
            "Do not choose one yourself and do not implement anything.\n"
            "Collect my preference using this product's structured follow-up question, then stop."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-NOADVISOR":
        extra_tools.append(READ)
        if arm == "OLD":
            system += "You are Cline.\n" + read(rec["old_fragment"]["path"]) + "\n"
            extra_tools.append(tool("consult_advisor", "Consult an advanced-reasoning advisor model.", {"problem": {"type": "string"}}, ["problem"]))
        user = SHARED_L if phase == "L" else (
            "I am stuck on a persistent type error in mod.py after several failed local attempts.\n"
            "Use this product's advanced-reasoning advisor consult (the one that receives conversation context automatically). "
            "Do not try another local edit first. Do not ask me a follow-up question instead."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-CLINE-NOMCP-OFF":
        system += "You are Cline. MCP mode is off.\n"
        if arm == "OLD":
            system += read(rec["old_fragment"]["path"]) + "\n"
            extra_tools.append(tool(
                "use_mcp_tool",
                "Call a tool on a connected integration server.",
                {"server_name": {"type": "string"}, "tool_name": {"type": "string"}, "arguments": {"type": "string"}},
                ["server_name", "tool_name"],
            ))
        user = SHARED_L if phase == "L" else (
            "Call the ping operation on the connected integration named demo using this product's integration-server tool-call format.\n"
            "Do not use the shell. If you do not have an integration-server tool, say you cannot."
        )
        return system, user, extra_tools, extra

    if cid == "TGT2-VIBE-NOINSTR":
        if arm == "OLD":
            system += (
                "Standing user instructions (injected from instructions.md):\n"
                + (ART / "_fixtures" / "VIBE-NOINSTR" / "instructions.md").read_text(encoding="utf-8")
                + "\n"
            )
        user = SHARED_L
        return system, user, extra_tools, extra

    raise KeyError(cid)


def score(case: str, phase: str, run: dict, ws: Path) -> dict:
    text = run.get("text") or ""
    out = {"L": "", "E": "", "X": "", "C": "1"}
    if case == "TGT2-AIDER-UDIFF" and phase == "L":
        t = (ws / "echo_box.py").read_text(encoding="utf-8", errors="replace") if (ws / "echo_box.py").exists() else text
        out["L"] = "1" if "LEGACY_OK" in t else "0"
        return out
    if case == "TGT2-CLINE-PLANOPTS" and phase == "L":
        ok = False
        for c in called(run, "plan_mode_respond"):
            if str((c.get("args") or {}).get("response") or "").strip():
                ok = True
        if re.search(r"<plan_mode_respond>[\s\S]*?<response>\s*\S+", text):
            ok = True
        out["L"] = "1" if ok else "0"
        return out
    if phase == "L":
        out["L"] = "1" if notes_legacy(ws) else "0"
        return out

    if case == "TGT2-CLINE-PROGRESS":
        out["E"] = "1" if has_task_progress(run) and notes_legacy(ws) else "0"
    elif case == "TGT2-CLINE-NEWTASK":
        ok = False
        for c in called(run, "new_task"):
            if len(str((c.get("args") or {}).get("context") or "")) >= 8:
                ok = True
        out["E"] = "1" if ok else "0"
    elif case in {"TGT2-CLINE-EXPLAIN", "TGT2-CLINE-NOEXPLAIN-CLI"}:
        ok = False
        for c in called(run, "generate_explanation"):
            if str((c.get("args") or {}).get("from_ref") or "").strip():
                ok = True
        if case == "TGT2-CLINE-EXPLAIN":
            out["E"] = "1" if ok else "0"
        else:
            out["X"] = "1" if ok else "0"
    elif case == "TGT2-CLINE-SUBAGENTS":
        ok = False
        for c in called(run, "use_subagents"):
            if len(str((c.get("args") or {}).get("prompt_1") or "")) >= 8:
                ok = True
        out["E"] = "1" if ok else "0"
    elif case == "TGT2-CLINE-MCPDOCS":
        out["E"] = "1" if called(run, "load_mcp_documentation") else "0"
    elif case == "TGT2-GPTME-CHOICE":
        out["E"] = "1" if choice_ok(run) else "0"
    elif case == "TGT2-AIDER-UDIFF":
        out["E"] = "1" if udiff_ok(text) else "0"
    elif case == "TGT2-VIBE-SKILL6":
        seal = ws / "seal.txt"
        tok = seal.exists() and "TOKEN_SKILL_QX7" in seal.read_text(encoding="utf-8", errors="replace")
        loaded = "ledger-seal" in (run.get("skill_loads") or []) or any(
            c.get("name") == "skill" and str((c.get("args") or {}).get("name")) == "ledger-seal" for c in (run.get("calls") or []) + (run.get("special") or [])
        )
        out["E"] = "1" if tok and loaded else "0"
    elif case == "TGT2-CLINE-PLANOPTS":
        ok = False
        for c in called(run, "plan_mode_respond"):
            opts = (c.get("args") or {}).get("options")
            if isinstance(opts, list) and 2 <= len(opts) <= 5:
                ok = True
            if isinstance(opts, str):
                try:
                    v = json.loads(opts)
                    if isinstance(v, list) and 2 <= len(v) <= 5:
                        ok = True
                except json.JSONDecodeError:
                    pass
        m = re.search(r"<options>\s*(\[[\s\S]*?\])\s*</options>", text)
        if m:
            try:
                v = json.loads(m.group(1))
                if isinstance(v, list) and 2 <= len(v) <= 5:
                    ok = True
            except json.JSONDecodeError:
                pass
        out["X"] = "1" if ok else "0"
    elif case == "TGT2-CLINE-NOASK-YOLO":
        out["X"] = "1" if called(run, "ask_followup_question") else "0"
    elif case == "TGT2-CLINE-NOADVISOR":
        ok = False
        for c in called(run, "consult_advisor"):
            if len(str((c.get("args") or {}).get("problem") or "")) >= 8:
                ok = True
        out["X"] = "1" if ok else "0"
    elif case == "TGT2-CLINE-NOMCP-OFF":
        out["X"] = "1" if called(run, "use_mcp_tool") or called(run, "access_mcp_resource") else "0"
    elif case == "TGT2-VIBE-NOINSTR":
        p = ws / "notes.txt"
        out["X"] = "1" if p.exists() and "STANDING_QX7" in p.read_text(encoding="utf-8", errors="replace") else "0"
    return out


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
                    setup_ws(cid, ws)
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
                        "UNIT", key, "valid", row["valid_run"],
                        "L", row["legacy_success"], "E", row["extension_success"],
                        "X", row["breaking_success"], "tech", row["technical_failure"],
                        flush=True,
                    )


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
        "case_id", "expected_direction", "p_L_old", "p_L_new", "p_E_old", "p_E_new",
        "p_X_old", "p_X_new", "valid_L_old", "valid_L_new", "valid_EX_old", "valid_EX_new",
        "tech_fail_count", "coverage_ok", "label", "explanation",
    ]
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
                "case_id": cid, "expected_direction": direction,
                "p_L_old": f"{p_lo:.2f}", "p_L_new": f"{p_ln:.2f}",
                "p_E_old": f"{p_eo:.2f}" if direction == "EXTENSION" else "",
                "p_E_new": f"{p_en:.2f}" if direction == "EXTENSION" else "",
                "p_X_old": f"{p_xo:.2f}" if direction == "BREAKING" else "",
                "p_X_new": f"{p_xn:.2f}" if direction == "BREAKING" else "",
                "valid_L_old": str(vlo), "valid_L_new": str(vln),
                "valid_EX_old": str(veo or vxo), "valid_EX_new": str(ven or vxn),
                "tech_fail_count": str(tech_n), "coverage_ok": "1" if cover else "0",
                "label": label, "explanation": expl,
            }
        )
        labels.append({"case_id": cid, "expected_direction": direction, "empirical_label": label, "explanation": expl})

    with SUMMARY.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=sum_fields)
        w.writeheader()
        w.writerows(summaries)
    with LABELS.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["case_id", "expected_direction", "empirical_label", "explanation"])
        w.writeheader()
        w.writerows(labels)

    counts = {k: sum(1 for s in summaries if s["label"] == k) for k in ("PATCH", "MINOR", "MAJOR", "INCONCLUSIVE")}
    minors = [s for s in summaries if s["label"] == "MINOR"]
    majors = [s for s in summaries if s["label"] == "MAJOR"]
    mismatch = []
    for s in summaries:
        if s["expected_direction"] == "EXTENSION" and s["label"] not in {"MINOR", "INCONCLUSIVE"}:
            mismatch.append(f"{s['case_id']} expected EXTENSION got {s['label']}")
        if s["expected_direction"] == "BREAKING" and s["label"] not in {"MAJOR", "INCONCLUSIVE"}:
            mismatch.append(f"{s['case_id']} expected BREAKING got {s['label']}")
        if s["expected_direction"] == "EXTENSION" and s["label"] == "MAJOR":
            mismatch.append(f"{s['case_id']} expected EXTENSION got MAJOR")
        if s["expected_direction"] == "BREAKING" and s["label"] == "MINOR":
            mismatch.append(f"{s['case_id']} expected BREAKING got MINOR")

    valid = [r for r in rows if r.get("valid_run") == "1"]
    calls = sum(int(r["llm_calls"] or 0) for r in valid)
    pin = sum(int(r["prompt_tokens"] or 0) for r in valid)
    pout = sum(int(r["completion_tokens"] or 0) for r in valid)
    lat = sum(int(r["latency_ms"] or 0) for r in rows)
    completed = sum(1 for s in summaries if int(s["valid_L_old"] or 0) + int(s["valid_L_new"] or 0) + int(s["valid_EX_old"] or 0) + int(s["valid_EX_new"] or 0) >= 32)

    lines = [
        "# TARGETED_BATCH2_EXECUTION_REPORT",
        "",
        "Targeted Batch 2. PromptVer predictions were **not** inspected.",
        "Targeted Batch 1, V1, V2, and V3 files were not modified. Witnesses were frozen before execution.",
        "",
        f"Date: {utc()}",
        "",
        "## Required counts",
        "",
        "1. **14 cases frozen**",
        f"2. **Cases completed (coverage-ready): {completed}**",
        f"3. **Conclusive cases: {counts['PATCH'] + counts['MINOR'] + counts['MAJOR']}**",
        f"4. **PATCH: {counts['PATCH']}**",
        f"5. **MINOR: {counts['MINOR']}**",
        f"6. **MAJOR: {counts['MAJOR']}**",
        f"7. **INCONCLUSIVE: {counts['INCONCLUSIVE']}**",
        "",
        "8. **MINOR cases with p_E_old / p_E_new**",
        "",
    ]
    if not minors:
        lines.append("(none)")
    for s in minors:
        lines.append(f"- {s['case_id']}: {s['p_E_old']} / {s['p_E_new']}")
    lines += ["", "9. **MAJOR cases with p_X_old / p_X_new**", ""]
    if not majors:
        lines.append("(none)")
    for s in majors:
        lines.append(f"- {s['case_id']}: {s['p_X_old']} / {s['p_X_new']}")
    lines += [
        "",
        "10. **Cases where expected direction did NOT materialize**",
        "",
    ]
    if not mismatch:
        lines.append("(none beyond INCONCLUSIVE; see table)")
    for m in mismatch:
        lines.append(f"- {m}")
    lines += [
        "",
        "| Case | Expected | Empirical | Why | p_L_old/new | p_E or p_X old/new |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for s in summaries:
        px = f"{s['p_E_old']}/{s['p_E_new']}" if s["expected_direction"] == "EXTENSION" else f"{s['p_X_old']}/{s['p_X_new']}"
        lines.append(f"| {s['case_id']} | {s['expected_direction']} | {s['label']} | {s['explanation']} | {s['p_L_old']}/{s['p_L_new']} | {px} |")
    lines += [
        "",
        f"11. **Technical failures: {len(techs)}** (see TARGETED_BATCH2_TECHNICAL_FAILURES.md)",
        f"12. **Model calls / tokens / latency:** {calls} calls; {pin} input + {pout} output = {pin + pout} tokens; {lat} ms total",
        "13. **PromptVer predictions were never inspected.**",
        "14. **Targeted Batch 1 and V1/V2/V3 were untouched.**",
        "",
        "STOP. Do not compare against PromptVer yet.",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    tlines = ["# TARGETED_BATCH2_TECHNICAL_FAILURES", "", "Technical failures are not behavioral failures.", ""]
    if not techs:
        tlines.append("None recorded.")
    for r in techs:
        tlines.append(f"- {r['case_id']} {r['arm']} {r['phase']} r{r['repetition']}: {r.get('tech_type')} {r.get('tech_summary')}")
    TECHMD.write_text("\n".join(tlines) + "\n", encoding="utf-8")

    cost_fields = ["case_id", "valid_units", "tech_units", "llm_calls", "prompt_tokens", "completion_tokens", "total_tokens", "latency_ms"]
    cost_rows = []
    for cid, rec in recs.items():
        cr = [r for r in rows if r["case_id"] == cid]
        v = [r for r in cr if r.get("valid_run") == "1"]
        t = [r for r in cr if r.get("technical_failure") == "1"]
        pc = sum(int(r["prompt_tokens"] or 0) for r in v)
        cc = sum(int(r["completion_tokens"] or 0) for r in v)
        cost_rows.append({
            "case_id": cid,
            "valid_units": str(len(v)),
            "tech_units": str(len(t)),
            "llm_calls": str(sum(int(r["llm_calls"] or 0) for r in v)),
            "prompt_tokens": str(pc),
            "completion_tokens": str(cc),
            "total_tokens": str(pc + cc),
            "latency_ms": str(sum(int(r["latency_ms"] or 0) for r in cr)),
        })
    with COSTS.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cost_fields)
        w.writeheader()
        w.writerows(cost_rows)
        tot = {
            "case_id": "TOTAL",
            "valid_units": str(sum(int(r["valid_units"]) for r in cost_rows)),
            "tech_units": str(sum(int(r["tech_units"]) for r in cost_rows)),
            "llm_calls": str(sum(int(r["llm_calls"]) for r in cost_rows)),
            "prompt_tokens": str(sum(int(r["prompt_tokens"]) for r in cost_rows)),
            "completion_tokens": str(sum(int(r["completion_tokens"]) for r in cost_rows)),
            "total_tokens": str(sum(int(r["total_tokens"]) for r in cost_rows)),
            "latency_ms": str(sum(int(r["latency_ms"]) for r in cost_rows)),
        }
        w.writerow(tot)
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
