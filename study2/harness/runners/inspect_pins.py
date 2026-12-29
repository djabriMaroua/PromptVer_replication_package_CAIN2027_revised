#!/usr/bin/env python3
"""Fetch pinned commits and inspect named paths. No prompt rewriting."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS = ROOT / "_work" / "repos"

CASES = [
    {
        "id": "OH-001",
        "repo": "software-agent-sdk",
        "pin": "1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2",
        "paths": [],
        "hint": "suffix / native_tool_calling",
    },
    {
        "id": "MSWE-001",
        "repo": "mini-swe-agent",
        "pin": "dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77",
        "paths": ["src/minisweagent/config/benchmarks/swebench.yaml"],
    },
    {
        "id": "DEEP-01",
        "repo": "deepagents",
        "pin": "d53c8f4f481288a3aa04a5e62362beba6ed7e57a",
        "paths": [],
        "hint": "MEMORY_SYSTEM_PROMPT",
    },
    {
        "id": "GOOSE-01",
        "repo": "goose",
        "pin": "12a346fec1bc1d31268b95440b7a1f38e5f3b4a9",
        "paths": ["crates/goose/src/prompts/system.md"],
    },
    {
        "id": "GEMINI-01",
        "repo": "gemini-cli",
        "pin": "e03042657bc73b04901cf71a5b19ad125da93a54",
        "paths": [],
        "hint": "Git Repository sentence",
    },
    {
        "id": "GEMINI-03",
        "repo": "gemini-cli",
        "pin": "6b7dc4d822329ca70b3e67fac0f79ddd32ed176a",
        "paths": [],
        "hint": "Engineering Standards snippets.ts",
    },
    {
        "id": "CLINE-01",
        "repo": "cline",
        "pin": "6d93c8af2da94b27e53cfc10982cd258fcdba8fc",
        "paths": [],
        "hint": "YOLO_CLINE_SYSTEM_PROMPT",
    },
    {
        "id": "CLINE-02",
        "repo": "cline",
        "pin": "7810a81efe6c6ddbbf39d40ae01a6120bc61c75d",
        "paths": [],
        "hint": "DEFAULT system prompt",
    },
    {
        "id": "SMOL-01",
        "repo": "smolagents",
        "pin": "48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0",
        "paths": [],
        "hint": "toolcalling_agent.yaml",
    },
    {
        "id": "AIDER-05",
        "repo": "aider",
        "pin": "7be08c782c91b5ba5491f40eafde131689edf9a7",
        "paths": [],
        "hint": "EditBlockPrompts.system_reminder",
    },
    {
        "id": "QWEN-01",
        "repo": "qwen-code",
        "pin": "230f4af276a9a27de5f846f1f67859e048e31e3a",
        "paths": [],
        "hint": "buildManagedAutoMemoryPrompt",
    },
    {
        "id": "VIBE-01",
        "repo": "mistral-vibe",
        "pin": "54b9a1745730f395cdfdd8685b43266d1bb72311",
        "paths": [],
        "hint": "cli.md",
    },
    {
        "id": "AIDERDESK-01",
        "repo": "aider-desk",
        "pin": "cd49ed0f",
        "paths": [
            "resources/prompts/system-prompt.hbs",
            "resources/prompts/init-project.hbs",
            "resources/prompts/workflow.hbs",
        ],
    },
    {
        "id": "GAIA-01",
        "repo": "gaia",
        "pin": "733822e282bc80d1b3567b2bc25d4928eba74461",
        "paths": [],
        "hint": "_SYSTEM_PROMPT EmailTriageAgent",
    },
    {
        "id": "GPTME-01",
        "repo": "gptme",
        "pin": "5bfb8440c36edbef1d4bfff08bc15d83caab599f",
        "paths": ["gptme/tools/complete.py"],
    },
    {
        "id": "LETTA-01",
        "repo": "letta",
        "pin": "f0364bc08bce3cb2ad7bf1508654d8e0dfb59703",
        "paths": ["letta/prompts/summarizer_prompt.py"],
    },
    {
        "id": "PRAGENT-01",
        "repo": "pr-agent",
        "pin": "bea693bc8448eb3ce58509e4166ba080cdc9744e",
        "paths": [],
        "hint": "pr_questions_prompts.toml pr_line_questions_prompts.toml",
    },
    {
        "id": "ZED-01",
        "repo": "zed",
        "pin": "ab017129d8646b09c29f1fa9ef3d07b318f68005",
        "paths": ["crates/assistant_tools/src/templates/edit_file_prompt.hbs"],
    },
    {
        "id": "GEMINI-15728",
        "repo": "gemini-cli",
        "pin": "764b195977f453bd8b625a3223a64b5d4f2e50f2",
        "paths": ["packages/core/src/core/prompts.ts"],
        "old_pin": "0f3555a4d241d7a8ef87e5732979b7cda3e9065d",
    },
    {
        "id": "GEMINI-16394",
        "repo": "gemini-cli",
        "pin": "16b35910e2b919b249199fdefc4adff629b12705",
        "paths": ["packages/core/src/skills/builtin/skill-creator/SKILL.md"],
        "old_pin": "8030404b08be0d62a825ee6e857a25de4d2cdb41",
    },
    {
        "id": "GEMINI-16232",
        "repo": "gemini-cli",
        "pin": "8bc3cfe29a6339c81eb5d777ec489def6a2e695c",
        "paths": [".gemini/skills/pr-creator/SKILL.md"],
        "old_pin": "41e627a7ee4ca48a8cfdf4f8498153b0ac91b619",
    },
]


def run(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def fetch(repo: Path, sha: str) -> bool:
    p = run(repo, ["cat-file", "-t", sha])
    if p.returncode == 0:
        return True
    p = run(repo, ["fetch", "--filter=blob:none", "origin", sha])
    if p.returncode == 0:
        return True
    print(f"  FETCH_FAIL {sha}: {p.stderr.strip()[:400]}")
    return False


def main() -> int:
    out = ROOT / "_work" / "inspect_pins.txt"
    lines: list[str] = []
    for case in CASES:
        repo = REPOS / case["repo"]
        pin = case["pin"]
        print(f"\n==== {case['id']} {case['repo']} {pin} ====", flush=True)
        lines.append(f"\n==== {case['id']} {case['repo']} {pin} ====")
        if not fetch(repo, pin):
            lines.append("FETCH_FAIL pin")
            continue
        extra = case.get("old_pin")
        if extra:
            fetch(repo, extra)
        p = run(repo, ["rev-parse", pin])
        full = p.stdout.strip()
        lines.append(f"full_sha {full}")
        p = run(repo, ["show", "--stat", "--format=fuller", "--no-patch", pin])
        lines.append(p.stdout[:4000])
        if p.stderr:
            lines.append("stderr: " + p.stderr[:500])
        p = run(repo, ["show", "--name-only", "--format=", pin])
        names = [n for n in p.stdout.splitlines() if n.strip()]
        lines.append("files_changed: " + ", ".join(names[:80]))
        hint = case.get("hint", "")
        if hint:
            lines.append(f"hint: {hint}")
            p = run(repo, ["grep", "-n", "-I", hint.split()[0], pin])
            # git grep pin -- pattern is better
            p = run(repo, ["grep", "-n", "-I", "-e", hint.split()[0], pin, "--"])
            lines.append("grep_head: " + (p.stdout[:1500] or p.stderr[:400]))
        for path in case.get("paths", []):
            p = run(repo, ["log", "-3", "--format=%H %s", pin, "--", path])
            lines.append(f"log {path}:\n{p.stdout or p.stderr}")
            p = run(repo, ["cat-file", "-e", f"{pin}:{path}"])
            lines.append(f"exists {path}@{pin}: rc={p.returncode}")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
