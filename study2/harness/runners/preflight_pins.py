#!/usr/bin/env python3
"""Verify pinned commits and harness paths exist in blobless clones. No evals."""
from __future__ import annotations

import subprocess
from pathlib import Path

REPOS = Path("_work/repos")

CHECKS = [
    ("OH-001", "software-agent-sdk", "1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2", [
        "tests/sdk/llm/test_llm_fncall_converter.py",
        "tests/integration/run_infer.py",
        "openhands-sdk/openhands/sdk/llm/mixins/fn_call_converter.py",
    ]),
    ("MSWE-001", "mini-swe-agent", "dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77", [
        "src/minisweagent/config/benchmarks/swebench.yaml",
        "src/minisweagent/run/benchmarks/swebench.py",
    ]),
    ("DEEP-01", "deepagents", "d53c8f4f481288a3aa04a5e62362beba6ed7e57a", [
        "libs/evals/tests/evals/test_memory.py",
        "libs/deepagents/deepagents/middleware/memory.py",
    ]),
    ("GOOSE-01", "goose", "12a346fec1bc1d31268b95440b7a1f38e5f3b4a9", [
        "crates/goose/src/prompts/system.md",
        "crates/goose/Cargo.toml",
    ]),
    ("GEMINI-01", "gemini-cli", "e03042657bc73b04901cf71a5b19ad125da93a54", [
        "package.json",
        "evals/gitRepo.eval.ts",
        "packages/core/src/core/prompts.ts",
    ]),
    ("GEMINI-03", "gemini-cli", "6b7dc4d822329ca70b3e67fac0f79ddd32ed176a", [
        "package.json",
        "evals/redundant_casts.eval.ts",
        "packages/core/src/prompts/snippets.ts",
    ]),
    ("CLINE-01", "cline", "6d93c8af2da94b27e53cfc10982cd258fcdba8fc", [
        "package.json",
        "sdk/packages/shared/src/prompt/system.ts",
    ]),
    ("CLINE-02", "cline", "7810a81efe6c6ddbbf39d40ae01a6120bc61c75d", [
        "package.json",
        "sdk/packages/shared/src/prompt/system.ts",
    ]),
    ("SMOL-01", "smolagents", "48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0", [
        "tests/test_agents.py",
        "src/smolagents/prompts/toolcalling_agent.yaml",
    ]),
    ("AIDER-05", "aider", "7be08c782c91b5ba5491f40eafde131689edf9a7", [
        "benchmark/benchmark.py",
        "benchmark/docker.sh",
        "aider/coders/editblock_prompts.py",
    ]),
    ("QWEN-01", "qwen-code", "230f4af276a9a27de5f846f1f67859e048e31e3a", [
        "package.json",
        "packages/core/src/memory/prompt.test.ts",
        "packages/core/src/memory/remember.test.ts",
    ]),
    ("VIBE-01", "mistral-vibe", "54b9a1745730f395cdfdd8685b43266d1bb72311", [
        "tests/test_system_prompt.py",
        "vibe/core/prompts/cli.md",
    ]),
    ("AIDERDESK-01", "aider-desk", "cd49ed0f3180862ca209b7c0ae3613c73465f227", [
        "resources/prompts/system-prompt.hbs",
        "packages/app/README.md",
    ]),
    ("GAIA-01", "gaia", "733822e282bc80d1b3567b2bc25d4928eba74461", [
        "hub/agents/email/python/gaia_agent_email/agent.py",
        "tests/fixtures/email/synthetic_inbox.mbox",
        "tests/fixtures/email/ground_truth.json",
    ]),
    ("GPTME-01", "gptme", "5bfb8440c36edbef1d4bfff08bc15d83caab599f", [
        "gptme/tools/complete.py",
        "gptme/eval/suites/subagent.py",
    ]),
    ("LETTA-01", "letta", "f0364bc08bce3cb2ad7bf1508654d8e0dfb59703", [
        "tests/integration_test_summarizer.py",
        "letta/prompts/summarizer_prompt.py",
    ]),
    ("PRAGENT-01", "pr-agent", "bea693bc8448eb3ce58509e4166ba080cdc9744e", [
        "tests/unittest/test_pr_questions_helpers.py",
        "pr_agent/settings/pr_questions_prompts.toml",
    ]),
    ("ZED-01", "zed", "ab017129d8646b09c29f1fa9ef3d07b318f68005", [
        "crates/assistant_tools/src/templates/edit_file_prompt.hbs",
        "crates/assistant_tools/src/edit_agent/evals.rs",
    ]),
    ("GEMINI-15728", "gemini-cli", "764b195977f453bd8b625a3223a64b5d4f2e50f2", [
        "packages/core/src/core/prompts.ts",
        "package.json",
    ]),
    ("GEMINI-16394", "gemini-cli", "16b35910e2b919b249199fdefc4adff629b12705", [
        "packages/core/src/skills/builtin/skill-creator/SKILL.md",
        "package.json",
    ]),
    ("GEMINI-16232", "gemini-cli", "8bc3cfe29a6339c81eb5d777ec489def6a2e695c", [
        ".gemini/skills/pr-creator/SKILL.md",
        "package.json",
    ]),
]


def git(repo: Path, *args: str) -> tuple[int, str]:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout + p.stderr).strip()


def main() -> None:
    print("case,pin_type,worktree,harness_missing")
    for case_id, repo_name, pin, paths in CHECKS:
        repo = REPOS / repo_name
        rc, out = git(repo, "cat-file", "-t", pin)
        pin_ok = rc == 0 and "commit" in out
        rc2, head = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
        rc3, wt = git(repo, "rev-parse", "--is-bare-repository")
        missing = []
        if pin_ok:
            for path in paths:
                rcp, _ = git(repo, "cat-file", "-e", f"{pin}:{path}")
                if rcp != 0:
                    missing.append(path)
        else:
            missing = ["PIN_NOT_PRESENT"] + paths
        print(f"{case_id}\tpin={'OK' if pin_ok else 'FAIL:'+out[:80]}\thead={head}\tmissing={';'.join(missing) or 'none'}")


if __name__ == "__main__":
    main()
