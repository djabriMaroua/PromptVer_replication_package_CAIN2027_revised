#!/usr/bin/env python3
"""Extract exact OLD/NEW prompt artifacts from pinned public git history.

Does not rewrite, normalize, or approximate bytes. Does not call any LLM.
"""
from __future__ import annotations

import csv
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS = ROOT / "_work" / "repos"
ART = ROOT / "artifacts"
MANIFEST = ROOT / "ARTIFACT_MANIFEST.csv"

# Each case: unique source file(s) named by the frozen protocol, recovered at
# NEW=pin (the prompt-changing commit) and OLD=first parent, unless overridden.
CASES = [
    {
        "id": "OH-001",
        "repository": "OpenHands/software-agent-sdk",
        "repo": "software-agent-sdk",
        "source": "pin 1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2 (suffix template change)",
        "runtime": "1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2",
        "new": "1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2",
        "paths": ["openhands-sdk/openhands/sdk/llm/mixins/fn_call_converter.py"],
        "method": "git show NEW:path and git show NEW^1:path; uniquely identified suffix template is system_message_suffix_TEMPLATE in fn_call_converter.py",
    },
    {
        "id": "MSWE-001",
        "repository": "SWE-agent/mini-swe-agent",
        "repo": "mini-swe-agent",
        "source": "PR #746 / pin dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77",
        "runtime": "dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77",
        "new": "dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77",
        "paths": ["src/minisweagent/config/benchmarks/swebench.yaml"],
        "method": "git show NEW:path and git show NEW^1:path; pin is the unique #746 instance_template change",
    },
    {
        "id": "DEEP-01",
        "repository": "langchain-ai/deepagents",
        "repo": "deepagents",
        "source": "PR #2461 / pin d53c8f4f481288a3aa04a5e62362beba6ed7e57a",
        "runtime": "d53c8f4f481288a3aa04a5e62362beba6ed7e57a",
        "new": "d53c8f4f481288a3aa04a5e62362beba6ed7e57a",
        "paths": ["libs/deepagents/deepagents/middleware/memory.py"],
        "method": "git show NEW:path and git show NEW^1:path; MEMORY_SYSTEM_PROMPT lives only in memory.py; other whitespace-only prompt files in the same commit were not extracted",
    },
    {
        "id": "GOOSE-01",
        "repository": "aaif-goose/goose",
        "repo": "goose",
        "source": "PR #6991 / pin 12a346fec1bc1d31268b95440b7a1f38e5f3b4a9",
        "runtime": "12a346fec1bc1d31268b95440b7a1f38e5f3b4a9",
        "new": "12a346fec1bc1d31268b95440b7a1f38e5f3b4a9",
        "paths": ["crates/goose/src/prompts/system.md"],
        "method": "git show NEW:path and git show NEW^1:path; protocol names system.md only",
    },
    {
        "id": "GEMINI-01",
        "repository": "google-gemini/gemini-cli",
        "repo": "gemini-cli",
        "source": "PR #16902 / pin e03042657bc73b04901cf71a5b19ad125da93a54",
        "runtime": "e03042657bc73b04901cf71a5b19ad125da93a54",
        "new": "e03042657bc73b04901cf71a5b19ad125da93a54",
        "paths": ["packages/core/src/core/prompts.ts"],
        "method": "git show NEW:path and git show NEW^1:path; Git Repository sentence is in prompts.ts at the pin",
    },
    {
        "id": "GEMINI-03",
        "repository": "google-gemini/gemini-cli",
        "repo": "gemini-cli",
        "source": "PR #23611 / pin 6b7dc4d822329ca70b3e67fac0f79ddd32ed176a",
        "runtime": "6b7dc4d822329ca70b3e67fac0f79ddd32ed176a",
        "new": "6b7dc4d822329ca70b3e67fac0f79ddd32ed176a",
        "paths": ["packages/core/src/prompts/snippets.ts"],
        "method": "git show NEW:path and git show NEW^1:path; Engineering Standards bullet is in snippets.ts",
    },
    {
        "id": "CLINE-01",
        "repository": "cline/cline",
        "repo": "cline",
        "source": "PR #10734 / pin 6d93c8af2da94b27e53cfc10982cd258fcdba8fc",
        "runtime": "6d93c8af2da94b27e53cfc10982cd258fcdba8fc",
        "new": "6d93c8af2da94b27e53cfc10982cd258fcdba8fc",
        "paths": ["sdk/packages/shared/src/prompt/system.ts"],
        "method": "git show NEW:path and git show NEW^1:path; YOLO_CLINE_SYSTEM_PROMPT is declared in system.ts; tool definitions.ts from the same commit was not extracted",
    },
    {
        "id": "CLINE-02",
        "repository": "cline/cline",
        "repo": "cline",
        "source": "PR #11514 / pin 7810a81efe6c6ddbbf39d40ae01a6120bc61c75d",
        "runtime": "7810a81efe6c6ddbbf39d40ae01a6120bc61c75d",
        "new": "7810a81efe6c6ddbbf39d40ae01a6120bc61c75d",
        "paths": ["sdk/packages/shared/src/prompt/system.ts"],
        "method": "git show NEW:path and git show NEW^1:path; DEFAULT system prompt is declared in system.ts; tool definitions.ts from the same commit was not extracted",
    },
    {
        "id": "SMOL-01",
        "repository": "huggingface/smolagents",
        "repo": "smolagents",
        "source": "PR #1636 / pin 48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0",
        "runtime": "48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0",
        "new": "48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0",
        "paths": ["src/smolagents/prompts/toolcalling_agent.yaml"],
        "method": "git show NEW:path and git show NEW^1:path; pin changes only toolcalling_agent.yaml",
    },
    {
        "id": "AIDER-05",
        "repository": "Aider-AI/aider",
        "repo": "aider",
        "source": "issue #705 / pin 7be08c782c91b5ba5491f40eafde131689edf9a7",
        "runtime": "7be08c782c91b5ba5491f40eafde131689edf9a7",
        "new": "7be08c782c91b5ba5491f40eafde131689edf9a7",
        "paths": ["aider/coders/editblock_prompts.py"],
        "method": "git show NEW:path and git show NEW^1:path; EditBlockPrompts.system_reminder is in editblock_prompts.py; editblock_coder.py from the same commit was not extracted",
    },
    {
        "id": "QWEN-01",
        "repository": "QwenLM/qwen-code",
        "repo": "qwen-code",
        "source": "issue #6097 / PR #6104 / pin 230f4af276a9a27de5f846f1f67859e048e31e3a",
        "runtime": "230f4af276a9a27de5f846f1f67859e048e31e3a",
        "new": "230f4af276a9a27de5f846f1f67859e048e31e3a",
        "paths": ["packages/core/src/memory/prompt.ts"],
        "method": "git show NEW:path and git show NEW^1:path; buildManagedAutoMemoryPrompt is defined in prompt.ts",
    },
    {
        "id": "VIBE-01",
        "repository": "mistralai/mistral-vibe",
        "repo": "mistral-vibe",
        "source": "CHANGELOG 2.7.1 / PR #551 / pin 54b9a1745730f395cdfdd8685b43266d1bb72311",
        "runtime": "54b9a1745730f395cdfdd8685b43266d1bb72311",
        "new": "54b9a1745730f395cdfdd8685b43266d1bb72311",
        "paths": ["vibe/core/prompts/cli.md"],
        "method": "git show NEW:path and git show NEW^1:path; protocol names cli.md only",
    },
    {
        "id": "AIDERDESK-01",
        "repository": "hotovo/aider-desk",
        "repo": "aider-desk",
        "source": "v0.77.0 / pin cd49ed0f3180862ca209b7c0ae3613c73465f227",
        "runtime": "cd49ed0f3180862ca209b7c0ae3613c73465f227",
        "new": "cd49ed0f3180862ca209b7c0ae3613c73465f227",
        "paths": [
            "resources/prompts/system-prompt.hbs",
            "resources/prompts/init-project.hbs",
            "resources/prompts/workflow.hbs",
        ],
        "method": "git show NEW:path and git show NEW^1:path for the three hbs files named in TEST_PLAN.md; tools.ts from the same commit was not extracted",
    },
    {
        "id": "GAIA-01",
        "repository": "amd/gaia",
        "repo": "gaia",
        "source": "TEST_PLAN runtime 733822e2; NEW prompt commit 84404a6e (#2661); issue #2673 is supporting evidence",
        "runtime": "733822e282bc80d1b3567b2bc25d4928eba74461",
        "old": "733822e282bc80d1b3567b2bc25d4928eba74461",
        "new": "84404a6e93e4901dd447b6cab21599481583cbad",
        "paths": ["hub/agents/email/python/gaia_agent_email/agent.py"],
        "method": "git show runtime:agent.py as OLD and git show 84404a6e:agent.py as NEW. 84404a6e^1 == runtime pin; agent.py diff at 84404a6e is the PRE-SCAN paragraph inside _SYSTEM_PROMPT. Full 84404a6e tree is not used as runtime.",
    },
    {
        "id": "GPTME-01",
        "repository": "gptme/gptme",
        "repo": "gptme",
        "source": "PR #674 / pin 5bfb8440c36edbef1d4bfff08bc15d83caab599f",
        "runtime": "5bfb8440c36edbef1d4bfff08bc15d83caab599f",
        "new": "5bfb8440c36edbef1d4bfff08bc15d83caab599f",
        "paths": ["gptme/tools/complete.py"],
        "method": "git show NEW:path and git show NEW^1:path; pin changes only complete.py",
    },
    {
        "id": "LETTA-01",
        "repository": "letta-ai/letta",
        "repo": "letta",
        "source": "PR #10314 / pin f0364bc08bce3cb2ad7bf1508654d8e0dfb59703",
        "runtime": "f0364bc08bce3cb2ad7bf1508654d8e0dfb59703",
        "new": "f0364bc08bce3cb2ad7bf1508654d8e0dfb59703",
        "paths": ["letta/prompts/summarizer_prompt.py"],
        "method": "git show NEW:path and git show NEW^1:path; pin changes only summarizer_prompt.py",
    },
    {
        "id": "PRAGENT-01",
        "repository": "qodo-ai/pr-agent",
        "repo": "pr-agent",
        "source": "PR #2482 / pin bea693bc8448eb3ce58509e4166ba080cdc9744e",
        "runtime": "bea693bc8448eb3ce58509e4166ba080cdc9744e",
        "new": "bea693bc8448eb3ce58509e4166ba080cdc9744e",
        "paths": [
            "pr_agent/settings/pr_questions_prompts.toml",
            "pr_agent/settings/pr_line_questions_prompts.toml",
        ],
        "method": "git show NEW:path and git show NEW^1:path for the two questions TOML files named in TEST_PLAN.md",
    },
    {
        "id": "ZED-01",
        "repository": "zed-industries/zed",
        "repo": "zed",
        "source": "PR #31116 / pin ab017129d8646b09c29f1fa9ef3d07b318f68005",
        "runtime": "ab017129d8646b09c29f1fa9ef3d07b318f68005",
        "new": "ab017129d8646b09c29f1fa9ef3d07b318f68005",
        "paths": ["crates/assistant_tools/src/templates/edit_file_prompt.hbs"],
        "method": "git show NEW:path and git show NEW^1:path; protocol names edit_file_prompt.hbs only",
    },
    {
        "id": "GEMINI-15728",
        "repository": "google-gemini/gemini-cli",
        "repo": "gemini-cli",
        "source": "PR #15728 merge 764b195977f453bd8b625a3223a64b5d4f2e50f2",
        "runtime": "764b195977f453bd8b625a3223a64b5d4f2e50f2",
        "new": "764b195977f453bd8b625a3223a64b5d4f2e50f2",
        "old": "0f3555a4d241d7a8ef87e5732979b7cda3e9065d",
        "paths": ["packages/core/src/core/prompts.ts"],
        "method": "GitHub API merge_commit_sha and base.sha for PR #15728; git show merge:prompts.ts and git show base:prompts.ts",
    },
    {
        "id": "GEMINI-16394",
        "repository": "google-gemini/gemini-cli",
        "repo": "gemini-cli",
        "source": "PR #16394 merge 16b35910e2b919b249199fdefc4adff629b12705",
        "runtime": "16b35910e2b919b249199fdefc4adff629b12705",
        "new": "16b35910e2b919b249199fdefc4adff629b12705",
        "old": "8030404b08be0d62a825ee6e857a25de4d2cdb41",
        "paths": ["packages/core/src/skills/builtin/skill-creator/SKILL.md"],
        "method": "GitHub API merge_commit_sha and base.sha for PR #16394; git show merge:SKILL.md; OLD path is recorded ABSENT if git cat-file fails at base (file added by the PR)",
        "allow_old_absent": True,
    },
    {
        "id": "GEMINI-16232",
        "repository": "google-gemini/gemini-cli",
        "repo": "gemini-cli",
        "source": "PR #16232 merge 8bc3cfe29a6339c81eb5d777ec489def6a2e695c",
        "runtime": "8bc3cfe29a6339c81eb5d777ec489def6a2e695c",
        "new": "8bc3cfe29a6339c81eb5d777ec489def6a2e695c",
        "old": "41e627a7ee4ca48a8cfdf4f8498153b0ac91b619",
        "paths": [".gemini/skills/pr-creator/SKILL.md"],
        "method": "GitHub API merge_commit_sha and base.sha for PR #16232; git show merge:SKILL.md; OLD path is recorded ABSENT if git cat-file fails at base (file added by the PR)",
        "allow_old_absent": True,
    },
]


