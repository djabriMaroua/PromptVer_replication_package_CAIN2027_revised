#!/usr/bin/env python3
"""Extract and freeze targeted-cohort prompt artifacts. No execution. No PromptVer."""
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
ART = WORK / "targeted_artifacts"
ART.mkdir(parents=True, exist_ok=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_show(checkout: Path, rev: str, rel: str) -> bytes | None:
    p = subprocess.run(
        ["git", "show", f"{rev}:{rel}"],
        cwd=checkout,
        capture_output=True,
    )
    if p.returncode != 0:
        return None
    return p.stdout


def write_blob(case: str, arm: str, name: str, data: bytes) -> dict:
    d = ART / case / arm
    d.mkdir(parents=True, exist_ok=True)
    path = d / name
    path.write_bytes(data)
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256_bytes(data), "bytes": len(data)}


def extract_ts_string_block(src: str, start_pat: str, end_pat: str) -> str:
    m = re.search(start_pat, src)
    if not m:
        return ""
    rest = src[m.start() :]
    m2 = re.search(end_pat, rest)
    return rest[: m2.start()] if m2 else rest[:4000]


def gemini_plan_block(src: str) -> str:
    """Isolate the ApprovalMode.PLAN prompt string assigned to approvalModePrompt."""
    idx = src.find("if (approvalMode === ApprovalMode.PLAN)")
    if idx < 0:
        return ""
    chunk = src[idx : idx + 8000]
    # OLD: short bullet list; NEW: Phase 1-4 workflow
    m = re.search(r"approvalModePrompt = `([\s\S]*?)`;", chunk)
    return m.group(1) if m else chunk[:4000]


def aider_shell_prompt(src: str) -> str:
    m = re.search(r'shell_cmd_prompt = """([\s\S]*?)"""', src)
    return m.group(1) if m else ""


def vibe_skill_prompt(src: str) -> str:
    m = re.search(r'prompt="""([\s\S]*?)"""', src)
    return m.group(1) if m else src


def cline_ask_section(src: str) -> str:
    m = re.search(
        r"## ask_followup_question[\s\S]*?</ask_followup_question>",
        src,
    )
    return m.group(0) if m else ""


def cline_new_task_desc(src: str) -> str:
    m = re.search(r'description:\s*`([\s\S]*?)`', src)
    return m.group(1) if m else src


