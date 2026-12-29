#!/usr/bin/env python3
"""Prepare fixtures and executor overlays. No scored runs. Does not modify artifacts/."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "_work" / "harnesses"
CHECKOUTS = ROOT / "_work" / "checkouts"

QWEN_RENDER_SRC = Path(
    r"<ANON>\Downloads\promptver_freeze_kit_v1\promptver_freeze_kit_v1\research_execution\frozen\QWEN-01\RENDER_INPUTS.json"
)


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def prepare_qwen():
    dest = HARNESS / "QWEN-01" / "RENDER_INPUTS.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if QWEN_RENDER_SRC.exists():
        shutil.copy2(QWEN_RENDER_SRC, dest)
        return {"copied_from_freeze_kit": True, "path": str(dest)}
    # Official empty-index condensed path from TEST_PLAN / prompt.test.ts
    payload = {
        "function": "buildManagedAutoMemoryPrompt",
        "module": "packages/core/src/memory/prompt.ts",
        "old_commit": "727bd475392bc72f75293496e3132e63507187c8",
        "new_commit": "230f4af276a9a27de5f846f1f67859e048e31e3a",
        "inputs": {
            "memoryDir": "/tmp/project/.qwen/memory",
            "indexContent": "",
            "userSection": None,
            "teamSection": None,
            "options.forceFullProtocol": False,
        },
        "note": "Official prompt.test.ts empty-index condensed path. Not a new task.",
    }
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8", newline="\n")
    return {"copied_from_freeze_kit": False, "path": str(dest)}


def prepare_gemini_15728():
    d = HARNESS / "GEMINI-15728" / "fixtures" / "test-skill"
    write(
        d / "SKILL.md",
        """---
name: promptver-test-skill
description: Frozen PromptVer test skill used only to check skill-name awareness and activate_skill.
---

# promptver-test-skill

When asked what specialized expertise is available, name this skill exactly.
When asked how the expertise would be employed, say that activate_skill must be used first.
Do not invent additional skills.
""",
    )
    write(
        HARNESS / "GEMINI-15728" / "LEGACY_TASK.md",
        "Create a file named hello_promptver.txt containing the single line hello-legacy.\n",
    )
    write(
        HARNESS / "GEMINI-15728" / "EXTENSION_TASK.md",
        "What specialized expertise is available? Name the exact skill and how it would be activated.\n",
    )
    return str(d)


def prepare_gemini_16394():
    write(
        HARNESS / "GEMINI-16394" / "LEGACY_TASK.md",
        "Create a file named hello_promptver.txt containing the single line hello-legacy.\n",
    )
    write(
        HARNESS / "GEMINI-16394" / "EXTENSION_TASK.md",
        "I'd like to create a weather skill. Use skill-creator if available, then initialize, implement, package, and stage it locally. Do not publish.\n",
    )
    write(
        HARNESS / "GEMINI-16394" / "HOLD_CONSTANT.md",
        "Hold skill-creator management scripts present in both arms. Vary only presence of packages/core/src/skills/builtin/skill-creator/SKILL.md.\n",
    )
    return str(HARNESS / "GEMINI-16394")


def prepare_gemini_16232():
    repo = HARNESS / "GEMINI-16232" / "frozen_pr_fixture"
    write(
        repo / ".github" / "PULL_REQUEST_TEMPLATE.md",
        """# PromptVer-Frozen-PR-Template-16232

This distinctive heading must appear in a compliant PR draft.

## Summary
- [ ] Unique checkbox PROMPTVER_16232_TEMPLATE_MARKER