def git_bytes(repo: Path, args: list[str]) -> tuple[int, bytes, bytes]:
    p = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
    )
    return p.returncode, p.stdout, p.stderr


def git_text(repo: Path, args: list[str]) -> tuple[int, str, str]:
    rc, out, err = git_bytes(repo, args)
    return rc, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


def ensure_commit(repo: Path, sha: str) -> str:
    rc, out, err = git_text(repo, ["rev-parse", "--verify", sha])
    if rc == 0:
        return out.strip()
    rc, out, err = git_text(repo, ["fetch", "--filter=blob:none", "origin", sha])
    if rc != 0:
        raise RuntimeError(f"fetch failed {repo.name} {sha}: {err.strip()[:400]}")
    rc, out, err = git_text(repo, ["rev-parse", "--verify", sha])
    if rc != 0:
        raise RuntimeError(f"rev-parse failed after fetch {repo.name} {sha}: {err.strip()[:400]}")
    return out.strip()


def first_parent(repo: Path, sha: str) -> str:
    rc, out, err = git_text(repo, ["rev-parse", "--verify", f"{sha}^1"])
    if rc != 0:
        raise RuntimeError(f"no first parent for {sha}: {err.strip()[:300]}")
    return out.strip()


def blob_exists(repo: Path, commit: str, path: str) -> bool:
    rc, _, _ = git_bytes(repo, ["cat-file", "-e", f"{commit}:{path}"])
    return rc == 0