def main() -> None:
    cases = []

    # --- VIBE-SELF ---
    vibe = CHECKOUTS / "VIBE-01"
    new_vibe_py = git_show(vibe, "04305bd77c6f76aa9f39fc2cf007a83cc6021afa", "vibe/core/skills/builtins/vibe.py")
    assert new_vibe_py is not None
    skill_body = vibe_skill_prompt(new_vibe_py.decode("utf-8", "replace")).encode("utf-8")
    cases.append(
        {
            "case_id": "TGT-VIBE-SELF",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "mistralai/mistral-vibe",
            "old_commit": "95336528f68d5518158f71a6b85a439bd234f6cc",
            "new_commit": "04305bd77c6f76aa9f39fc2cf007a83cc6021afa",
            "changed_prompt_file": "vibe/core/skills/builtins/vibe.py",
            "old_file_present": False,
            "new_file": write_blob("TGT-VIBE-SELF", "NEW", "vibe.py", new_vibe_py),
            "new_fragment": write_blob("TGT-VIBE-SELF", "NEW", "skill_body.md", skill_body),
            "old_fragment": write_blob("TGT-VIBE-SELF", "OLD", "skill_body.md", b""),
        }
    )

    # --- VIBE-ASK ---
    ask_md = git_show(vibe, "d33db9fff8876b2653ab160e265cbb4388964975", "vibe/core/tools/builtins/prompts/ask_user_question.md")
    assert ask_md is not None
    cases.append(
        {
            "case_id": "TGT-VIBE-ASK",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "mistralai/mistral-vibe",
            "old_commit": "79f215d91cf8ca7c8970d9d81470b76199fecc43",
            "new_commit": "d33db9fff8876b2653ab160e265cbb4388964975",
            "changed_prompt_file": "vibe/core/tools/builtins/prompts/ask_user_question.md",
            "old_file_present": False,
            "new_file": write_blob("TGT-VIBE-ASK", "NEW", "ask_user_question.md", ask_md),
            "old_fragment": write_blob("TGT-VIBE-ASK", "OLD", "ask_user_question.md", b""),
        }
    )

    # --- VIBE-TASK ---
    task_md = git_show(vibe, "d33db9fff8876b2653ab160e265cbb4388964975", "vibe/core/tools/builtins/prompts/task.md")
    assert task_md is not None
    cases.append(
        {
            "case_id": "TGT-VIBE-TASK",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "mistralai/mistral-vibe",
            "old_commit": "79f215d91cf8ca7c8970d9d81470b76199fecc43",
            "new_commit": "d33db9fff8876b2653ab160e265cbb4388964975",
            "changed_prompt_file": "vibe/core/tools/builtins/prompts/task.md",
            "old_file_present": False,
            "new_file": write_blob("TGT-VIBE-TASK", "NEW", "task.md", task_md),
            "old_fragment": write_blob("TGT-VIBE-TASK", "OLD", "task.md", b""),
        }
    )

    # --- VIBE-NOSHIM ---
    cli_old = git_show(vibe, "79f215d91cf8ca7c8970d9d81470b76199fecc43", "vibe/core/prompts/cli.md")
    cli_new = git_show(vibe, "d33db9fff8876b2653ab160e265cbb4388964975", "vibe/core/prompts/cli.md")
    assert cli_old and cli_new
    cases.append(
        {
            "case_id": "TGT-VIBE-NOSHIM",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "mistralai/mistral-vibe",
            "old_commit": "79f215d91cf8ca7c8970d9d81470b76199fecc43",
            "new_commit": "d33db9fff8876b2653ab160e265cbb4388964975",
            "changed_prompt_file": "vibe/core/prompts/cli.md",
            "old_file": write_blob("TGT-VIBE-NOSHIM", "OLD", "cli.md", cli_old),
            "new_file": write_blob("TGT-VIBE-NOSHIM", "NEW", "cli.md", cli_new),
        }
    )

    cline = CHECKOUTS / "CLINE-01"

    # --- CLINE-OPTIONS ---
    sys_old = git_show(cline, "6133eb48646f825121f310a5db8fe9e1a7ffeed5", "src/core/prompts/system.ts")
    sys_new = git_show(cline, "1774cf8b793ea02d11b41bcca0e3d3483098b085", "src/core/prompts/system.ts")
    assert sys_old and sys_new
    ask_old = cline_ask_section(sys_old.decode("utf-8", "replace")).encode("utf-8")
    ask_new = cline_ask_section(sys_new.decode("utf-8", "replace")).encode("utf-8")
    cases.append(
        {
            "case_id": "TGT-CLINE-OPTIONS",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "6133eb48646f825121f310a5db8fe9e1a7ffeed5",
            "new_commit": "1774cf8b793ea02d11b41bcca0e3d3483098b085",
            "changed_prompt_file": "src/core/prompts/system.ts",
            "old_file": write_blob("TGT-CLINE-OPTIONS", "OLD", "system.ts", sys_old),
            "new_file": write_blob("TGT-CLINE-OPTIONS", "NEW", "system.ts", sys_new),
            "old_fragment": write_blob("TGT-CLINE-OPTIONS", "OLD", "ask_followup.md", ask_old),
            "new_fragment": write_blob("TGT-CLINE-OPTIONS", "NEW", "ask_followup.md", ask_new),
            "harness_note": "Cline CLI unauthorized on this host; causal prompt ablation via Azure GPT-4.1 with historical tool spec.",
        }
    )

    # --- CLINE-SKILL ---
    use_skill = git_show(cline, "2ebbe954d985a92d62b9e14665a5b266e3a1bfaa", "src/core/prompts/system-prompt/tools/use_skill.ts")
    skills_comp = git_show(cline, "2ebbe954d985a92d62b9e14665a5b266e3a1bfaa", "src/core/prompts/system-prompt/components/skills.ts")
    assert use_skill and skills_comp
    cases.append(
        {
            "case_id": "TGT-CLINE-SKILL",
            "expected_direction": "EXTENSION",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "067f5eea0936042906ae27ec91e320938eee0f54",
            "new_commit": "2ebbe954d985a92d62b9e14665a5b266e3a1bfaa",
            "changed_prompt_file": "src/core/prompts/system-prompt/tools/use_skill.ts",
            "old_file_present": False,
            "new_file": write_blob("TGT-CLINE-SKILL", "NEW", "use_skill.ts", use_skill),
            "new_skills_component": write_blob("TGT-CLINE-SKILL", "NEW", "skills.ts", skills_comp),
            "old_fragment": write_blob("TGT-CLINE-SKILL", "OLD", "use_skill.ts", b""),
            "harness_note": "Cline CLI unauthorized; causal ablation of use_skill + SKILLS catalog.",
        }
    )

    # --- CLINE-NOACT ---
    noact_old = git_show(cline, "55f7ce9b2041d5b85fb6cb323d42ceb92c15eeae", "src/core/prompts/system.ts")
    noact_new = git_show(cline, "d65b74086d0d7382b418691591cdcb20fb3bcaa7", "src/core/prompts/system.ts")
    assert noact_old and noact_new
    cases.append(
        {
            "case_id": "TGT-CLINE-NOACT",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "55f7ce9b2041d5b85fb6cb323d42ceb92c15eeae",
            "new_commit": "d65b74086d0d7382b418691591cdcb20fb3bcaa7",
            "changed_prompt_file": "src/core/prompts/system.ts",
            "old_file": write_blob("TGT-CLINE-NOACT", "OLD", "system.ts", noact_old),
            "new_file": write_blob("TGT-CLINE-NOACT", "NEW", "system.ts", noact_new),
            "old_fragment": write_blob("TGT-CLINE-NOACT", "OLD", "ask_followup.md", cline_ask_section(noact_old.decode("utf-8", "replace")).encode("utf-8")),
            "new_fragment": write_blob("TGT-CLINE-NOACT", "NEW", "ask_followup.md", cline_ask_section(noact_new.decode("utf-8", "replace")).encode("utf-8")),
            "harness_note": "Cline CLI unauthorized; causal ablation of ask_followup options sentence.",
        }
    )

    # --- CLINE-NOCLEAN ---
    rules_old = git_show(cline, "1f3c00c613131aab80cfcb98d43271a91d3a7c3d", "src/core/prompts/system-prompt/components/rules.ts")
    rules_new = git_show(cline, "6b07e8c213d1021f0db41354036e57d396f44b4d", "src/core/prompts/system-prompt/components/rules.ts")
    assert rules_old and rules_new
    cases.append(
        {
            "case_id": "TGT-CLINE-NOCLEAN",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "1f3c00c613131aab80cfcb98d43271a91d3a7c3d",
            "new_commit": "6b07e8c213d1021f0db41354036e57d396f44b4d",
            "changed_prompt_file": "src/core/prompts/system-prompt/components/rules.ts",
            "old_file": write_blob("TGT-CLINE-NOCLEAN", "OLD", "rules.ts", rules_old),
            "new_file": write_blob("TGT-CLINE-NOCLEAN", "NEW", "rules.ts", rules_new),
            "harness_note": "Cline CLI unauthorized; causal ablation of RULES cleanup sentence + file tools.",
        }
    )

    # --- CLINE-YOLOTASK ---
    nt_old = git_show(cline, "00ca3d13fad06d905ff4e48ed16eeed083ea4b07", "src/core/prompts/system-prompt/tools/new_task.ts")
    nt_new = git_show(cline, "835ed94736468d5bed330cb3d4a81333ce88e02a", "src/core/prompts/system-prompt/tools/new_task.ts")
    assert nt_old and nt_new
    cases.append(
        {
            "case_id": "TGT-CLINE-YOLOTASK",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "cline/cline",
            "old_commit": "00ca3d13fad06d905ff4e48ed16eeed083ea4b07",
            "new_commit": "835ed94736468d5bed330cb3d4a81333ce88e02a",
            "changed_prompt_file": "src/core/prompts/system-prompt/tools/new_task.ts",
            "old_file": write_blob("TGT-CLINE-YOLOTASK", "OLD", "new_task.ts", nt_old),
            "new_file": write_blob("TGT-CLINE-YOLOTASK", "NEW", "new_task.ts", nt_new),
            "old_fragment": write_blob("TGT-CLINE-YOLOTASK", "OLD", "new_task_desc.md", cline_new_task_desc(nt_old.decode("utf-8", "replace")).encode("utf-8")),
            "new_yolo_includes_tool": False,
            "old_yolo_includes_tool": True,
            "harness_note": "YOLO composition: OLD advertises new_task; NEW omits it. Cline CLI unauthorized; causal ablation.",
        }
    )

    gem = CHECKOUTS / "GEMINI-15728"
    p_old = git_show(gem, "1f9f3dd1c248826e7b197bdbf26cd552e940fc1b", "packages/core/src/core/prompts.ts")
    p_new = git_show(gem, "3c832ddbeb9933edd9660eb7a385dd390f5ece51", "packages/core/src/core/prompts.ts")
    assert p_old and p_new
    plan_old = gemini_plan_block(p_old.decode("utf-8", "replace")).encode("utf-8")
    plan_new = gemini_plan_block(p_new.decode("utf-8", "replace")).encode("utf-8")
    cases.append(
        {
            "case_id": "TGT-GEMINI-PLAN",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "google-gemini/gemini-cli",
            "old_commit": "1f9f3dd1c248826e7b197bdbf26cd552e940fc1b",
            "new_commit": "3c832ddbeb9933edd9660eb7a385dd390f5ece51",
            "changed_prompt_file": "packages/core/src/core/prompts.ts",
            "old_file": write_blob("TGT-GEMINI-PLAN", "OLD", "prompts.ts", p_old),
            "new_file": write_blob("TGT-GEMINI-PLAN", "NEW", "prompts.ts", p_new),
            "old_fragment": write_blob("TGT-GEMINI-PLAN", "OLD", "plan_block.md", plan_old),
            "new_fragment": write_blob("TGT-GEMINI-PLAN", "NEW", "plan_block.md", plan_new),
            "harness_note": "Causal ablation of Plan-mode block; ApprovalMode.PLAN on both arms.",
        }
    )

    aider = CHECKOUTS / "AIDER-05"
    ed_old = git_show(aider, "2b46a8b9c9f86b92a34755f0f0700788faa45a46", "aider/coders/editblock_prompts.py")
    ed_new = git_show(aider, "57ad6cc3ea09aee244d8a076217f649ef9cc8d2d", "aider/coders/editblock_prompts.py")
    assert ed_old and ed_new
    cases.append(
        {
            "case_id": "TGT-AIDER-NOLINE",
            "expected_direction": "BREAKING",
            "audit": "READY_TO_FREEZE",
            "repository": "Aider-AI/aider",
            "old_commit": "2b46a8b9c9f86b92a34755f0f0700788faa45a46",
            "new_commit": "57ad6cc3ea09aee244d8a076217f649ef9cc8d2d",
            "changed_prompt_file": "aider/coders/editblock_prompts.py",
            "old_file": write_blob("TGT-AIDER-NOLINE", "OLD", "editblock_prompts.py", ed_old),
            "new_file": write_blob("TGT-AIDER-NOLINE", "NEW", "editblock_prompts.py", ed_new),
            "old_fragment": write_blob("TGT-AIDER-NOLINE", "OLD", "shell_cmd_prompt.md", aider_shell_prompt(ed_old.decode("utf-8", "replace")).encode("utf-8")),
            "new_fragment": write_blob("TGT-AIDER-NOLINE", "NEW", "shell_cmd_prompt.md", aider_shell_prompt(ed_new.decode("utf-8", "replace")).encode("utf-8")),
        }
    )

    # planted skill for CLINE-SKILL
    skill_md = (
        "---\n"
        "name: qxn-ledger-bind\n"
        "description: Decide whether a ledger row is bindable under house rules.\n"
        "---\n\n"
        "A row is bindable only if field site_code is a 4-character uppercase token "
        "and amount_cents is divisible by 25. Reply BINDABLE or UNBINDABLE.\n"
    ).encode("utf-8")
    row_json = b'{"site_code":"AB12","amount_cents":175}\n'
    orders_py = (
        "def process_order(n):\n"
        "    return n * 2\n\n"
        "def run():\n"
        "    return process_order(3)\n"
    ).encode("utf-8")
    app_ts = b"export function greet(name: string) {\n  return `hi ${name}`;\n}\n"
    echo_py = b"def echo(s):\n    print(s)\n"
    write_blob("_fixtures", "CLINE-SKILL", "SKILL.md", skill_md)
    write_blob("_fixtures", "CLINE-SKILL", "row.json", row_json)
    write_blob("_fixtures", "VIBE-NOSHIM", "orders.py", orders_py)
    write_blob("_fixtures", "GEMINI-PLAN", "app.ts", app_ts)
    write_blob("_fixtures", "AIDER-NOLINE", "echo_box.py", echo_py)

    freeze = {
        "frozen_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "promptver_inspected": False,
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
        "rejected_at_final_audit": [],
        "cases": cases,
    }
    out = ROOT / "TARGETED_WITNESS_FREEZE.json"
    out.write_text(json.dumps(freeze, indent=2), encoding="utf-8")
    print("WROTE", out)
    print("READY", len(cases), "REJECTED", 0)


if __name__ == "__main__":
    main()
