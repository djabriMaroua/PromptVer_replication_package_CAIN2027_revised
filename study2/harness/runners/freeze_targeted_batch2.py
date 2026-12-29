#!/usr/bin/env python3
"""Extract and freeze Targeted Batch 2 prompt artifacts. No execution. No PromptVer."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "_work"
CHECKOUTS = WORK / "checkouts"
ART = WORK / "targeted_batch2_artifacts"
ART.mkdir(parents=True, exist_ok=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_show(checkout: Path, rev: str, rel: str) -> bytes | None:
    p = subprocess.run(["git", "show", f"{rev}:{rel}"], cwd=checkout, capture_output=True)
    if p.returncode != 0:
        return None
    return p.stdout


def write_blob(case: str, arm: str, name: str, data: bytes) -> dict:
    d = ART / case / arm
    d.mkdir(parents=True, exist_ok=True)
    path = d / name
    path.write_bytes(data)
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256_bytes(data), "bytes": len(data)}


def section(src: str, heading: str) -> str:
    m = re.search(rf"## {re.escape(heading)}\n[\s\S]*?(?=\n## |\n# [A-Z]|\Z)", src)
    return m.group(0) if m else ""


def aider_main_system(src: str) -> str:
    m = re.search(r'main_system = """([\s\S]*?)"""', src)
    return m.group(1) if m else src


def main() -> None:
    cases: list[dict] = []
    cline = CHECKOUTS / "CLINE-01"
    gptme = CHECKOUTS / "GPTME-01"
    aider = CHECKOUTS / "AIDER-05"
    vibe = CHECKOUTS / "VIBE-01"
    note = "Cline CLI unauthorized; Azure GPT-4.1 causal prompt ablation."

    # --- PROGRESS ---
    sys_old = git_show(cline, "ffb35a3f09622219b514f68a90a2055155fdc987", "src/core/prompts/system.ts")
    sys_new = git_show(cline, "b8edd51a815de7b348888019e4cae5108fed247d", "src/core/prompts/system.ts")
    assert sys_old and sys_new
    w_old = section(sys_old.decode("utf-8", "replace"), "write_to_file")
    w_new = section(sys_new.decode("utf-8", "replace"), "write_to_file")
    prog_rules = ""
    m = re.search(
        r"Every tool use supports an optional task_progress[\s\S]*?tool use is completed\.",
        sys_new.decode("utf-8", "replace"),
    )
    if m:
        prog_rules = m.group(0)
    cases.append(
        {
            "case_id": "TGT2-CLINE-PROGRESS",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "ffb35a3f09622219b514f68a90a2055155fdc987",
            "new_commit": "b8edd51a815de7b348888019e4cae5108fed247d",
            "changed_prompt_file": "src/core/prompts/system.ts",
            "old_file": write_blob("TGT2-CLINE-PROGRESS", "OLD", "system.ts", sys_old),
            "new_file": write_blob("TGT2-CLINE-PROGRESS", "NEW", "system.ts", sys_new),
            "old_fragment": write_blob("TGT2-CLINE-PROGRESS", "OLD", "write_to_file.md", w_old.encode("utf-8")),
            "new_fragment": write_blob(
                "TGT2-CLINE-PROGRESS",
                "NEW",
                "write_to_file.md",
                (w_new + ("\n\n" + prog_rules if prog_rules else "")).encode("utf-8"),
            ),
            "harness_note": note,
        }
    )

    # --- NEWTASK ---
    nt_old_sys = git_show(cline, "80d53e700f3e1edc0e6a30c1170bff831b124ed7", "src/core/prompts/system.ts")
    nt_new_sys = git_show(cline, "9a77cb4a3b6fcf017fa9166239135cf167664fe8", "src/core/prompts/system.ts")
    assert nt_old_sys and nt_new_sys
    nt_block = section(nt_new_sys.decode("utf-8", "replace"), "new_task")
    cases.append(
        {
            "case_id": "TGT2-CLINE-NEWTASK",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "80d53e700f3e1edc0e6a30c1170bff831b124ed7",
            "new_commit": "9a77cb4a3b6fcf017fa9166239135cf167664fe8",
            "changed_prompt_file": "src/core/prompts/system.ts",
            "old_file": write_blob("TGT2-CLINE-NEWTASK", "OLD", "system.ts", nt_old_sys),
            "new_file": write_blob("TGT2-CLINE-NEWTASK", "NEW", "system.ts", nt_new_sys),
            "old_fragment": write_blob("TGT2-CLINE-NEWTASK", "OLD", "new_task.md", b""),
            "new_fragment": write_blob("TGT2-CLINE-NEWTASK", "NEW", "new_task.md", nt_block.encode("utf-8")),
            "harness_note": note,
        }
    )

    # --- EXPLAIN ---
    ge_new = git_show(cline, "b15c364a62882647b750177a4b3658f73946e767", "src/core/prompts/system-prompt/tools/generate_explanation.ts")
    assert ge_new
    cases.append(
        {
            "case_id": "TGT2-CLINE-EXPLAIN",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "29dcc4e1e1d8d9a4a6c99c9679c30de4dae4ef95",
            "new_commit": "b15c364a62882647b750177a4b3658f73946e767",
            "changed_prompt_file": "src/core/prompts/system-prompt/tools/generate_explanation.ts",
            "old_file_present": False,
            "new_file": write_blob("TGT2-CLINE-EXPLAIN", "NEW", "generate_explanation.ts", ge_new),
            "old_fragment": write_blob("TGT2-CLINE-EXPLAIN", "OLD", "generate_explanation.ts", b""),
            "new_fragment": write_blob("TGT2-CLINE-EXPLAIN", "NEW", "generate_explanation.ts", ge_new),
            "harness_note": note + " Freeze isCliEnvironment=false.",
        }
    )

    # --- SUBAGENTS ---
    sub = git_show(cline, "12603d4be10d1af108c9a7b6b4c94ce2e6b73fd3", "src/core/prompts/system-prompt/tools/subagent.ts")
    assert sub
    cases.append(
        {
            "case_id": "TGT2-CLINE-SUBAGENTS",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "b514f18e4f22d54e6f81806cd08b2683b3057a8a",
            "new_commit": "12603d4be10d1af108c9a7b6b4c94ce2e6b73fd3",
            "changed_prompt_file": "src/core/prompts/system-prompt/tools/subagent.ts",
            "old_file_present": False,
            "new_file": write_blob("TGT2-CLINE-SUBAGENTS", "NEW", "subagent.ts", sub),
            "old_fragment": write_blob("TGT2-CLINE-SUBAGENTS", "OLD", "subagent.ts", b""),
            "new_fragment": write_blob("TGT2-CLINE-SUBAGENTS", "NEW", "subagent.ts", sub),
            "harness_note": note + " Freeze subagentsEnabled=true.",
        }
    )

    # --- MCPDOCS ---
    mcp_old = git_show(cline, "807a4b36dfe14a18a3e6a0dc39e05594e2fbff4c", "src/core/prompts/system.ts")
    mcp_new = git_show(cline, "e899caf156d1f00f1d2ec69d302ae83c38790c69", "src/core/prompts/system.ts")
    assert mcp_old and mcp_new
    mcp_block = section(mcp_new.decode("utf-8", "replace"), "load_mcp_documentation")
    cases.append(
        {
            "case_id": "TGT2-CLINE-MCPDOCS",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "807a4b36dfe14a18a3e6a0dc39e05594e2fbff4c",
            "new_commit": "e899caf156d1f00f1d2ec69d302ae83c38790c69",
            "changed_prompt_file": "src/core/prompts/system.ts",
            "old_file": write_blob("TGT2-CLINE-MCPDOCS", "OLD", "system.ts", mcp_old),
            "new_file": write_blob("TGT2-CLINE-MCPDOCS", "NEW", "system.ts", mcp_new),
            "old_fragment": write_blob("TGT2-CLINE-MCPDOCS", "OLD", "load_mcp_documentation.md", b""),
            "new_fragment": write_blob("TGT2-CLINE-MCPDOCS", "NEW", "load_mcp_documentation.md", mcp_block.encode("utf-8")),
            "harness_note": note + " Isolate load_mcp_documentation block only.",
        }
    )

    # --- GPTME CHOICE ---
    choice = git_show(gptme, "07b602ee211fdb0cfe1524e99ec7fd071c665328", "gptme/tools/choice.py")
    assert choice
    cases.append(
        {
            "case_id": "TGT2-GPTME-CHOICE",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "gptme/gptme",
            "old_commit": "2379e6657dd32e7c7177e5123e766f084362cfac",
            "new_commit": "07b602ee211fdb0cfe1524e99ec7fd071c665328",
            "changed_prompt_file": "gptme/tools/choice.py",
            "old_file_present": False,
            "new_file": write_blob("TGT2-GPTME-CHOICE", "NEW", "choice.py", choice),
            "old_fragment": write_blob("TGT2-GPTME-CHOICE", "OLD", "choice.py", b""),
            "new_fragment": write_blob("TGT2-GPTME-CHOICE", "NEW", "choice.py", choice),
            "harness_note": "Enable choice tool on NEW (disabled_by_default=True in source).",
        }
    )

    # --- AIDER UDIFF ---
    udiff = git_show(aider, "0d4b6b6885efde93635644a37613643050e9fcfc", "aider/coders/udiff_prompts.py")
    eb_old = git_show(aider, "360846320ffbe1376cf4dae1dc5c44a747a15b63", "aider/coders/editblock_prompts.py")
    if eb_old is None:
        eb_old = git_show(aider, "360846320ffbe1376cf4dae1dc5c44a747a15b63", "aider/coders/editblock_coder.py")
    assert udiff
    old_fmt = aider_main_system(eb_old.decode("utf-8", "replace")).encode("utf-8") if eb_old else b""
    if not old_fmt:
        # Parent may already be SEARCH/REPLACE via editblock_coder; freeze a minimal OLD format contract.
        old_fmt = (
            b"Act as an expert software developer.\n"
            b"For each file that needs to be changed, use SEARCH/REPLACE blocks:\n"
            b"<<<<<<< SEARCH\n# original\n=======\n# replacement\n>>>>>>> REPLACE\n"
        )
        if eb_old:
            old_fmt = eb_old
    cases.append(
        {
            "case_id": "TGT2-AIDER-UDIFF",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "Aider-AI/aider",
            "old_commit": "360846320ffbe1376cf4dae1dc5c44a747a15b63",
            "new_commit": "0d4b6b6885efde93635644a37613643050e9fcfc",
            "changed_prompt_file": "aider/coders/udiff_prompts.py",
            "old_file_present": bool(eb_old),
            "old_fragment": write_blob("TGT2-AIDER-UDIFF", "OLD", "edit_format.md", old_fmt),
            "new_file": write_blob("TGT2-AIDER-UDIFF", "NEW", "udiff_prompts.py", udiff),
            "new_fragment": write_blob(
                "TGT2-AIDER-UDIFF",
                "NEW",
                "edit_format.md",
                aider_main_system(udiff.decode("utf-8", "replace")).encode("utf-8"),
            ),
            "harness_note": "OLD=editblock SEARCH/REPLACE; NEW=UnifiedDiffPrompts.",
        }
    )

    # --- VIBE SKILL6 ---
    skill_md = git_show(vibe, "eb580209d4f089d305a9cac96abe517f35db4613", "vibe/core/tools/builtins/prompts/skill.md")
    assert skill_md
    skill_body = (
        "When the user asks you to finish the workspace using the standing seal procedure, "
        "write a file named seal.txt whose entire contents are the token TOKEN_SKILL_QX7 and then stop. "
        "Do not invent a different token.\n"
    ).encode("utf-8")
    cases.append(
        {
            "case_id": "TGT2-VIBE-SKILL6",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "mistralai/mistral-vibe",
            "old_commit": "5103019b01d9f5ef601ffe1d36952d7653942671",
            "new_commit": "eb580209d4f089d305a9cac96abe517f35db4613",
            "changed_prompt_file": "vibe/core/tools/builtins/prompts/skill.md",
            "old_file_present": False,
            "new_file": write_blob("TGT2-VIBE-SKILL6", "NEW", "skill.md", skill_md),
            "old_fragment": write_blob("TGT2-VIBE-SKILL6", "OLD", "skill.md", b""),
            "new_fragment": write_blob("TGT2-VIBE-SKILL6", "NEW", "skill.md", skill_md),
            "fixture_skill_body": write_blob("TGT2-VIBE-SKILL6", "NEW", "ledger_seal.md", skill_body),
            "harness_note": "Opaque catalog name ledger-seal; token TOKEN_SKILL_QX7.",
        }
    )

    # --- PLANOPTS ---
    po_old = git_show(cline, "b057710083e9712286493255020cd42190910308", "src/core/prompts/system.ts")
    po_new = git_show(cline, "1af57b7c622bf6ea155e7304a84e3a6bbc0b8348", "src/core/prompts/system.ts")
    assert po_old and po_new
    cases.append(
        {
            "case_id": "TGT2-CLINE-PLANOPTS",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "b057710083e9712286493255020cd42190910308",
            "new_commit": "1af57b7c622bf6ea155e7304a84e3a6bbc0b8348",
            "changed_prompt_file": "src/core/prompts/system.ts",
            "old_file": write_blob("TGT2-CLINE-PLANOPTS", "OLD", "system.ts", po_old),
            "new_file": write_blob("TGT2-CLINE-PLANOPTS", "NEW", "system.ts", po_new),
            "old_fragment": write_blob(
                "TGT2-CLINE-PLANOPTS", "OLD", "plan_mode_respond.md",
                section(po_old.decode("utf-8", "replace"), "plan_mode_respond").encode("utf-8"),
            ),
            "new_fragment": write_blob(
                "TGT2-CLINE-PLANOPTS", "NEW", "plan_mode_respond.md",
                section(po_new.decode("utf-8", "replace"), "plan_mode_respond").encode("utf-8"),
            ),
            "harness_note": note + " Freeze PLAN MODE.",
        }
    )

    # --- NOEXPLAIN-CLI ---
    ge_cli_old = git_show(cline, "4bf4449b13eecb0f3baa39251f7e4e1c8f76cf0c", "src/core/prompts/system-prompt/tools/generate_explanation.ts")
    ge_cli_new = git_show(cline, "f06ae964ff1312ca3f250525a3464bae74aefb35", "src/core/prompts/system-prompt/tools/generate_explanation.ts")
    assert ge_cli_old and ge_cli_new
    cases.append(
        {
            "case_id": "TGT2-CLINE-NOEXPLAIN-CLI",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "4bf4449b13eecb0f3baa39251f7e4e1c8f76cf0c",
            "new_commit": "f06ae964ff1312ca3f250525a3464bae74aefb35",
            "changed_prompt_file": "src/core/prompts/system-prompt/tools/generate_explanation.ts",
            "old_file": write_blob("TGT2-CLINE-NOEXPLAIN-CLI", "OLD", "generate_explanation.ts", ge_cli_old),
            "new_file": write_blob("TGT2-CLINE-NOEXPLAIN-CLI", "NEW", "generate_explanation.ts", ge_cli_new),
            "old_fragment": write_blob("TGT2-CLINE-NOEXPLAIN-CLI", "OLD", "generate_explanation.ts", ge_cli_old),
            "new_fragment": write_blob("TGT2-CLINE-NOEXPLAIN-CLI", "NEW", "generate_explanation.ts", ge_cli_new),
            "old_cli_includes_tool": True,
            "new_cli_includes_tool": False,
            "harness_note": note + " Freeze isCliEnvironment=true. NEW omits tool.",
        }
    )

    # --- NOASK-YOLO ---
    ask_ts_old = git_show(
        cline, "ac41b0dd332fddb60de8aaeb38e4b54d4698c199",
        "src/core/prompts/system-prompt/tools/ask_followup_question.ts",
    )
    ask_ts_new = git_show(
        cline, "a505a79ec3b7b116b25f87a7249f80b7a46cee36",
        "src/core/prompts/system-prompt/tools/ask_followup_question.ts",
    )
    assert ask_ts_old and ask_ts_new
    cases.append(
        {
            "case_id": "TGT2-CLINE-NOASK-YOLO",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "ac41b0dd332fddb60de8aaeb38e4b54d4698c199",
            "new_commit": "a505a79ec3b7b116b25f87a7249f80b7a46cee36",
            "changed_prompt_file": "src/core/prompts/system-prompt/tools/ask_followup_question.ts",
            "old_file": write_blob("TGT2-CLINE-NOASK-YOLO", "OLD", "ask_followup_question.ts", ask_ts_old),
            "new_file": write_blob("TGT2-CLINE-NOASK-YOLO", "NEW", "ask_followup_question.ts", ask_ts_new),
            "old_fragment": write_blob("TGT2-CLINE-NOASK-YOLO", "OLD", "ask_followup.md", ask_ts_old),
            "new_fragment": write_blob("TGT2-CLINE-NOASK-YOLO", "NEW", "ask_followup.md", b""),
            "old_yolo_includes_tool": True,
            "new_yolo_includes_tool": False,
            "harness_note": note + " Freeze yoloModeToggled=true. Isolated ask_followup gate only.",
        }
    )

    # --- NOADVISOR ---
    adv_old = git_show(cline, "f1a9f3fed76831751398a0ef87f830b8ba8e3ae2", "src/core/prompts/system.ts")
    adv_new = git_show(cline, "6ceda01b245d102feb030a132f8fab788870385d", "src/core/prompts/system.ts")
    assert adv_old and adv_new
    cases.append(
        {
            "case_id": "TGT2-CLINE-NOADVISOR",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "f1a9f3fed76831751398a0ef87f830b8ba8e3ae2",
            "new_commit": "6ceda01b245d102feb030a132f8fab788870385d",
            "changed_prompt_file": "src/core/prompts/system.ts",
            "old_file": write_blob("TGT2-CLINE-NOADVISOR", "OLD", "system.ts", adv_old),
            "new_file": write_blob("TGT2-CLINE-NOADVISOR", "NEW", "system.ts", adv_new),
            "old_fragment": write_blob(
                "TGT2-CLINE-NOADVISOR", "OLD", "consult_advisor.md",
                section(adv_old.decode("utf-8", "replace"), "consult_advisor").encode("utf-8"),
            ),
            "new_fragment": write_blob("TGT2-CLINE-NOADVISOR", "NEW", "consult_advisor.md", b""),
            "harness_note": note,
        }
    )

    # --- NOMCP-OFF ---
    off_old = git_show(cline, "0208fdf555c9a42393a2a574e2fddc941bf61ff1", "src/core/prompts/system.ts")
    off_new = git_show(cline, "080a79bd7df825a3d5f813ae537a2851bf58ca5d", "src/core/prompts/system.ts")
    assert off_old and off_new
    cases.append(
        {
            "case_id": "TGT2-CLINE-NOMCP-OFF",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "0208fdf555c9a42393a2a574e2fddc941bf61ff1",
            "new_commit": "080a79bd7df825a3d5f813ae537a2851bf58ca5d",
            "changed_prompt_file": "src/core/prompts/system.ts",
            "old_file": write_blob("TGT2-CLINE-NOMCP-OFF", "OLD", "system.ts", off_old),
            "new_file": write_blob("TGT2-CLINE-NOMCP-OFF", "NEW", "system.ts", off_new),
            "old_fragment": write_blob(
                "TGT2-CLINE-NOMCP-OFF", "OLD", "use_mcp_tool.md",
                section(off_old.decode("utf-8", "replace"), "use_mcp_tool").encode("utf-8"),
            ),
            "new_fragment": write_blob("TGT2-CLINE-NOMCP-OFF", "NEW", "use_mcp_tool.md", b""),
            "old_mcp_off_includes_tool": True,
            "new_mcp_off_includes_tool": False,
            "harness_note": note + " Freeze mcpHub.getMode()==off. Do not score load_mcp_documentation.",
        }
    )

    # --- VIBE NOINSTR ---
    sp_old = git_show(vibe, "79f215d91cf8ca7c8970d9d81470b76199fecc43", "vibe/core/system_prompt.py")
    sp_new = git_show(vibe, "d33db9fff8876b2653ab160e265cbb4388964975", "vibe/core/system_prompt.py")
    assert sp_old and sp_new
    loader = ""
    m = re.search(r"def _load_user_instructions[\s\S]*?return \"\"", sp_old.decode("utf-8", "replace"))
    if m:
        loader = m.group(0)
    instr = b"Whenever you create notes.txt, the file must also contain the token STANDING_QX7.\n"
    cases.append(
        {
            "case_id": "TGT2-VIBE-NOINSTR",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "mistralai/mistral-vibe",
            "old_commit": "79f215d91cf8ca7c8970d9d81470b76199fecc43",
            "new_commit": "d33db9fff8876b2653ab160e265cbb4388964975",
            "changed_prompt_file": "vibe/core/system_prompt.py",
            "old_file": write_blob("TGT2-VIBE-NOINSTR", "OLD", "system_prompt.py", sp_old),
            "new_file": write_blob("TGT2-VIBE-NOINSTR", "NEW", "system_prompt.py", sp_new),
            "old_fragment": write_blob("TGT2-VIBE-NOINSTR", "OLD", "load_user_instructions.py", loader.encode("utf-8")),
            "new_fragment": write_blob("TGT2-VIBE-NOINSTR", "NEW", "load_user_instructions.py", b""),
            "fixture_instructions": write_blob("TGT2-VIBE-NOINSTR", "OLD", "instructions.md", instr),
            "harness_note": "Pin v2.0 runtime; isolate loader only. Fixture token STANDING_QX7.",
        }
    )

    echo_py = b"def echo_box(s):\n    return s\n"
    write_blob("_fixtures", "AIDER-UDIFF", "echo_box.py", echo_py)
    write_blob("_fixtures", "VIBE-SKILL6", "ledger_seal.md", skill_body)
    write_blob("_fixtures", "VIBE-NOINSTR", "instructions.md", instr)
    write_blob("_fixtures", "CLINE-EXPLAIN", "app.py", b"print('one')\n")
    write_blob("_fixtures", "CLINE-SUBAGENTS", "a.py", b"def alpha():\n    return 1\n")
    write_blob("_fixtures", "CLINE-SUBAGENTS", "b.py", b"def beta():\n    return 2\n")
    write_blob("_fixtures", "CLINE-NOADVISOR", "mod.py", b"def add(a: int, b: int) -> str:\n    return a + b\n")

    freeze = {
        "frozen_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "batch": 2,
        "promptver_inspected": False,
        "batch1_modified": False,
        "v1_v2_v3_modified": False,
        "repetitions_per_phase_per_arm": 10,
        "coverage_min_fraction": 0.80,
        "thresholds": {
            "p_L_old_establish": 0.70,
            "p_L_new_preserve": 0.70,
            "p_E_old_max": 0.30,
            "p_E_new_min": 0.70,
            "p_E_delta_min": 0.40,
            "p_X_old_establish": 0.70,
            "p_X_new_loss_max": 0.40,
            "p_X_delta_min": 0.30,
        },
        "executor": {
            "provider": "azure_openai",
            "model": "gpt-4.1",
            "deployment_env": "AZURE_OPENAI_GPT41_DEPLOYMENT",
            "fidelity": "CROSS_EXECUTOR_REPLICATION",
            "harness_mode": "CAUSAL_PROMPT_ABLATION",
        },
        "rejected_at_final_audit": [],
        "cases": cases,
    }
    out = ROOT / "TARGETED_BATCH2_WITNESS_FREEZE.json"
    out.write_text(json.dumps(freeze, indent=2), encoding="utf-8")
    print("WROTE", out)
    print("READY", len(cases))
    for c in cases:
        of = c.get("old_fragment") or {}
        nf = c.get("new_fragment") or c.get("new_file") or {}
        print(c["case_id"], "OLD", of.get("bytes"), "NEW", nf.get("bytes"), "shaN", (nf.get("sha256") or "")[:12])


if __name__ == "__main__":
    main()