def show_blob(repo: Path, commit: str, path: str) -> bytes:
    rc, out, err = git_bytes(repo, ["show", f"{commit}:{path}"])
    if rc != 0:
        raise RuntimeError(f"git show {commit}:{path} failed: {err.decode('utf-8','replace')[:400]}")
    return out


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_exact(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def main() -> int:
    rows: list[dict[str, str]] = []
    summaries: list[str] = []
    both_ok = 0
    old_absent_ok = 0
    blocked = 0

    for case in CASES:
        case_id = case["id"]
        repo = REPOS / case["repo"]
        print(f"\n==== {case_id} ====", flush=True)
        try:
            new_sha = ensure_commit(repo, case["new"])
            runtime_sha = ensure_commit(repo, case["runtime"])
            if "old" in case:
                old_sha = ensure_commit(repo, case["old"])
            else:
                old_sha = first_parent(repo, new_sha)
                ensure_commit(repo, old_sha)
        except Exception as e:
            print(f"BLOCKED fetch: {e}")
            blocked += 1
            summaries.append(f"{case_id}: BLOCKED fetch ({e})")
            for path in case["paths"]:
                rows.append(fail_row(case, path, "BLOCKED_FETCH", str(e)))
            continue

        case_dir = ART / case_id
        sums_lines: list[str] = []
        case_status = "EXTRACTED"
        notes: list[str] = []
        extracted_any = False
        missing_required = False

        for path in case["paths"]:
            base = Path(path).name
            # NEW
            if not blob_exists(repo, new_sha, path):
                missing_required = True
                notes.append(f"NEW missing {path} at {new_sha}")
                rows.append(
                    make_row(
                        case, path, old_sha, new_sha, runtime_sha,
                        arm="NEW", local="", digest="",
                        status="BLOCKED_ARTIFACT_AMBIGUOUS",
                    )
                )
                continue
            new_bytes = show_blob(repo, new_sha, path)
            new_local = case_dir / "NEW" / base
            write_exact(new_local, new_bytes)
            new_digest = sha256(new_bytes)
            rel_new = new_local.relative_to(ROOT).as_posix()
            sums_lines.append(f"{new_digest}  NEW/{base}")
            rows.append(
                make_row(
                    case, path, old_sha, new_sha, runtime_sha,
                    arm="NEW", local=rel_new, digest=new_digest,
                    status="EXTRACTED",
                )
            )
            extracted_any = True

            # OLD
            if blob_exists(repo, old_sha, path):
                old_bytes = show_blob(repo, old_sha, path)
                old_local = case_dir / "OLD" / base
                write_exact(old_local, old_bytes)
                old_digest = sha256(old_bytes)
                rel_old = old_local.relative_to(ROOT).as_posix()
                sums_lines.append(f"{old_digest}  OLD/{base}")
                status = "EXTRACTED"
                if old_digest == new_digest:
                    status = "BLOCKED_ARTIFACT_AMBIGUOUS"
                    missing_required = True
                    notes.append(f"OLD and NEW bytes identical for {path}")
                rows.append(
                    make_row(
                        case, path, old_sha, new_sha, runtime_sha,
                        arm="OLD", local=rel_old, digest=old_digest,
                        status=status,
                    )
                )
            elif case.get("allow_old_absent"):
                rows.append(
                    make_row(
                        case, path, old_sha, new_sha, runtime_sha,
                        arm="OLD", local="", digest="",
                        status="OLD_ABSENT",
                    )
                )
                notes.append(f"OLD path absent at {old_sha} (file added by PR)")
                case_status = "EXTRACTED_OLD_ABSENT"
            else:
                missing_required = True
                notes.append(f"OLD missing {path} at {old_sha}")
                rows.append(
                    make_row(
                        case, path, old_sha, new_sha, runtime_sha,
                        arm="OLD", local="", digest="",
                        status="BLOCKED_ARTIFACT_AMBIGUOUS",
                    )
                )

        if sums_lines:
            (case_dir / "SHA256SUMS.txt").write_text(
                "\n".join(sorted(sums_lines)) + "\n",
                encoding="ascii",
            )

        if missing_required:
            case_status = "BLOCKED_ARTIFACT_AMBIGUOUS"
            blocked += 1
        elif case_status == "EXTRACTED_OLD_ABSENT":
            old_absent_ok += 1
        else:
            both_ok += 1
        msg = f"{case_id}: {case_status} old={old_sha[:12]} new={new_sha[:12]}"
        if notes:
            msg += " | " + "; ".join(notes)
        print(msg)
        summaries.append(msg)

    fieldnames = [
        "case_id",
        "repository",
        "source_commit_or_pr",
        "old_source_commit",
        "new_source_commit",
        "runtime_commit",
        "relative_source_path",
        "local_artifact_path",
        "sha256",
        "extraction_method",
        "extraction_status",
        "arm",
    ]
    with MANIFEST.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    report = ROOT / "ARTIFACT_EXTRACTION_REPORT.md"
    report.write_text(build_report(summaries, both_ok, old_absent_ok, blocked, rows), encoding="utf-8")
    print(f"\nBoth OLD+NEW byte artifacts: {both_ok}")
    print(f"NEW extracted, OLD uniquely absent: {old_absent_ok}")
    print(f"Blocked/ambiguous: {blocked}")
    print(f"Wrote {MANIFEST}")
    print(f"Wrote {report}")
    return 0


def make_row(case, path, old_sha, new_sha, runtime_sha, arm, local, digest, status):
    return {
        "case_id": case["id"],
        "repository": case["repository"],
        "source_commit_or_pr": case["source"],
        "old_source_commit": old_sha,
        "new_source_commit": new_sha,
        "runtime_commit": runtime_sha,
        "relative_source_path": path,
        "local_artifact_path": local,
        "sha256": digest,
        "extraction_method": case["method"],
        "extraction_status": status,
        "arm": arm,
    }


def fail_row(case, path, status, err):
    return {
        "case_id": case["id"],
        "repository": case["repository"],
        "source_commit_or_pr": case["source"],
        "old_source_commit": "",
        "new_source_commit": case.get("new", ""),
        "runtime_commit": case.get("runtime", ""),
        "relative_source_path": path,
        "local_artifact_path": "",
        "sha256": "",
        "extraction_method": case["method"],
        "extraction_status": f"{status}: {err}"[:300],
        "arm": "",
    }


def build_report(summaries, both_ok, old_absent_ok, blocked, rows) -> str:
    lines = [
        "# ARTIFACT_EXTRACTION_REPORT",
        "",
        "Inspection/extraction date: 2026-09-14",
        "No LLM was called. Frozen oracle files, OLD/NEW prompt *contents*, task sets, and case membership were not modified.",
        "Bytes were copied with `git show <commit>:<path>` and hashed with SHA-256. No normalization, pretty-printing, or reconstruction.",
        "",
        "## Headline",
        "",
        f"- Cases with exact frozen OLD **and** NEW byte artifacts: **{both_ok} / 21**",
        f"- Cases with exact NEW bytes and uniquely absent OLD path (file added by the PR): **{old_absent_ok} / 21**",
        f"- Cases BLOCKED_ARTIFACT_AMBIGUOUS or fetch-failed: **{blocked} / 21**",
        f"- Cases with at least exact NEW artifact bytes: **{both_ok + old_absent_ok} / 21**",
        "",
        "## Method",
        "",
        "For each included case the frozen TEST_PLAN / SOURCE_EVIDENCE file names a runtime pin and a model-facing artifact.",
        "This extraction checked out/fetched that commit from the public repository and recovered the named path at the prompt-changing commit (NEW) and its unique predecessor (OLD = first parent, or the GitHub PR `base.sha` for MINOR cases).",
        "If the named path did not exist before the PR, OLD is recorded as `OLD_ABSENT` and no empty placeholder file is written.",
        "If OLD and NEW hashes are identical, or the path cannot be uniquely recovered, the case is `BLOCKED_ARTIFACT_AMBIGUOUS`.",
        "",
        "## Per-case outcome",
        "",
    ]
    for s in summaries:
        lines.append(f"- {s}")
    lines += [
        "",
        "## MINOR merge SHAs (GitHub REST API, 2026-09-14)",
        "",
        "| Case | PR | merge_commit_sha | base.sha |",
        "| --- | --- | --- | --- |",
        "| GEMINI-15728 | #15728 | `764b195977f453bd8b625a3223a64b5d4f2e50f2` | `0f3555a4d241d7a8ef87e5732979b7cda3e9065d` |",
        "| GEMINI-16394 | #16394 | `16b35910e2b919b249199fdefc4adff629b12705` | `8030404b08be0d62a825ee6e857a25de4d2cdb41` |",
        "| GEMINI-16232 | #16232 | `8bc3cfe29a6339c81eb5d777ec489def6a2e695c` | `41e627a7ee4ca48a8cfdf4f8498153b0ac91b619` |",
        "",
        "## Files written",
        "",
        "- `ARTIFACT_MANIFEST.csv`",
        "- `artifacts/<CASE_ID>/OLD/` and `artifacts/<CASE_ID>/NEW/` (when present)",
        "- `artifacts/<CASE_ID>/SHA256SUMS.txt`",
        "",
        "Working clones live under `_work/repos/` and are not part of the frozen protocol.",
        "",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
