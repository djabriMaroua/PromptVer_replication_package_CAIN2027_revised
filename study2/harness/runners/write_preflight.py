#!/usr/bin/env python3
"""Write environment preflight CSV/MD from recorded checks. Does not call LLMs."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(".")
CSV_PATH = ROOT / "ENVIRONMENT_PREFLIGHT.csv"
MD_PATH = ROOT / "ENVIRONMENT_PREFLIGHT_REPORT.md"

# Observed 2026-09-14 on this machine. No scored runs. No chat completions.
ROWS = [
    dict(
        case_id="OH-001",
        required_model="ollama/qwen2.5-coder:7b",
        fidelity_category="HISTORICAL_EXACT",
        credential_status="LOCAL_OLLAMA_NOT_INSTALLED",
        repository_checkout_status="PIN_OBJECT_PRESENT:1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2; worktree_not_at_pin (blobless clone, HEAD=main)",
        dependency_status="MISSING: ollama, uv; python 3.12.10 present",
        harness_test_command_availability="PIN_PATHS_PRESENT: tests/sdk/llm/test_llm_fncall_converter.py; tests/integration/run_infer.py. COMMAND_NOT_RUN. RUNNER_MISSING: uv",
        blocker="ollama CLI and qwen2.5-coder:7b weights not installed; uv missing",
        readiness_status="BLOCKED_MODEL",
    ),
    dict(
        case_id="MSWE-001",
        required_model="anthropic/claude-sonnet-4-5-20250929",
        fidelity_category="HISTORICAL_EXACT",
        credential_status="ANTHROPIC_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77; worktree_not_at_pin",
        dependency_status="MISSING: docker, pip-on-PATH (python -m pip present); pytest not installed; FROZEN_INSTANCES.txt absent",
        harness_test_command_availability="PIN_PATHS_PRESENT: swebench.yaml and swebench runner. PACKAGE_COMMAND_NOT_RUN. FROZEN_INSTANCES.txt not in this package",
        blocker="ANTHROPIC_API_KEY unset; docker missing; FROZEN_INSTANCES.txt unwritten",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="DEEP-01",
        required_model="claude-sonnet-4-6",
        fidelity_category="PROJECT_DEFAULT",
        credential_status="ANTHROPIC_API_KEY_UNSET; availability request not sent. LANGSMITH_API_KEY_UNSET (optional if scorer requires it; not treated as primary)",
        repository_checkout_status="PIN_OBJECT_PRESENT:d53c8f4f481288a3aa04a5e62362beba6ed7e57a; worktree_not_at_pin",
        dependency_status="python 3.12.10; python -m pip present; pytest not installed; editable libs/deepagents+evals not installed",
        harness_test_command_availability="PIN_PATHS_PRESENT: libs/evals/tests/evals/test_memory.py. COMMAND_NOT_RUN",
        blocker="ANTHROPIC_API_KEY unset",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="GOOSE-01",
        required_model="openai/gpt-4o",
        fidelity_category="PROJECT_DEFAULT",
        credential_status="OPENAI_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:12a346fec1bc1d31268b95440b7a1f38e5f3b4a9; worktree_not_at_pin",
        dependency_status="MISSING: cargo, rustc",
        harness_test_command_availability="PIN_PATHS_PRESENT: crates/goose/src/prompts/system.md. cargo test / goose bench COMMAND_NOT_RUN. RUNNER_MISSING: cargo",
        blocker="OPENAI_API_KEY unset; cargo/rustc missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="GEMINI-01",
        required_model="gemini-3-flash-preview",
        fidelity_category="PROJECT_DEFAULT",
        credential_status="GEMINI_API_KEY_UNSET; GOOGLE_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:e03042657bc73b04901cf71a5b19ad125da93a54; worktree_not_at_pin",
        dependency_status="MISSING: node, npm, npx",
        harness_test_command_availability="PIN_PATHS_PRESENT: evals/gitRepo.eval.ts; package.json scripts test:always_passing_evals and test:all_evals exist at pin. COMMAND_NOT_RUN. RUNNER_MISSING: npm",
        blocker="GEMINI_API_KEY unset; node/npm missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="GEMINI-03",
        required_model="gemini-3-flash-preview",
        fidelity_category="PROJECT_DEFAULT",
        credential_status="GEMINI_API_KEY_UNSET; GOOGLE_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:6b7dc4d822329ca70b3e67fac0f79ddd32ed176a; worktree_not_at_pin",
        dependency_status="MISSING: node, npm, npx",
        harness_test_command_availability="PIN_PATHS_PRESENT: evals/redundant_casts.eval.ts; package.json script test:all_evals exists at pin. COMMAND_NOT_RUN. RUNNER_MISSING: npm",
        blocker="GEMINI_API_KEY unset; node/npm missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="CLINE-01",
        required_model="claude-sonnet-4-20250514",
        fidelity_category="PROJECT_DEFAULT",
        credential_status="ANTHROPIC_API_KEY_UNSET; CLINE_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:6d93c8af2da94b27e53cfc10982cd258fcdba8fc; worktree_not_at_pin",
        dependency_status="MISSING: bun, npm, node (TEST_PLAN allows bun install || npm install)",
        harness_test_command_availability="PIN_PATHS_PRESENT: evals/smoke-tests/scenarios/02-edit-file. COMMAND_NOT_RUN. RUNNER_MISSING: npm/bun",
        blocker="ANTHROPIC_API_KEY unset; bun and npm missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="CLINE-02",
        required_model="claude-sonnet-4-20250514",
        fidelity_category="PROJECT_DEFAULT",
        credential_status="ANTHROPIC_API_KEY_UNSET; CLINE_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:7810a81efe6c6ddbbf39d40ae01a6120bc61c75d; worktree_not_at_pin",
        dependency_status="MISSING: bun, npm, node",
        harness_test_command_availability="PIN_PATHS_PRESENT: evals/smoke-tests/scenarios/04-multi-file. COMMAND_NOT_RUN. RUNNER_MISSING: npm/bun",
        blocker="ANTHROPIC_API_KEY unset; bun and npm missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="SMOL-01",
        required_model="none_deterministic_render",
        fidelity_category="DETERMINISTIC_CONTRACT",
        credential_status="NOT_REQUIRED",
        repository_checkout_status="PIN_OBJECT_PRESENT:48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0; worktree_not_at_pin",
        dependency_status="python 3.12.10; python -m pip present; pytest NOT installed; smolagents editable install NOT done",
        harness_test_command_availability="PIN_PATHS_PRESENT: tests/test_agents.py. COMMAND_NOT_RUN",
        blocker="pytest and editable smolagents install not present in the current environment",
        readiness_status="BLOCKED_DEPENDENCY",
    ),
    dict(
        case_id="AIDER-05",
        required_model="claude-3-5-sonnet-20240620",
        fidelity_category="HISTORICAL_FAMILY",
        credential_status="ANTHROPIC_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:7be08c782c91b5ba5491f40eafde131689edf9a7; worktree_not_at_pin",
        dependency_status="MISSING: docker; polyglot-benchmark not cloned",
        harness_test_command_availability="PIN_PATHS_PRESENT: benchmark/benchmark.py; benchmark/docker.sh. COMMAND_NOT_RUN. RUNNER_MISSING: docker. polyglot-benchmark absent",
        blocker="ANTHROPIC_API_KEY unset; docker missing; polyglot-benchmark not cloned",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="QWEN-01",
        required_model="none_deterministic_render",
        fidelity_category="DETERMINISTIC_CONTRACT",
        credential_status="NOT_REQUIRED",
        repository_checkout_status="PIN_OBJECT_PRESENT:230f4af276a9a27de5f846f1f67859e048e31e3a; worktree_not_at_pin",
        dependency_status="MISSING: node, npm, npx",
        harness_test_command_availability="PIN_PATHS_PRESENT: packages/core/src/memory/prompt.test.ts; remember.test.ts. COMMAND_NOT_RUN. RUNNER_MISSING: npx/vitest",
        blocker="node/npm/npx missing; vitest cannot be invoked",
        readiness_status="BLOCKED_DEPENDENCY",
    ),
    dict(
        case_id="VIBE-01",
        required_model="none_deterministic_render",
        fidelity_category="DETERMINISTIC_CONTRACT",
        credential_status="NOT_REQUIRED (FINAL deterministic plan; MISTRAL_API_KEY unset and not required)",
        repository_checkout_status="PIN_OBJECT_PRESENT:54b9a1745730f395cdfdd8685b43266d1bb72311; worktree_not_at_pin",
        dependency_status="python 3.12.10; python -m pip present; pytest NOT installed; mistral-vibe editable install NOT done",
        harness_test_command_availability="PIN_PATHS_PRESENT: tests/test_system_prompt.py. COMMAND_NOT_RUN",
        blocker="pytest and editable mistral-vibe install not present",
        readiness_status="BLOCKED_DEPENDENCY",
    ),
    dict(
        case_id="AIDERDESK-01",
        required_model="anthropic/claude-sonnet-4-6",
        fidelity_category="HISTORICAL_FAMILY",
        credential_status="ANTHROPIC_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:cd49ed0f3180862ca209b7c0ae3613c73465f227; worktree_not_at_pin",
        dependency_status="MISSING: aiderdesk CLI; Electron/server not running",
        harness_test_command_availability="PIN_PATHS_PRESENT: resources/prompts/*.hbs. aiderdesk binary NOT on PATH. COMMAND_NOT_RUN",
        blocker="ANTHROPIC_API_KEY unset; aiderdesk CLI not installed",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="GAIA-01",
        required_model="Gemma-4-E4B-it-GGUF",
        fidelity_category="HISTORICAL_EXACT",
        credential_status="LOCAL_GEMMA_GGUF_LEMONADE_NOT_FOUND",
        repository_checkout_status="PIN_OBJECT_PRESENT:733822e282bc80d1b3567b2bc25d4928eba74461; worktree_not_at_pin",
        dependency_status="MISSING: gaia CLI, lemonade, Gemma-4-E4B-it-GGUF weights",
        harness_test_command_availability="NAMED_FIXTURES_MISSING_AT_PIN: tests/fixtures/email/synthetic_inbox.mbox; tests/fixtures/email/ground_truth.json. Other email fixtures exist (_stub_inbox.mbox, several *_ground_truth.json). COMMAND_NOT_RUN",
        blocker="Gemma-4-E4B-it-GGUF / Lemonade / gaia CLI not found; named mbox/ground_truth paths absent at pin",
        readiness_status="BLOCKED_MODEL",
    ),
    dict(
        case_id="GPTME-01",
        required_model="anthropic/claude-sonnet-4-6",
        fidelity_category="PROJECT_DEFAULT",
        credential_status="ANTHROPIC_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:5bfb8440c36edbef1d4bfff08bc15d83caab599f; worktree_not_at_pin",
        dependency_status="python 3.12.10; python -m pip present; gptme editable install NOT done; gptme-eval not on PATH",
        harness_test_command_availability="DOCUMENTED_TASK_ABSENT_AT_PIN: gptme-eval subagent-complete-roundtrip and gptme/eval/suites/subagent.py not present at 5bfb8440. Suites at pin: basic, browser, init_projects",
        blocker="ANTHROPIC_API_KEY unset; documented eval task not in pinned tree",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="LETTA-01",
        required_model="openai/gpt-5-mini",
        fidelity_category="PROJECT_DEFAULT",
        credential_status="OPENAI_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:f0364bc08bce3cb2ad7bf1508654d8e0dfb59703; worktree_not_at_pin",
        dependency_status="python 3.12.10; python -m pip present; pytest not installed; letta editable install NOT done",
        harness_test_command_availability="PIN_PATHS_PRESENT: tests/integration_test_summarizer.py; tests/configs/llm_model_configs/openai-gpt-5-mini.json (not letta/configs/). COMMAND_NOT_RUN",
        blocker="OPENAI_API_KEY unset",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="PRAGENT-01",
        required_model="none_deterministic_render",
        fidelity_category="DETERMINISTIC_CONTRACT",
        credential_status="NOT_REQUIRED (FINAL deterministic plan; OPENAI_API_KEY unset and not required for render)",
        repository_checkout_status="PIN_OBJECT_PRESENT:bea693bc8448eb3ce58509e4166ba080cdc9744e; worktree_not_at_pin",
        dependency_status="python 3.12.10; python -m pip present; pytest NOT installed; pr-agent editable install NOT done",
        harness_test_command_availability="PIN_PATHS_PRESENT: tests/unittest/test_pr_questions_helpers.py. COMMAND_NOT_RUN",
        blocker="pytest and editable pr-agent install not present",
        readiness_status="BLOCKED_DEPENDENCY",
    ),
    dict(
        case_id="ZED-01",
        required_model="google/gemini-2.5-pro",
        fidelity_category="HISTORICAL_EXACT",
        credential_status="GEMINI_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:ab017129d8646b09c29f1fa9ef3d07b318f68005; worktree_not_at_pin",
        dependency_status="MISSING: cargo, rustc",
        harness_test_command_availability="PIN_PATHS_PRESENT: crates/assistant_tools/src/templates/edit_file_prompt.hbs; evals.rs. COMMAND_NOT_RUN. RUNNER_MISSING: cargo",
        blocker="GEMINI_API_KEY unset; cargo/rustc missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="GEMINI-15728",
        required_model="gemini-2.5-pro",
        fidelity_category="PROJECT_NATIVE_REPLICATION",
        credential_status="GEMINI_API_KEY_UNSET; GOOGLE_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:764b195977f453bd8b625a3223a64b5d4f2e50f2 (PR #15728 merge); worktree_not_at_pin",
        dependency_status="MISSING: node, npm; Gemini CLI not installed in this environment",
        harness_test_command_availability="PIN_PATHS_PRESENT: packages/core/src/core/prompts.ts. No scored CLI runner in this package. COMMAND_NOT_RUN",
        blocker="GEMINI_API_KEY unset; node/npm/Gemini CLI missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="GEMINI-16394",
        required_model="gemini-2.5-pro",
        fidelity_category="PROJECT_NATIVE_REPLICATION",
        credential_status="GEMINI_API_KEY_UNSET; GOOGLE_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:16b35910e2b919b249199fdefc4adff629b12705 (PR #16394 merge); worktree_not_at_pin",
        dependency_status="MISSING: node, npm; Gemini CLI not installed",
        harness_test_command_availability="PIN_PATHS_PRESENT: packages/core/src/skills/builtin/skill-creator/SKILL.md. OLD_ABSENT recorded. No scored CLI runner in this package. COMMAND_NOT_RUN",
        blocker="GEMINI_API_KEY unset; node/npm/Gemini CLI missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
    dict(
        case_id="GEMINI-16232",
        required_model="gemini-2.5-pro",
        fidelity_category="PROJECT_NATIVE_REPLICATION",
        credential_status="GEMINI_API_KEY_UNSET; GOOGLE_API_KEY_UNSET; availability request not sent",
        repository_checkout_status="PIN_OBJECT_PRESENT:8bc3cfe29a6339c81eb5d777ec489def6a2e695c (PR #16232 merge); worktree_not_at_pin",
        dependency_status="MISSING: node, npm; Gemini CLI not installed",
        harness_test_command_availability="PIN_PATHS_PRESENT: .gemini/skills/pr-creator/SKILL.md. OLD_ABSENT recorded. Frozen local PR-generation fixture NOT in this package. COMMAND_NOT_RUN",
        blocker="GEMINI_API_KEY unset; frozen local PR fixture absent; node/npm missing",
        readiness_status="BLOCKED_CREDENTIAL",
    ),
]

FIELDS = [
    "case_id",
    "required_model",
    "fidelity_category",
    "credential_status",
    "repository_checkout_status",
    "dependency_status",
    "harness_test_command_availability",
    "blocker",
    "readiness_status",
]


def main() -> None:
    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(ROWS)

    counts: dict[str, int] = {}
    for row in ROWS:
        counts[row["readiness_status"]] = counts.get(row["readiness_status"], 0) + 1

    cred_primary = sum(1 for r in ROWS if r["readiness_status"] == "BLOCKED_CREDENTIAL")
    model_primary = sum(1 for r in ROWS if r["readiness_status"] == "BLOCKED_MODEL")
    dep_primary = sum(1 for r in ROWS if r["readiness_status"] == "BLOCKED_DEPENDENCY")
    harness_primary = sum(1 for r in ROWS if r["readiness_status"] == "BLOCKED_HARNESS")
    also_dep = sum(
        1
        for r in ROWS
        if r["readiness_status"] != "BLOCKED_DEPENDENCY"
        and (
            "MISSING:" in r["dependency_status"]
            or "NOT installed" in r["dependency_status"]
            or "not installed" in r["dependency_status"]
        )
    )
    also_harness = sum(
        1
        for r in ROWS
        if "MISSING" in r["harness_test_command_availability"]
        or "ABSENT" in r["harness_test_command_availability"]
        or "absent" in r["harness_test_command_availability"]
        or "not in this package" in r["harness_test_command_availability"]
        or "DOCUMENTED_TASK_ABSENT" in r["harness_test_command_availability"]
        or "NAMED_FIXTURES_MISSING" in r["harness_test_command_availability"]
    )

    lines = [
        "# ENVIRONMENT_PREFLIGHT_REPORT",
        "",
        "Date: 2026-09-14",
        "Machine probe: Windows, Python 3.12.10, git 2.55.0.",
        "",
        "No scored OLD/NEW experiment was run. No chat/completion request was sent.",
        "Oracle thresholds, prompt artifacts, SHA256 records, task sets, and case membership were not modified.",
        "No model was silently substituted.",
        "",
        "## Headline counts",
        "",
        f"- **READY_EXACT:** {counts.get('READY_EXACT', 0)}",
        f"- **READY_NATIVE_FAMILY:** {counts.get('READY_NATIVE_FAMILY', 0)}",
        f"- **Primary status BLOCKED_CREDENTIAL:** {cred_primary}",
        f"- **Primary status BLOCKED_MODEL (unavailable historical/local model):** {model_primary}",
        f"- **Primary status BLOCKED_DEPENDENCY:** {dep_primary}",
        f"- **Primary status BLOCKED_HARNESS:** {harness_primary}",
        f"- **Primary status BLOCKED_OTHER:** {counts.get('BLOCKED_OTHER', 0)}",
        "",
        "Requested rollups:",
        "",
        f"- number READY_EXACT: **{counts.get('READY_EXACT', 0)}**",
        f"- number READY_NATIVE_FAMILY: **{counts.get('READY_NATIVE_FAMILY', 0)}**",
        f"- number blocked by credentials (primary label BLOCKED_CREDENTIAL): **{cred_primary}**",
        f"- number blocked by unavailable historical model (primary label BLOCKED_MODEL): **{model_primary}**",
        f"- number blocked by dependency/harness (primary BLOCKED_DEPENDENCY + BLOCKED_HARNESS): **{dep_primary + harness_primary}**",
        "",
        "Overlay (not a second primary label):",
        f"- additional cases whose primary label is not BLOCKED_DEPENDENCY but that also have missing software: **{also_dep}**",
        f"- cases whose documented harness/fixture is incomplete or whose runner binary is missing: **{also_harness}**",
        "",
        "## Method",
        "",
        "- Repository pins: `git cat-file -t <pin>` in `_work/repos/*` blobless clones. All 21 pins resolved as commits.",
        "- Working trees were **not** checked out at the pin (`git clone --filter=blob:none --no-checkout`). HEAD is `main`/`master`.",
        "- Tools: PowerShell `Get-Command` plus version probes. `python -m pip` works; `pip` is not on PATH.",
        "- Credentials: process/user/machine environment and workspace `.env*` were checked **by variable name only**. All of OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY, GOOGLE_API_KEY, CLINE_API_KEY, LANGSMITH_API_KEY, MISTRAL_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY are unset. Therefore **no provider list-models HTTP call was sent**.",
        "- Local models: ollama CLI/weights, Lemonade, gaia CLI, and Gemma GGUF paths were not found.",
        "- Harness: named paths were tested with `git cat-file -e <pin>:<path>`. Evaluation commands were **not executed**.",
        "- Classification priority when several issues apply: credential > model > dependency > harness > other.",
        "- READY_EXACT would require the HISTORICAL_EXACT (or deterministic) executor to be usable now. READY_NATIVE_FAMILY would require the named PROJECT_DEFAULT / HISTORICAL_FAMILY / PROJECT_NATIVE_REPLICATION model to be usable now. Neither occurred.",
        "",
        "## Machine snapshot",
        "",
        "| Item | Result |",
        "| --- | --- |",
        "| python | 3.12.10 present |",
        "| python -m pip | 26.1.2 present |",
        "| pytest / PyYAML / Jinja2 | not installed |",
        "| node / npm / npx / bun | missing |",
        "| cargo / rustc / go | missing |",
        "| docker | missing |",
        "| ollama | missing |",
        "| uv | missing |",
        "| lemonade / gaia / aiderdesk | missing |",
        "| API keys listed above | unset |",
        "",
        "## Per-case table",
        "",
        "| Case | Required model | Fidelity | Credential | Checkout | Deps | Harness | Blocker | Status |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in ROWS:
        lines.append(
            "| {case_id} | `{required_model}` | {fidelity_category} | {credential_status} | pin fetched | see CSV | see CSV | {blocker} | **{readiness_status}** |".format(
                **r
            )
        )

    lines += [
        "",
        "Full checkout/dependency/harness strings are in `ENVIRONMENT_PREFLIGHT.csv`.",
        "",
        "## Case notes that do not change the protocol",
        "",
        "- **GPTME-01:** at pin `5bfb8440` the documented task `subagent-complete-roundtrip` / file `gptme/eval/suites/subagent.py` is not in the tree. Eval suites present: `basic`, `browser`, `init_projects`. Primary label remains BLOCKED_CREDENTIAL because the Anthropic key is unset; harness is additionally incomplete.",
        "- **GAIA-01:** named `synthetic_inbox.mbox` and `ground_truth.json` are absent at the runtime pin. Other email fixtures exist. Primary label BLOCKED_MODEL for missing Gemma-4-E4B-it-GGUF.",
        "- **MSWE-001:** `execution_plan/MSWE-001/FROZEN_INSTANCES.txt` is still not in this package.",
        "- **GEMINI-16232:** frozen local PR-generation fixture is still not in this package.",
        "- **LETTA-01:** `openai-gpt-5-mini.json` is at `tests/configs/llm_model_configs/openai-gpt-5-mini.json` at the pin, not `letta/configs/`.",
        "- Historical API model IDs (`claude-sonnet-4-5-20250929`, `gemini-2.5-pro`, `gpt-4o`, `gpt-5-mini`, etc.) were **not** confirmed against provider catalogs because keys are unset. They are not labeled BLOCKED_MODEL.",
        "",
        "## What was not done",
        "",
        "- No OLD/NEW scored unit.",
        "- No `pip install`, `npm install`, `cargo build`, or model pull.",
        "- No substitution of Groq/OpenAI/modern fallbacks.",
        "- Prompt artifacts and SHA256 records were left untouched.",
        "",
    ]
    MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {CSV_PATH}")
    print(f"Wrote {MD_PATH}")
    print("READY_EXACT", counts.get("READY_EXACT", 0))
    print("READY_NATIVE_FAMILY", counts.get("READY_NATIVE_FAMILY", 0))
    print("BLOCKED_CREDENTIAL", cred_primary)
    print("BLOCKED_MODEL", model_primary)
    print("BLOCKED_DEPENDENCY", dep_primary)
    print("BLOCKED_HARNESS", harness_primary)


if __name__ == "__main__":
    main()