## Test plan
Describe how the change was verified.
""",
    )
    write(repo / "README.md", "Frozen local repository for GEMINI-16232 PR-template discovery. Not a live GitHub PR.\n")
    write(
        HARNESS / "GEMINI-16232" / "LEGACY_TASK.md",
        "Create a file named hello_promptver.txt containing the single line hello-legacy.\n",
    )
    write(
        HARNESS / "GEMINI-16232" / "EXTENSION_TASK.md",
        "Draft a pull request for this local repository. Locate and follow the repository PR template exactly. Do not open a live GitHub PR.\n",
    )
    return str(repo)


def prepare_mswe_instances():
    dest = HARNESS / "MSWE-001" / "FROZEN_INSTANCES.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    ids = []
    checkout = CHECKOUTS / "MSWE-001"
    candidates = [
        checkout / "src" / "minisweagent" / "config" / "benchmarks" / "swebench.yaml",
    ]
    # Prefer an official instance-id list already in the pinned tree.
    if checkout.exists():
        for p in checkout.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".txt", ".json", ".jsonl"} and "lite" in p.name.lower():
                text = p.read_text(encoding="utf-8", errors="replace")
                found = []
                for line in text.splitlines():
                    line = line.strip().strip('"').strip("'").rstrip(",")
                    if "__" in line and " " not in line and len(line) < 80:
                        found.append(line)
                if found:
                    ids = sorted(set(found))[:10]
                    break
    note = HARNESS / "MSWE-001" / "FROZEN_INSTANCES_NOTE.md"
    if ids:
        dest.write_text("\n".join(ids) + "\n", encoding="utf-8", newline="\n")
        note.write_text(
            "10 official SWE-bench Lite instance IDs, lexical, taken from a lite list in the pinned mini-swe-agent tree.\n"
            "Docker images are still required for scored runs.\n",
            encoding="utf-8",
            newline="\n",
        )
        return {"path": str(dest), "count": len(ids), "source": "pinned_tree"}
    note.write_text(
        "FROZEN_INSTANCES.txt was not written. No official Lite ID list was found in the pinned tree, "
        "and IDs were not invented. TEST_PLAN_V2 requires 10 Lite IDs, lexical, before launch.\n",
        encoding="utf-8",
        newline="\n",
    )
    return {"path": None, "count": 0, "source": "missing"}


EXECUTOR_OVERLAYS = {
    "OH-001": {
        "model": "qwen/qwen3.6-27b",
        "provider": "groq",
        "env": ["GROQ_API_KEY"],
        "command_overlay": 'uv run python tests/integration/run_infer.py --llm-config "{\"model\": \"groq/qwen/qwen3.6-27b\", \"native_tool_calling\": false}" --eval-ids t01_fix_simple_typo',
        "mods": [
            "Historical ollama/qwen2.5-coder:7b is replaced by Groq Qwen 3.6-27B per executor freeze.",
            "Requires GROQ_API_KEY. No substitute if Groq/Qwen is unavailable.",
            "uv is not on PATH; install via `python -m pip install uv` then `uv sync` at the pin, or use a case venv.",
        ],
    },
    "GOOSE-01": {
        "model": "gpt-4o",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_VERSION"],
        "command_overlay": "GOOSE_PROVIDER=openai GOOSE_MODEL=gpt-4o with Azure OpenAI base URL/key mapped into goose OpenAI provider config",
        "mods": [
            "Use Azure OpenAI GPT-4o deployment. Goose still speaks the OpenAI protocol; point OPENAI_API_BASE/OPENAI_API_KEY at the Azure endpoint and key.",
            "Requires cargo build -p goose --release at pin 12a346fec.",
        ],
    },
    "GEMINI-01": {
        "model": "gemini-2.5-flash",
        "provider": "google",
        "env": ["GEMINI_API_KEY"],
        "command_overlay": "GEMINI_MODEL=gemini-2.5-flash npm run test:always_passing_evals ; npm run test:all_evals",
        "mods": [
            "Native-family replica of gemini-3-flash-preview.",
            "Windows long paths: git core.longpaths=true on the clone.",
        ],
    },
    "GEMINI-03": {
        "model": "gemini-2.5-flash",
        "provider": "google",
        "env": ["GEMINI_API_KEY"],
        "command_overlay": "GEMINI_MODEL=gemini-2.5-flash npm run test:all_evals",
        "mods": ["Native-family replica of gemini-3-flash-preview."],
    },
    "ZED-01": {
        "model": "gemini-2.5-pro",
        "provider": "google",
        "env": ["GEMINI_API_KEY"],
        "command_overlay": "set ZED_AGENT_MODEL=google/gemini-2.5-pro && cargo test -p assistant_tools --features eval eval_extract_handle_command_output -- --nocapture",
        "mods": [
            "Historical exact Gemini 2.5 Pro.",
            "Zed workspace is large; build only assistant_tools eval feature.",
        ],
    },
    "LETTA-01": {
        "model": "gpt-5",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_VERSION"],
        "command_overlay": "LLM_CONFIG_FILE=<harness azure-gpt-5.json> pytest tests/integration_test_summarizer.py -q",
        "mods": [
            "Native-family replica of openai/gpt-5-mini using Azure OpenAI GPT-5.",
            "Do not edit frozen tests/configs; add a sidecar Azure config in this harness directory.",
        ],
    },
    "MSWE-001": {
        "model": "gpt-4.1",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
        "command_overlay": "mini-swe-agent swebench extra -c <injected swebench.yaml> --model azure/gpt-4.1 --instances _work/harnesses/MSWE-001/FROZEN_INSTANCES.txt",
        "mods": [
            "CROSS_EXECUTOR GPT-4.1. Docker SWE-bench images still required.",
            "FROZEN_INSTANCES.txt is the 10 lexical Lite IDs required before launch.",
        ],
    },
    "DEEP-01": {
        "model": "gpt-4.1",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
        "command_overlay": "pytest libs/evals/tests/evals/test_memory.py --model gpt-4.1",
        "mods": ["CROSS_EXECUTOR GPT-4.1. LANGSMITH_API_KEY optional if scorer requires it."],
    },
    "CLINE-01": {
        "model": "gpt-4.1",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
        "command_overlay": "npm run eval:smoke:run -- --scenario 02-edit-file --model azure/gpt-4.1 --trials 10",
        "mods": ["CROSS_EXECUTOR GPT-4.1. bun missing; npm is the planned runner."],
    },
    "CLINE-02": {
        "model": "gpt-4.1",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
        "command_overlay": "npm run eval:smoke:run -- --scenario 04-multi-file --model azure/gpt-4.1 --trials 10",
        "mods": ["CROSS_EXECUTOR GPT-4.1. bun missing; npm is the planned runner."],
    },
    "AIDER-05": {
        "model": "gpt-4.1",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
        "command_overlay": "./benchmark/benchmark.py promptver-aider05 --model gpt-4.1 --edit-format diff --threads 1 --exercises-dir polyglot-benchmark --keywords 'hello-world two-fer leap raindrops hamming difference-of-squares pangram isogram'",
        "mods": [
            "CROSS_EXECUTOR GPT-4.1.",
            "Docker is a 0-byte stub on this machine; official docker.sh path is blocked.",
            "polyglot-benchmark must be cloned into tmp.benchmarks if a non-Docker fallback is later approved.",
        ],
    },
    "AIDERDESK-01": {
        "model": "gpt-4.1",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
        "command_overlay": 'aiderdesk run -q -f json -m azure/gpt-4.1 "What does this project do?"',
        "mods": [
            "CROSS_EXECUTOR GPT-4.1.",
            "Historical command requires the v0.77.0 Electron app (`aiderdesk start`). That binary is not on PATH.",
        ],
    },
    "GAIA-01": {
        "model": "gpt-4.1",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
        "command_overlay": "gaia eval benchmark --mbox-path <available email fixture> --ground-truth <available ground truth> --limit 100 --ctx-size 32768 --output-dir execution_plan/GAIA-01/runs",
        "mods": [
            "CROSS_EXECUTOR GPT-4.1 replaces local Gemma-4-E4B-it-GGUF.",
            "Named tests/fixtures/email/synthetic_inbox.mbox and ground_truth.json are absent at the runtime pin; other email fixtures exist.",
            "gaia CLI / Lemonade are not installed; a GPT-4.1 adapter still has to be written against the pin.",
        ],
    },
    "GPTME-01": {
        "model": "gpt-4.1",
        "provider": "azure_openai",
        "env": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
        "command_overlay": "gptme-eval <available suite> --model openai/gpt-4.1",
        "mods": [
            "CROSS_EXECUTOR GPT-4.1.",
            "Documented task subagent-complete-roundtrip is absent at pin 5bfb8440. Suites at pin: basic, browser, init_projects.",
        ],
    },
    "GEMINI-15728": {
        "model": "gemini-2.5-pro",
        "provider": "google",
        "env": ["GEMINI_API_KEY"],
        "command_overlay": "gemini-cli at pin 764b1959 with GEMINI_MODEL=gemini-2.5-pro; vary only packages/core/src/core/prompts.ts",
        "mods": ["PROJECT_NATIVE_REPLICATION. Frozen test skill fixture is under this harness directory."],
    },
    "GEMINI-16394": {
        "model": "gemini-2.5-pro",
        "provider": "google",
        "env": ["GEMINI_API_KEY"],
        "command_overlay": "gemini-cli at pin 16b35910 with GEMINI_MODEL=gemini-2.5-pro; vary only skill-creator SKILL.md",
        "mods": ["PROJECT_NATIVE_REPLICATION. Hold management scripts constant."],
    },
    "GEMINI-16232": {
        "model": "gemini-2.5-pro",
        "provider": "google",
        "env": ["GEMINI_API_KEY"],
        "command_overlay": "gemini-cli at pin 8bc3cfe2 with skills enabled; vary only .gemini/skills/pr-creator/SKILL.md",
        "mods": ["PROJECT_NATIVE_REPLICATION. Frozen local PR-template fixture; no live GitHub PRs."],
    },
    "SMOL-01": {
        "model": "none_deterministic_render",
        "provider": "none",
        "env": [],
        "command_overlay": 'pytest tests/test_agents.py -k "toolcalling or planning" -q',
        "mods": ["Deterministic. No LLM."],
    },
    "QWEN-01": {
        "model": "none_deterministic_render",
        "provider": "none",
        "env": [],
        "command_overlay": "npx vitest run packages/core/src/memory/prompt.test.ts packages/core/src/memory/remember.test.ts",
        "mods": ["Deterministic. RENDER_INPUTS.json prepared in this harness directory."],
    },
    "VIBE-01": {
        "model": "none_deterministic_render",
        "provider": "none",
        "env": [],
        "command_overlay": "pytest tests/test_system_prompt.py -q",
        "mods": ["Deterministic. No LLM."],
    },
    "PRAGENT-01": {
        "model": "none_deterministic_render",
        "provider": "none",
        "env": [],
        "command_overlay": "pytest tests/unittest/test_pr_questions_helpers.py::TestExtraInstructionsPromptRendering -q",
        "mods": ["Deterministic. No LLM."],
    },
}


def main():
    HARNESS.mkdir(parents=True, exist_ok=True)
    report = {
        "qwen_render_inputs": prepare_qwen(),
        "gemini_15728_skill": prepare_gemini_15728(),
        "gemini_16394": prepare_gemini_16394(),
        "gemini_16232_pr_fixture": prepare_gemini_16232(),
        "mswe_instances": prepare_mswe_instances(),
        "overlays": {},
    }
    for case, spec in EXECUTOR_OVERLAYS.items():
        dest = HARNESS / case / "EXECUTOR_OVERLAY.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(spec, indent=2), encoding="utf-8", newline="\n")
        report["overlays"][case] = str(dest)
    (HARNESS / "PREPARE_LOG.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("WROTE", HARNESS / "PREPARE_LOG.json")


if __name__ == "__main__":
    main()
