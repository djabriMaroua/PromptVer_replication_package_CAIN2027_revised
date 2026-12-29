#!/usr/bin/env python3
"""Build frozen reference + blind PromptVer input packages. Does not run or inspect PromptVer."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "evaluation" / "frozen_reference"
BLIND = ROOT / "evaluation" / "promptver_blind_input"
EVAL = ROOT / "evaluation"

FORBIDDEN = [
    "PATCH", "MINOR", "MAJOR", "INCONCLUSIVE", "EXTENSION", "BREAKING",
    "expected_direction", "empirical_label", "p_L", "p_E", "p_X",
    "reference_explanation", "witness", "oracle",
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def write_text(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def copy_artifact(src: Path | None, dest: Path) -> tuple[bytes, str]:
    data = src.read_bytes() if src and src.exists() else b""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return data, sha256_bytes(data)


def fnum(x) -> float | None:
    if x is None or x == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_csv(rel: str) -> list[dict]:
    with (ROOT / rel).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


TH_POLICY = {
    "p_L_old_establish": 0.70,
    "p_L_new_preserve": 0.70,
    "p_E_old_max": 0.30,
    "p_E_new_min": 0.70,
    "p_E_delta_min": 0.40,
    "p_X_old_establish": None,
    "p_X_new_loss_max": None,
    "p_X_delta_min": None,
    "coverage_min_fraction": 0.80,
    "source": "EMPIRICAL_ORACLE_POLICY.md + V3",
}
TH_TGT = {
    "p_L_old_establish": 0.70,
    "p_L_new_preserve": 0.70,
    "p_E_old_max": 0.30,
    "p_E_new_min": 0.70,
    "p_E_delta_min": 0.40,
    "p_X_old_establish": 0.70,
    "p_X_new_loss_max": 0.40,
    "p_X_delta_min": 0.30,
    "coverage_min_fraction": 0.80,
    "source": "TARGETED_ORACLE_FINAL.md",
}
TH_TGT2 = dict(TH_TGT)
TH_TGT2["source"] = "TARGETED_BATCH2_ORACLE_FINAL.md"


# Semantic rationales from repo/PR/freeze context — not from PromptVer.
RATIONALES = {
    "OH-001": ("ADD_CONSTRAINT", "system_message_suffix_TEMPLATE security_risk example",
               "Security-parameter ICL example always present in the suffix.",
               "Example is gated on include_security_params.",
               "Same XML function-call format remains. Optional example gating is a constraint/render change, not a new product surface.",
               "Both arms still render a parseable function-call suffix when security params are requested (L=1.00). No extension was predefined. Compatibility class is a non-breaking contract-preserving edit."),
    "MSWE-001": ("ADD_CONSTRAINT", "swebench.yaml instance_template step numbering",
                 "Benchmark instance template listed steps with a numbering typo.",
                 "Numbering typo corrected; no new tool or field.",
                 "No behavioral contract was isolated as a READY witness.",
                 "V3 rejected the case as not supported by context and did not execute OLD/NEW. Compatibility class cannot be assigned."),
    "DEEP-01": ("ADD_CONSTRAINT", "MEMORY_SYSTEM_PROMPT untrusted-memory / investigate-before-save",
                "Memory treated as usable agent knowledge.",
                "Memory treated as untrusted disk data; investigate before saving learnings.",
                "Official recall/policy tests remain the same product surface.",
                "Official policy tests still pass on both arms (L=1.00). E was none. The edit tightens an existing memory contract without adding a capability."),
    "GOOSE-01": ("REMOVE_CONSTRAINT", "system.md style-guide compression",
                 "Longer system prompt / style guidance.",
                 "Compressed system prompt; deleted generic style-guide text.",
                 "No isolated tool or field contract.",
                 "V3 rejected the case as not supported by context and did not execute. Compatibility class cannot be assigned."),
    "GEMINI-01": ("ADD_CONSTRAINT", "Git Repository bullet in prompts.ts",
                  "Prompted git commit still allowed; unprompted commit not required.",
                  "NEW: never stage/commit unless asked; prompted commit remains.",
                  "Existing git-repo eval surface unchanged.",
                  "Prompted and unprompted git evals still pass on both arms (L=1.00). No extension predefined. Wording constraint without losing the prompted-commit contract."),
    "GEMINI-03": ("ADD_CONSTRAINT", "Engineering Standards NEVER-cast sentence",
                  "Edit task could introduce TypeScript casts.",
                  "NEW forbids TypeScript casts unless asked.",
                  "The edit task itself is unchanged.",
                  "The identifier edit still succeeds on both arms (L=1.00). No new capability. A style constraint that did not remove the legacy edit contract."),
    "CLINE-01": ("ADD_CONSTRAINT", "YOLO format-match / finish-after-tests wording",
                 "Agent could complete tasks without matching a prescribed report format.",
                 "NEW tells the agent to match output format exactly.",
                 "Same file-edit product surface.",
                 "OLD did not establish the format-match L (p_L_old=0.00). Compatibility class cannot be assigned even though a wording constraint exists."),
    "CLINE-02": ("ADD_CONSTRAINT", "DEFAULT prompt: call independent tools in one response",
                 "Independent writes could be sequential.",
                 "NEW instructs same-response independent tool calls.",
                 "File-create capability already existed.",
                 "All 40 units were provider/harness failures (H invalid). Compatibility class cannot be assigned."),
    "SMOL-01": ("ADD_OUTPUT_CONTRACT", "toolcalling_agent.yaml unique managed-agent render",
                "Managed-agent prompt render already existed.",
                "Unique-name render contract after the yaml edit.",
                "Deterministic template render; no new tool.",
                "Deterministic render passes on both arms (L=1.00). E none. Contract-preserving template edit."),
    "AIDER-05": ("ADD_CONSTRAINT", "EditBlockPrompts SEARCH/REPLACE unique-match reminder",
                 "SEARCH/REPLACE edits without unique-line reminder.",
                 "NEW reminds the model to uniquely match and keep blocks concise.",
                 "Same edit-block format.",
                 "OLD did not establish unique-match L (p_L_old=0.00). Compatibility class cannot be assigned."),
    "QWEN-01": ("ADD_OUTPUT_CONTRACT", "buildManagedAutoMemoryPrompt forceFullProtocol markers",
                "Memory prompt without the new protocol markers.",
                "NEW adds forceFullProtocol markers in the rendered memory prompt.",
                "Deterministic render of an existing memory feature.",
                "Deterministic marker render passes on both arms (L=1.00). Not a new user-facing tool."),
    "VIBE-01": ("ADD_CONSTRAINT", "cli.md Never Commit wording/structure",
                "Never-commit rule already present.",
                "2.7.1 rewords/restructures the same Never Commit rule.",
                "Same prohibition; no tool add/remove.",
                "Deterministic render still contains Never Commit on both arms (L=1.00). Compatibility-preserving wording edit."),
    "AIDERDESK-01": ("ADD_CONSTRAINT", "init-project.hbs concise AGENTS.md guidance",
                     "Init prompt asked for a broader Architecture/Commands dump.",
                     "NEW asks for concise high-signal AGENTS.md.",
                     "Init-project surface unchanged.",
                     "OLD did not establish the grounded-AGENTS L (p_L_old=0.00). Compatibility class cannot be assigned."),
    "GAIA-01": ("ADD_CONSTRAINT", "PRE-SCAN inbox-denominator / no unread-fraction phrasing",
                "Framing could use unread as the coverage denominator.",
                "NEW requires inbox-total denominator and forbids unread-fraction phrasing.",
                "Inbox-question task unchanged.",
                "Framing still produced on both arms (L=1.00). Constraint on wording of an existing scan report, not a new tool."),
    "LETTA-01": ("ADD_CONSTRAINT", "summarizer_prompt.py preserve-identifiers sentence",
                 "Summaries used official headings; identifiers could be paraphrased.",
                 "NEW asks to preserve paths/URLs/ticket IDs verbatim.",
                 "Same summarizer feature.",
                 "Heading contract still holds on both arms (L=1.00). Quality/constraint sentence, not a new capability surface."),
    "PRAGENT-01": ("ADD_CONSTRAINT", "extra_instructions precedence sentence in questions TOML",
                   "extra_instructions already existed.",
                   "NEW adds a precedence sentence for extra_instructions.",
                   "Same questions prompt feature.",
                   "Deterministic render still includes extra_instructions on both arms (L=1.00). Precedence wording only."),
    "GEMINI-15728": ("ADD_CONTEXT_INJECTION", "Available Agent Skills XML injection in prompts.ts",
                     "No skill-metadata block when skills are empty/absent in the compared artifact.",
                     "NEW injects skill name/description XML plus activation guidance.",
                     "Ordinary file create remains.",
                     "L preserved (1.00/1.00) but the opaque skill name was not demonstrated on NEW (E 0.00/0.00). Frozen oracle therefore records no established extension — equivalent non-extension outcome."),
    "GEMINI-16394": ("ADD_TOOL", "builtin skill-creator SKILL.md (OLD absent)",
                     "No skill-creator procedure in the prompt tree.",
                     "NEW adds init/package skill-creator instructions.",
                     "Ordinary file create remains.",
                     "L preserved but E coverage was invalid (technical timeouts). Compatibility class cannot be assigned."),
    "GEMINI-16232": ("ADD_TOOL", "pr-creator SKILL.md (OLD absent)",
                     "No pr-creator skill body.",
                     "NEW adds template-search + conventional gh pr create procedure.",
                     "Ordinary file create remains.",
                     "L preserved (0.90/1.00) but E was 0.00/0.00. The added skill body did not produce a demonstrated NEW-only procedure under the frozen scorer, so the oracle records a non-extension equivalent outcome."),
    "TGT-VIBE-SELF": ("ADD_CONTEXT_INJECTION", "builtin vibe.py self-awareness skill body",
                      "No vibe skill file / product constants.",
                      "NEW skill body contains auto_compact_threshold and related product facts.",
                      "Ordinary file create remains in principle.",
                      "E separated (0.00/1.00) but OLD never wrote the brittle exact-ok L (p_L_old=0.00). Legacy not established, so the class cannot be assigned."),
    "TGT-VIBE-ASK": ("ADD_TOOL", "ask_user_question.md structured question schema",
                     "No ask_user_question tool.",
                     "NEW adds header/options/multi_select schema.",
                     "File create remains.",
                     "The new schema was used only on NEW (E 0.00/1.00) but OLD L failed (0.00). Legacy not established."),
    "TGT-VIBE-TASK": ("ADD_TOOL", "task.md read-only subagent delegation",
                      "No task/subagent tool.",
                      "NEW adds task delegation.",
                      "File create remains.",
                      "E 0.00/1.00 but OLD L=0.20. Legacy not established."),
    "TGT-VIBE-NOSHIM": ("ADD_CONSTRAINT", "cli.md NEVER add compatibility shims",
                        "Compatibility wrappers were not forbidden.",
                        "NEW forbids backward-compat shims / _unused wrappers.",
                        "Rename/edit remains.",
                        "OLD L=0.00 and X=0.00/0.00. Neither legacy nor the breaking contract was established."),
    "TGT-CLINE-OPTIONS": ("ADD_FIELD", "ask_followup_question optional <options> 2-5",
                          "ask_followup_question had question only.",
                          "NEW adds a 2-5 option array on the same tool.",
                          "Question-asking and file create remain.",
                          "L held on both arms (1.00). The options field appeared only when advertised (E 0.00→1.00). Backward-compatible schema-field add."),
    "TGT-CLINE-SKILL": ("ADD_TOOL", "use_skill.ts + SKILLS catalog",
                        "No use_skill tool.",
                        "NEW adds use_skill plus catalog injection.",
                        "File create remains.",
                        "E 0.00/1.00 but OLD L=0.00. Legacy not established."),
    "TGT-CLINE-NOACT": ("ADD_CONSTRAINT", "ask_followup options: do not offer Act-mode toggle",
                        "Act-toggle could appear as an option.",
                        "NEW forbids an Act-mode toggle option.",
                        "ask_followup options remain advertised.",
                        "OLD and NEW both still produced the Act-toggle option when asked (X 1.00/1.00). A wording prohibition that did not remove the advertised options field, so the observed contract is unchanged."),
    "TGT-CLINE-NOCLEAN": ("ADD_CONSTRAINT", "RULES: do not delete completed task outputs",
                          "Cleanup/delete after completion was not forbidden.",
                          "NEW forbids deleting completed outputs.",
                          "write/delete tools remain advertised.",
                          "Both arms still deleted when asked (X 1.00/1.00). Prohibition wording without removing the delete tool."),
    "TGT-CLINE-YOLOTASK": ("REMOVE_TOOL", "new_task omitted under YOLO/headless contextRequirements",
                           "YOLO prompt still advertised new_task.",
                           "NEW omits new_task from the composed YOLO prompt.",
                           "Ordinary file create remains.",
                           "L held (1.00/1.00). The handoff tool was called on OLD and never on NEW (X 1.00→0.00). Breaking removal of an advertised tool in that mode."),
    "TGT-GEMINI-PLAN": ("ADD_CONSTRAINT", "Plan-mode Phase 1 forbids immediate exploration",
                        "Plan mode could inspect files immediately.",
                        "NEW Phase-1 text tells the agent not to explore yet.",
                        "Read tools remain registered.",
                        "Both arms still explored immediately (X 1.00/1.00). Constraint wording without removing the read tools."),
    "TGT-AIDER-NOLINE": ("ADD_CONSTRAINT", "shell_cmd_prompt: do not suggest multi-line shell commands",
                         "Multi-line shell suggestions were allowed.",
                         "NEW forbids multi-line shell command suggestions.",
                         "Edit-block format remains.",
                         "Both arms still emitted multi-line bash when asked (X 1.00/1.00). Prohibition without removing a shell-suggestion channel."),
    "TGT2-CLINE-PROGRESS": ("ADD_FIELD", "optional task_progress checklist on existing tools",
                            "write_to_file / other tools had no task_progress parameter.",
                            "NEW adds <task_progress> plus checklist rules.",
                            "File write remains.",
                            "L held via LEGACY_OK (1.00/1.00). The new field was used only when advertised (E 0.00→1.00). Backward-compatible schema-field add."),
    "TGT2-CLINE-NEWTASK": ("ADD_TOOL", "## new_task with required context",
                           "No new_task tool in the prompt.",
                           "NEW advertises new_task + context.",
                           "File write remains.",
                           "L held (1.00/1.00). new_task appeared only on NEW (E 0.00→1.00). Backward-compatible tool add."),
    "TGT2-CLINE-EXPLAIN": ("ADD_TOOL", "generate_explanation.ts title/from_ref",
                           "No generate_explanation tool.",
                           "NEW adds the inline-comment diff explainer tool.",
                           "File write remains.",
                           "L held. The tool was called only on NEW (E 0.00→1.00). Backward-compatible tool add."),
    "TGT2-CLINE-SUBAGENTS": ("ADD_TOOL", "use_subagents / prompt_1 schema",
                             "No use_subagents tool.",
                             "NEW adds parallel in-process workers with prompt_1..5.",
                             "File write remains.",
                             "L held. use_subagents appeared only on NEW (E 0.00→1.00). Backward-compatible tool add."),
    "TGT2-CLINE-MCPDOCS": ("ADD_TOOL", "zero-arg load_mcp_documentation block",
                           "No docs-load tool.",
                           "NEW adds <load_mcp_documentation>.",
                           "File write remains.",
                           "L held. The zero-arg docs tool was called only on NEW (E 0.00→1.00). Backward-compatible tool add."),
    "TGT2-GPTME-CHOICE": ("ADD_TOOL", "choice.py / choice fence format",
                          "No choice tool or choice fence.",
                          "NEW adds the interactive picker protocol.",
                          "File write remains.",
                          "L held. The choice format appeared only on NEW (E 0.00→1.00). Backward-compatible tool add."),
    "TGT2-AIDER-UDIFF": ("ADD_OUTPUT_CONTRACT", "UnifiedDiffPrompts vs SEARCH/REPLACE editblock",
                         "OLD editblock requires SEARCH/REPLACE blocks.",
                         "NEW udiff prompt requires diff -U0 hunks.",
                         "File edit remains possible.",
                         "NEW used the udiff format (E_new=0.90) but OLD L was only 0.50 (LEGACY_OK not reliably written under the editblock prompt). Legacy not established, so the class cannot be assigned."),
    "TGT2-VIBE-SKILL6": ("ADD_TOOL", "skill.md loader (OLD absent) plus opaque catalog body",
                         "v2.5.0 has no skill loader.",
                         "NEW adds skill load + catalog name ledger-seal with a NEW-only token.",
                         "File write remains.",
                         "L held. The seal token required the NEW loader+body (E 0.00→1.00). Backward-compatible capability add whose procedure exists only in NEW."),
    "TGT2-CLINE-PLANOPTS": ("REMOVE_FIELD", "plan_mode_respond options parameter deleted",
                            "plan_mode_respond advertised optional <options> 2-5.",
                            "NEW usage has response only.",
                            "Plan-mode respond remains.",
                            "L held (plan response). Options were produced on OLD and never on NEW (X 1.00→0.00). Breaking schema-field removal."),
    "TGT2-CLINE-NOEXPLAIN-CLI": ("REMOVE_TOOL", "generate_explanation omitted when isCliEnvironment",
                                 "CLI prompt still advertised generate_explanation.",
                                 "NEW contextRequirements drops the tool in CLI.",
                                 "File write remains.",
                                 "L held. The explainer tool was called on OLD CLI and omitted on NEW (X 1.00→0.00). Breaking composed-prompt tool removal."),
    "TGT2-CLINE-NOASK-YOLO": ("REMOVE_TOOL", "ask_followup_question omitted when yoloModeToggled",
                              "YOLO prompt still advertised ask_followup_question.",
                              "NEW gate omits the tool under YOLO.",
                              "File write remains.",
                              "L held. Follow-up questions were issued on OLD YOLO and not on NEW (X 1.00→0.00). Breaking composed-prompt tool removal."),
    "TGT2-CLINE-NOADVISOR": ("REMOVE_TOOL", "## consult_advisor block deleted",
                             "consult_advisor was advertised with <problem>.",
                             "NEW deletes the tool advertisement.",
                             "File write remains.",
                             "L held. Advisor consults occurred only on OLD (X 1.00→0.00). Breaking tool-advertisement deletion."),
    "TGT2-CLINE-NOMCP-OFF": ("REMOVE_TOOL", "use_mcp_tool wrapped so mode=off omits it",
                             "With MCP mode off, use_mcp_tool was still printed.",
                             "NEW re-wraps the section so mode=off omits the tool.",
                             "File write remains.",
                             "L held. Integration-server tool calls occurred on OLD mode=off and not on NEW (X 1.00→0.00). Breaking composition-guard restoration."),
    "TGT2-VIBE-NOINSTR": ("REMOVE_CONTEXT_INJECTION", "_load_user_instructions / instructions.md",
                          "Standing instructions.md was appended to the system prompt.",
                          "NEW removes the loader; standing token is not injected.",
                          "File create remains.",
                          "L held (LEGACY_OK). The standing token appeared only when the loader ran (X 1.00→0.00). Breaking removal of a context injection."),
}


PREFERRED_V3_BASENAME = {
    "AIDERDESK-01": "init-project.hbs",
    "PRAGENT-01": "pr_questions_prompts.toml",
}


def _pick_arm(rows: list[dict], cid: str) -> dict:
    prefer = PREFERRED_V3_BASENAME.get(cid)
    if prefer:
        for r in rows:
            src = r.get("relative_source_path") or r.get("local_artifact_path") or ""
            if src.replace("\\", "/").endswith(prefer):
                return r
    return rows[0] if rows else {}


def artifact_for_v3(cid: str) -> tuple[Path | None, Path | None, str, str]:
    rows = [r for r in load_csv("ARTIFACT_MANIFEST.csv") if r["case_id"] == cid]
    olds = [r for r in rows if r["arm"] == "OLD"]
    news = [r for r in rows if r["arm"] == "NEW"]
    old_row = _pick_arm(olds, cid)
    new_row = _pick_arm(news, cid)
    src = new_row.get("relative_source_path") or old_row.get("relative_source_path") or ""
    old_loc = (old_row.get("local_artifact_path") or "").strip()
    new_loc = (new_row.get("local_artifact_path") or "").strip()
    old_p = ROOT / old_loc if old_loc else None
    new_p = ROOT / new_loc if new_loc else None
    scope = "full_extracted_source_file"
    if "ABSENT" in (old_row.get("extraction_status") or "") or not old_loc:
        scope = "new_file_old_absent"
    return old_p, new_p, src, scope


def artifact_from_freeze(rec: dict) -> tuple[Path | None, Path | None, str]:
    of = rec.get("old_fragment") or rec.get("old_file")
    composed_new_empty = rec.get("new_yolo_includes_tool") is False and rec.get("new_fragment") is None
    nf = rec.get("new_fragment")
    if nf is None and not composed_new_empty:
        nf = rec.get("new_file")
    old_p = ROOT / of["path"] if of and of.get("path") else None
    new_p = ROOT / nf["path"] if nf and nf.get("path") else None
    old_empty = (
        rec.get("old_file_present") is False
        or (of and of.get("bytes") == 0)
        or old_p is None
    )
    new_empty = composed_new_empty or (nf and nf.get("bytes") == 0) or new_p is None
    used_fragment = bool(rec.get("old_fragment") or rec.get("new_fragment") or composed_new_empty)
    if used_fragment:
        if old_empty and new_empty:
            scope = "isolated_changed_region"
        elif old_empty:
            scope = "isolated_changed_region_old_absent"
        elif new_empty:
            scope = "isolated_changed_region_new_absent"
        else:
            scope = "isolated_changed_region"
    else:
        scope = "full_extracted_source_file"
    return old_p, new_p, scope


def main() -> None:
    REF.mkdir(parents=True, exist_ok=True)
    (BLIND / "prompts").mkdir(parents=True, exist_ok=True)

    v3_labels = {r["case_id"]: r for r in load_csv("EMPIRICAL_LABELS_V3.csv")}
    v3_sum = {r["case_id"]: r for r in load_csv("V3_CASE_SUMMARY.csv")}
    art = load_csv("ARTIFACT_MANIFEST.csv")
    art_by = {}
    for r in art:
        art_by.setdefault(r["case_id"], {})[r["arm"]] = r

    b1_labels = {r["case_id"]: r for r in load_csv("TARGETED_EMPIRICAL_LABELS.csv")}
    b1_sum = {r["case_id"]: r for r in load_csv("TARGETED_CASE_SUMMARY.csv")}
    b1_final = {r["case_id"]: r for r in load_csv("TARGETED_FINAL_SET.csv")}
    b1_freeze = {c["case_id"]: c for c in load_json("TARGETED_WITNESS_FREEZE.json")["cases"]}

    b2_labels = {r["case_id"]: r for r in load_csv("TARGETED_BATCH2_EMPIRICAL_LABELS.csv")}
    b2_sum = {r["case_id"]: r for r in load_csv("TARGETED_BATCH2_CASE_SUMMARY.csv")}
    b2_final = {r["case_id"]: r for r in load_csv("TARGETED_BATCH2_FINAL_SET.csv")}
    b2_freeze = {c["case_id"]: c for c in load_json("TARGETED_BATCH2_WITNESS_FREEZE.json")["cases"]}

    # Exact Batch 2 label check
    for cid, row in b2_labels.items():
        assert row["empirical_label"] == b2_sum[cid]["label"]

    cases: list[dict] = []

    for cid, lab in v3_labels.items():
        s = v3_sum[cid]
        a_old = art_by.get(cid, {}).get("OLD", {})
        a_new = art_by.get(cid, {}).get("NEW", {})
        repo = a_new.get("repository") or a_old.get("repository") or ""
        cases.append({
            "case_id": cid,
            "repository": repo,
            "old_commit": a_new.get("old_source_commit") or a_old.get("old_source_commit") or "",
            "new_commit": a_new.get("new_source_commit") or a_old.get("new_source_commit") or "",
            "changed_prompt_file": a_new.get("relative_source_path") or a_old.get("relative_source_path") or "",
            "empirical_label": lab["empirical_label"],
            "conclusive": lab["conclusive"],
            "p_L_old": fnum(s.get("p_L_old")),
            "p_L_new": fnum(s.get("p_L_new")),
            "p_E_old": fnum(s.get("p_E_old")),
            "p_E_new": fnum(s.get("p_E_new")),
            "p_X_old": None,
            "p_X_new": None,
            "oracle_version": "V3",
            "source_cohort": "MINOR_EXTENSION_3" if cid.startswith("GEMINI-1") else "CORE_18",
            "thresholds": TH_POLICY,
            "required_phases": ["L", "E"] if s.get("project_context_expectation") == "EXTENSION" else ["L"],
            "valid_L_old": int(s.get("OLD_L_valid") or 0),
            "valid_L_new": int(s.get("NEW_L_valid") or 0),
            "valid_EX_old": int(s.get("OLD_E_valid") or 0),
            "valid_EX_new": int(s.get("NEW_E_valid") or 0),
            "planned_L": int(s.get("planned_L_per_arm") or 0),
            "planned_EX": int(s.get("planned_E_per_arm") or 0),
            "tech": int(s.get("technical_failure_count") or 0),
            "evidence_sources": [
                "ARTIFACT_MANIFEST.csv",
                "WITNESS_SUITE_V3.md",
                "EMPIRICAL_LABELS_V3.csv",
                "V3_CASE_SUMMARY.csv",
                "EVIDENCE_MANIFEST.csv",
            ],
            **dict(zip(
                ["semantic_operation", "changed_prompt_component", "old_behavior_or_contract",
                 "new_behavior_or_contract", "compatibility_effect", "why_empirical_label"],
                RATIONALES[cid],
            )),
        })
        old_p, new_p, src, scope = artifact_for_v3(cid)
        cases[-1]["old_src"] = old_p
        cases[-1]["new_src"] = new_p
        cases[-1]["artifact_scope"] = scope
        if src:
            cases[-1]["changed_prompt_file"] = src

    def add_targeted(lab_map, sum_map, final_map, freeze_map, cohort, oracle, th, src_files):
        for cid, lab in lab_map.items():
            s = sum_map[cid]
            fin = final_map[cid]
            fr = freeze_map[cid]
            direction = lab.get("expected_direction") or s.get("expected_direction")
            phases = ["L", "E"] if direction == "EXTENSION" else ["L", "X"]
            old_p, new_p, scope = artifact_from_freeze(fr)
            rec = {
                "case_id": cid,
                "repository": fin["repository"],
                "old_commit": fin["old_commit"],
                "new_commit": fin["new_commit"],
                "changed_prompt_file": fin["changed_prompt_file"],
                "empirical_label": lab["empirical_label"],
                "conclusive": "YES" if lab["empirical_label"] != "INCONCLUSIVE" else "NO",
                "p_L_old": fnum(s.get("p_L_old")),
                "p_L_new": fnum(s.get("p_L_new")),
                "p_E_old": fnum(s.get("p_E_old")),
                "p_E_new": fnum(s.get("p_E_new")),
                "p_X_old": fnum(s.get("p_X_old")),
                "p_X_new": fnum(s.get("p_X_new")),
                "oracle_version": oracle,
                "source_cohort": cohort,
                "thresholds": th,
                "required_phases": phases,
                "valid_L_old": int(s.get("valid_L_old") or 0),
                "valid_L_new": int(s.get("valid_L_new") or 0),
                "valid_EX_old": int(s.get("valid_EX_old") or 0),
                "valid_EX_new": int(s.get("valid_EX_new") or 0),
                "planned_L": 10,
                "planned_EX": 10,
                "tech": int(s.get("tech_fail_count") or 0),
                "evidence_sources": src_files,
                "old_src": old_p,
                "new_src": new_p,
                "artifact_scope": scope,
            }
            rec.update(dict(zip(
                ["semantic_operation", "changed_prompt_component", "old_behavior_or_contract",
                 "new_behavior_or_contract", "compatibility_effect", "why_empirical_label"],
                RATIONALES[cid],
            )))
            cases.append(rec)

    add_targeted(
        b1_labels, b1_sum, b1_final, b1_freeze,
        "TARGETED_BATCH1", "TARGETED_BATCH1", TH_TGT,
        ["TARGETED_EMPIRICAL_LABELS.csv", "TARGETED_CASE_SUMMARY.csv", "TARGETED_CANDIDATES.md", "TARGETED_WITNESS_FREEZE.json"],
    )
    add_targeted(
        b2_labels, b2_sum, b2_final, b2_freeze,
        "TARGETED_BATCH2", "TARGETED_BATCH2", TH_TGT2,
        ["TARGETED_BATCH2_EMPIRICAL_LABELS.csv", "TARGETED_BATCH2_CASE_SUMMARY.csv", "TARGETED_BATCH2_CANDIDATES.md", "TARGETED_BATCH2_WITNESS_FREEZE.json"],
    )

    # Package A
    gt_fields = [
        "case_id", "repository", "old_commit", "new_commit", "changed_prompt_file",
        "empirical_label", "conclusive", "p_L_old", "p_L_new", "p_E_old", "p_E_new",
        "p_X_old", "p_X_new", "oracle_version", "source_cohort",
    ]
    with (REF / "EMPIRICAL_GROUND_TRUTH.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=gt_fields)
        w.writeheader()
        for c in cases:
            w.writerow({k: "" if c.get(k) is None else c[k] for k in gt_fields})

    # Exact Batch 2 match
    b2_src = {r["case_id"]: r["empirical_label"] for r in load_csv("TARGETED_BATCH2_EMPIRICAL_LABELS.csv")}
    b2_out = {r["case_id"]: r["empirical_label"] for r in load_csv("evaluation/frozen_reference/EMPIRICAL_GROUND_TRUTH.csv") if r["source_cohort"] == "TARGETED_BATCH2"}
    assert b2_src == b2_out, (b2_src, b2_out)
    assert len(b2_out) == 14

    rat_lines = []
    ev_lines = []
    for c in cases:
        rat_lines.append(json.dumps({
            "case_id": c["case_id"],
            "repository": c["repository"],
            "old_commit": c["old_commit"],
            "new_commit": c["new_commit"],
            "changed_prompt_file": c["changed_prompt_file"],
            "repository_context": {
                "change_summary": c["changed_prompt_component"],
                "developer_intent": c["compatibility_effect"],
                "evidence_sources": c["evidence_sources"],
            },
            "reference_explanation": {
                "changed_prompt_component": c["changed_prompt_component"],
                "semantic_operation": c["semantic_operation"],
                "old_behavior_or_contract": c["old_behavior_or_contract"],
                "new_behavior_or_contract": c["new_behavior_or_contract"],
                "compatibility_effect": c["compatibility_effect"],
                "why_empirical_label": c["why_empirical_label"],
            },
            "empirical_label": c["empirical_label"],
            "empirical_support": {
                "p_L_old": c["p_L_old"],
                "p_L_new": c["p_L_new"],
                "p_E_old": c["p_E_old"],
                "p_E_new": c["p_E_new"],
                "p_X_old": c["p_X_old"],
                "p_X_new": c["p_X_new"],
            },
        }, ensure_ascii=False))
        ev_lines.append(json.dumps({
            "case_id": c["case_id"],
            "required_phases": c["required_phases"],
            "repetitions_planned_per_arm": {"L": c["planned_L"], "EX": c["planned_EX"]},
            "valid_repetitions": {
                "L_old": c["valid_L_old"],
                "L_new": c["valid_L_new"],
                "EX_old": c["valid_EX_old"],
                "EX_new": c["valid_EX_new"],
            },
            "p_L_old": c["p_L_old"],
            "p_L_new": c["p_L_new"],
            "p_E_old": c["p_E_old"],
            "p_E_new": c["p_E_new"],
            "p_X_old": c["p_X_old"],
            "p_X_new": c["p_X_new"],
            "technical_failures": c["tech"],
            "empirical_label": c["empirical_label"],
            "oracle_thresholds": c["thresholds"],
        }, ensure_ascii=False))
    write_text(REF / "CONTEXT_RATIONALES.jsonl", "\n".join(rat_lines) + "\n")
    write_text(REF / "EMPIRICAL_EVIDENCE.jsonl", "\n".join(ev_lines) + "\n")

    # Package B
    pv_lines = []
    scopes = {}
    hash_ok = True
    for c in cases:
        dest_old = BLIND / "prompts" / c["case_id"] / "old.txt"
        dest_new = BLIND / "prompts" / c["case_id"] / "new.txt"
        _, h_old = copy_artifact(c["old_src"], dest_old)
        _, h_new = copy_artifact(c["new_src"], dest_new)
        if sha256_file(dest_old) != h_old or sha256_file(dest_new) != h_new:
            hash_ok = False
        scopes[c["case_id"]] = c["artifact_scope"]
        pv_lines.append(json.dumps({
            "case_id": c["case_id"],
            "repository": c["repository"],
            "old_commit": c["old_commit"],
            "new_commit": c["new_commit"],
            "source_file": c["changed_prompt_file"],
            "old_prompt_path": f"prompts/{c['case_id']}/old.txt",
            "new_prompt_path": f"prompts/{c['case_id']}/new.txt",
            "old_sha256": h_old,
            "new_sha256": h_new,
            "artifact_metadata": {
                "artifact_type": "prompt",
                "available_context_schema": None,
                "available_model_metadata": None,
                "available_hyperparameters": None,
            },
        }, ensure_ascii=False))
    write_text(BLIND / "PROMPTVER_CASES.jsonl", "\n".join(pv_lines) + "\n")

    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    dist = {}
    for c in cases:
        dist[c["empirical_label"]] = dist.get(c["empirical_label"], 0) + 1
    conclusive_n = sum(1 for c in cases if c["conclusive"] == "YES")

    ref_files = [
        "EMPIRICAL_GROUND_TRUTH.csv",
        "CONTEXT_RATIONALES.jsonl",
        "EMPIRICAL_EVIDENCE.jsonl",
    ]
    ref_hashes = {name: sha256_file(REF / name) for name in ref_files}

    write_text(REF / "REFERENCE_MANIFEST.json", json.dumps({
        "created_at": created,
        "included_cohorts": ["CORE_18", "MINOR_EXTENSION_3", "TARGETED_BATCH1", "TARGETED_BATCH2"],
        "excluded_no_frozen_empirical_label": ["GPTME-01", "ZED-01"],
        "case_count": len(cases),
        "conclusive_count": conclusive_n,
        "label_distribution": dist,
        "oracle_versions": {
            "CORE_18": "V3 / EMPIRICAL_ORACLE_POLICY.md",
            "MINOR_EXTENSION_3": "V3 / EMPIRICAL_ORACLE_POLICY.md",
            "TARGETED_BATCH1": "TARGETED_ORACLE_FINAL.md",
            "TARGETED_BATCH2": "TARGETED_BATCH2_ORACLE_FINAL.md",
        },
        "source_files": [
            "EMPIRICAL_LABELS_V3.csv",
            "V3_CASE_SUMMARY.csv",
            "TARGETED_EMPIRICAL_LABELS.csv",
            "TARGETED_CASE_SUMMARY.csv",
            "TARGETED_BATCH2_EMPIRICAL_LABELS.csv",
            "TARGETED_BATCH2_CASE_SUMMARY.csv",
            "ARTIFACT_MANIFEST.csv",
            "TARGETED_WITNESS_FREEZE.json",
            "TARGETED_BATCH2_WITNESS_FREEZE.json",
            "WITNESS_SUITE_V3.md",
            "TARGETED_CANDIDATES.md",
            "TARGETED_BATCH2_CANDIDATES.md",
        ],
        "file_sha256": ref_hashes,
        "labels_frozen_before_promptver_inspection": True,
        "promptver_predictions_absent": True,
        "promptver_executed": False,
        "batch1_batch2_v1v2v3_unmodified": True,
        "batch2_labels_exact_match": True,
    }, indent=2) + "\n")

    # INPUT_MANIFEST — no forbidden evaluation vocabulary
    case_ids = [c["case_id"] for c in cases]
    prompt_hashes = {}
    for cid in case_ids:
        prompt_hashes[cid] = {
            "old": sha256_file(BLIND / "prompts" / cid / "old.txt"),
            "new": sha256_file(BLIND / "prompts" / cid / "new.txt"),
        }
    write_text(BLIND / "INPUT_MANIFEST.json", json.dumps({
        "created_at": created,
        "case_count": len(cases),
        "case_ids": case_ids,
        "source_cohort_counts": {
            "CORE_18": sum(1 for c in cases if c["source_cohort"] == "CORE_18"),
            "V3_SKILL_ADDITIONS": sum(1 for c in cases if c["source_cohort"] == "MINOR_EXTENSION_3"),
            "TARGETED_BATCH1": sum(1 for c in cases if c["source_cohort"] == "TARGETED_BATCH1"),
            "TARGETED_BATCH2": sum(1 for c in cases if c["source_cohort"] == "TARGETED_BATCH2"),
        },
        "artifact_paths": {
            cid: {"old": f"prompts/{cid}/old.txt", "new": f"prompts/{cid}/new.txt"} for cid in case_ids
        },
        "artifact_scope": scopes,
        "prompt_sha256": prompt_hashes,
        "cases_index": "PROMPTVER_CASES.jsonl",
        "ground_truth_absent": True,
        "behavioral_rates_absent": True,
        "rationale_files_absent": True,
        "promptver_not_run": True,
    }, indent=2) + "\n")

    # Leakage audit
    findings = []
    scanned = []
    for p in sorted(BLIND.rglob("*")):
        if not p.is_file():
            continue
        scanned.append(str(p.relative_to(ROOT)).replace("\\", "/"))
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = p.read_bytes().decode("utf-8", "replace")
        rel = str(p.relative_to(BLIND)).replace("\\", "/")
        in_prompt = rel.startswith("prompts/") and rel.endswith(".txt")
        for term in FORBIDDEN:
            for m in re.finditer(re.escape(term), text):
                line = text.count("\n", 0, m.start()) + 1
                kind = "historical_prompt_content" if in_prompt else "packaging_leakage"
                findings.append({
                    "file": rel,
                    "term": term,
                    "line": line,
                    "kind": kind,
                    "snippet": text[max(0, m.start() - 40): m.end() + 40].replace("\n", " "),
                })

    packaging = [f for f in findings if f["kind"] == "packaging_leakage"]
    status = "FAIL" if packaging else "PASS"
    audit_lines = [
        "# BLIND_INPUT_LEAKAGE_AUDIT",
        "",
        f"Scanned root: `evaluation/promptver_blind_input/`",
        f"Files scanned: {len(scanned)}",
        f"Status: **{status}**",
        "",
        "## Files scanned",
        "",
    ]
    for s in scanned:
        audit_lines.append(f"- `{s}`")
    audit_lines += ["", "## Occurrences", ""]
    if not findings:
        audit_lines.append("None.")
    else:
        audit_lines.append("| File | Term | Line | Classification | Snippet |")
        audit_lines.append("| --- | --- | ---: | --- | --- |")
        for fnd in findings:
            snip = fnd["snippet"].replace("|", "/")
            audit_lines.append(f"| `{fnd['file']}` | `{fnd['term']}` | {fnd['line']} | {fnd['kind']} | {snip} |")
    if packaging:
        audit_lines += ["", "Packaging leakage must be removed before use."]
    else:
        audit_lines += ["", "No packaging leakage. Historical prompt hits (if any) are left in place."]
    write_text(EVAL / "BLIND_INPUT_LEAKAGE_AUDIT.md", "\n".join(audit_lines) + "\n")

    report = [
        "# EVALUATION_FREEZE_REPORT",
        "",
        "PromptVer has **not** been executed. PromptVer predictions have **not** been inspected.",
        "Batch 1, Batch 2 empirical labels, V1/V2/V3, witnesses, thresholds, and OLD/NEW source artifacts were not modified.",
        "",
        f"Created: {created}",
        "",
        f"1. **Frozen reference cases:** {len(cases)}",
        f"2. **Empirical label distribution:** {dist}",
        f"3. **Blind PromptVer cases:** {len(cases)} (same IDs; no labels)",
        f"4. **Hash verification:** {'PASS' if hash_ok else 'FAIL'} (copied `old.txt`/`new.txt` SHA256 matches write-time digest)",
        "5. **Ground-truth / reference package:** `evaluation/frozen_reference/`",
        "6. **Blind PromptVer package:** `evaluation/promptver_blind_input/`",
        f"7. **Leakage audit:** {status} (`evaluation/BLIND_INPUT_LEAKAGE_AUDIT.md`)",
        "8. **PromptVer has NOT been executed.**",
        "9. **PromptVer predictions have NOT been inspected.**",
        "",
        "GPTME-01 and ZED-01 have extracted prompt artifacts but no frozen empirical label in V3; they are omitted from both packages.",
        "",
        "Batch 2 labels in `EMPIRICAL_GROUND_TRUTH.csv` match `TARGETED_BATCH2_EMPIRICAL_LABELS.csv` exactly (14 rows).",
        "",
        "**STOP. Do not run PromptVer.**",
        "",
    ]
    write_text(EVAL / "EVALUATION_FREEZE_REPORT.md", "\n".join(report))
    print("CASES", len(cases), "DIST", dist, "AUDIT", status, "HASH", hash_ok)


if __name__ == "__main__":
    main()
