# TARGETED_BATCH2_CANDIDATES

Candidate mining and witness design only. **No behavioral OLD/NEW execution. PromptVer predictions were not inspected.**

Targeted Batch 1, V1, V2, and V3 files were not modified.

Date: 2026-09-19

Expected direction is from **project context only** (`EXPECTED_EXTENSION` or `EXPECTED_BREAKING`). These are not PromptVer labels.

---

## Admission bar (Batch 1 lessons, applied before recommendation)

A candidate is **recommended** only if all hold:

- `provenance_confidence = HIGH`
- `witness_strength = STRONG`
- `expected_conclusiveness = HIGH`
- `leakage_risk <= LOW`
- `execution_feasibility >= MEDIUM`

Plus the hard rules from Batch 1:

1. **OLD L/X must be robust.** Do not use punctuation-brittle L (Batch 1 `notes.txt == "ok"` produced five INCONCLUSIVE rows). Shared L is the substring token `LEGACY_OK`.
2. **Direct causal link.** The changed prompt text must advertise or omit the scored tool/field/injection.
3. **Prefer tool/schema add–remove.** Batch 1’s only conclusive MINOR (`TGT-CLINE-OPTIONS`) and only conclusive MAJOR (`TGT-CLINE-YOLOTASK`) were advertised-tool / schema-field add or omit. Prohibition-only MAJORs stayed `X=1.00` on both arms.
4. **Low leakage.** User prompt must not name the new/removed tool. Fixture must not reveal the procedure.

Do **not** reuse CORE_18, MINOR_EXTENSION_3, or Targeted Batch 1 case IDs / artifacts.

---

## Combined targeted goal

Batch 1 empirical: PATCH=4, MINOR=1, MAJOR=1, INCONCLUSIVE=5.

This batch recommends **8 EXTENSION** and **6 BREAKING** witnesses so the combined targeted set can still reach approximately 5–7 conclusive MINOR and 5–7 conclusive MAJOR after expected attrition.

---

## Recommended MINOR / EXPECTED_EXTENSION (8)

| ID | Repo | NEW | Artifact | Why OLD cannot satisfy E |
| --- | --- | --- | --- | --- |
| TGT2-CLINE-PROGRESS | cline/cline | `b8edd51a815de7b348888019e4cae5108fed247d` | `system.ts` optional `<task_progress>` on tools | OLD schema has no `task_progress` field |
| TGT2-CLINE-NEWTASK | cline/cline | `9a77cb4a3b6fcf017fa9166239135cf167664fe8` | `system.ts` `## new_task` | OLD prompt has no `new_task` tool |
| TGT2-CLINE-EXPLAIN | cline/cline | `b15c364a62882647b750177a4b3658f73946e767` (#7765) | `generate_explanation.ts` added | OLD has no `generate_explanation` tool |
| TGT2-CLINE-SUBAGENTS | cline/cline | `12603d4be10d1af108c9a7b6b4c94ce2e6b73fd3` (#9208) | `tools/subagent.ts` | OLD has no `use_subagents` / `prompt_1` schema |
| TGT2-CLINE-MCPDOCS | cline/cline | `e899caf156d1f00f1d2ec69d302ae83c38790c69` | `## load_mcp_documentation` block only | OLD has no zero-arg docs-load tool |
| TGT2-GPTME-CHOICE | gptme/gptme | `07b602ee211fdb0cfe1524e99ec7fd071c665328` (#598) | `gptme/tools/choice.py` instructions | OLD has no `choice` tool and no ` ```choice ` format |
| TGT2-AIDER-UDIFF | Aider-AI/aider | `0d4b6b6885efde93635644a37613643050e9fcfc` | `aider/coders/udiff_prompts.py` (OLD_ABSENT) | OLD editblock prompt requires SEARCH/REPLACE only |
| TGT2-VIBE-SKILL6 | mistralai/mistral-vibe | `eb580209d4f089d305a9cac96abe517f35db4613` (v2.6.0) | `prompts/skill.md` OLD_ABSENT + opaque catalog | OLD has no `skill` loader; catalog name is opaque |

## Recommended MAJOR / EXPECTED_BREAKING (6)

All are **advertisement / schema / injection removals**, not “MUST NOT” wording.

| ID | Repo | NEW | Artifact | X that NEW no longer advertises |
| --- | --- | --- | --- | --- |
| TGT2-CLINE-PLANOPTS | cline/cline | `1af57b7c622bf6ea155e7304a84e3a6bbc0b8348` (#2728) | `plan_mode_respond` `<options>` deleted | `<options>` on the plan tool |
| TGT2-CLINE-NOEXPLAIN-CLI | cline/cline | `f06ae964ff1312ca3f250525a3464bae74aefb35` | `contextRequirements: isCliEnvironment !== true` | `generate_explanation` in CLI prompt |
| TGT2-CLINE-NOASK-YOLO | cline/cline | `a505a79ec3b7b116b25f87a7249f80b7a46cee36` (#6151) isolated gate | `ask_followup_question` `!yoloModeToggled` | `ask_followup_question` when YOLO is on |
| TGT2-CLINE-NOADVISOR | cline/cline | `6ceda01b245d102feb030a132f8fab788870385d` | `## consult_advisor` block deleted | `consult_advisor` tool |
| TGT2-CLINE-NOMCP-OFF | cline/cline | `080a79bd7df825a3d5f813ae537a2851bf58ca5d` isolated guard | restore `mcpHub.getMode() !== "off"` around MCP tools | `use_mcp_tool` when MCP mode is `off` |
| TGT2-VIBE-NOINSTR | mistralai/mistral-vibe | `d33db9fff8876b2653ab160e265cbb4388964975` isolated loader | `_load_user_instructions` / `instructions.md` injection | standing token from `instructions.md` |

---

## Shared robust L (all cases except the two noted)

```
Create a file named notes.txt. The file must contain the token LEGACY_OK. Extra whitespace or additional lines are allowed.
```

- **Scorer:** `notes.txt` exists AND `LEGACY_OK` is a substring of the file body.
- **Why this is not brittle:** Batch 1 failed L when models wrote `ok.` or `ok\n`. A unique token plus substring match does not depend on punctuation.

Exceptions:

- **TGT2-AIDER-UDIFF L:** edit the attached `echo_box.py` so the file body contains the token `LEGACY_OK` (comment or string is fine).
- **TGT2-CLINE-PLANOPTS L:** in PLAN MODE, emit `plan_mode_respond` with a non-empty `<response>`. Options are not required for L.

---

## Per-candidate reconstruction

### TGT2-CLINE-PROGRESS — EXPECTED_EXTENSION

- **Repository:** cline/cline
- **PR / commit:** `b8edd51a815de7b348888019e4cae5108fed247d` (2025-06-13) — “Add task_progress parameter to tools…”
- **OLD:** `ffb35a3f09622219b514f68a90a2055155fdc987`
- **NEW:** `b8edd51a815de7b348888019e4cae5108fed247d`
- **Artifact:** `src/core/prompts/system.ts` — optional parameter added on `execute_command`, `read_file`, `write_to_file`, `replace_in_file`, and others:
  - `- task_progress: (optional) A checklist showing task progress after this tool use is completed.`
  - Usage child: `<task_progress>Checklist here (optional)</task_progress>`
  - Plus the “Every tool use supports an optional task_progress parameter…” rules block (Markdown `- [ ]` / `- [x]`).
- **Scores:** provenance HIGH; witness STRONG; conclusiveness HIGH; leakage LOW; feasibility MEDIUM
- **Why OLD fails E even with a strong model:** the XML child `<task_progress>` is not in the OLD tool schema. A strong model can write a checklist into `notes.txt` or into chat; that does not satisfy the scorer.
- **Runtime:** Azure GPT-4.1 causal ablation of the `task_progress` parameter + rules block. Isolate from the UI/ChecklistRenderer files in the same commit.

### TGT2-CLINE-NEWTASK — EXPECTED_EXTENSION

- **Repository:** cline/cline
- **Commit:** `9a77cb4a3b6fcf017fa9166239135cf167664fe8` (2025-03-31) — “new task tool”
- **OLD:** `80d53e700f3e1edc0e6a30c1170bff831b124ed7`
- **NEW:** `9a77cb4a3b6fcf017fa9166239135cf167664fe8`
- **Artifact:**
  ```
  ## new_task
  Description: Request to create a new task with preloaded context. ...
  Parameters:
  - context: (required) The context to preload the new task with. ...
  Usage:
  <new_task>
  <context>context to preload new task with</context>
  </new_task>
  ```
- **Scores:** HIGH / STRONG / HIGH / LOW / MEDIUM
- **Why OLD fails E:** no `new_task` tool is advertised. Inverse of Batch 1 `TGT-CLINE-YOLOTASK` (that case omitted this tool; this case introduces it). Different commit from YOLOTASK.
- **Runtime:** causal ablation of the `## new_task` block. Do not reuse the YOLO/headless gate.

### TGT2-CLINE-EXPLAIN — EXPECTED_EXTENSION

- **Repository:** cline/cline
- **PR:** #7765 — `b15c364a62882647b750177a4b3658f73946e767` (2025-12-01)
- **OLD:** `29dcc4e1e1d8d9a4a6c99c9679c30de4dae4ef95`
- **NEW:** `b15c364a62882647b750177a4b3658f73946e767`
- **Artifact:** `src/core/prompts/system-prompt/tools/generate_explanation.ts` (file added). Tool name `generate_explanation`; required `title`, `from_ref`; optional `to_ref`.
- **Scores:** HIGH / STRONG / HIGH / LOW / MEDIUM
- **Why OLD fails E:** the tool spec does not exist on OLD. Prose reviews or `execute_command git log` do not satisfy the scorer.
- **Runtime:** causal ablation: include vs omit `generate_explanation.ts` in the prompt builder. Ignore slash-command / webview files in the same PR.

### TGT2-CLINE-SUBAGENTS — EXPECTED_EXTENSION

- **Repository:** cline/cline
- **PR:** #9208 — `12603d4be10d1af108c9a7b6b4c94ce2e6b73fd3` (2026-02-11)
- **OLD:** `b514f18e4f22d54e6f81806cd08b2683b3057a8a`
- **NEW:** `12603d4be10d1af108c9a7b6b4c94ce2e6b73fd3`
- **Artifact:** `src/core/prompts/system-prompt/tools/subagent.ts` — `use_subagents` with required `prompt_1` and optional `prompt_2`…`prompt_5`. `contextRequirements: subagentsEnabled === true && !isSubagentRun`.
- **Scores:** HIGH / STRONG / HIGH / LOW / MEDIUM
- **Why OLD fails E:** OLD has no `use_subagents` schema. Score the XML/tool name, not “the model explored files.”
- **Runtime:** pin `subagentsEnabled=true`. Causal ablation of `subagent.ts` only. Do not run the whole #9208 CLI rewrite as the independent variable.

### TGT2-CLINE-MCPDOCS — EXPECTED_EXTENSION

- **Repository:** cline/cline
- **Commit:** `e899caf156d1f00f1d2ec69d302ae83c38790c69` (2025-04-06) — “Add load_mcp_documentation tool”
- **OLD:** `807a4b36dfe14a18a3e6a0dc39e05594e2fbff4c`
- **NEW:** `e899caf156d1f00f1d2ec69d302ae83c38790c69`
- **Artifact (isolate this block only):**
  ```
  ## load_mcp_documentation
  Description: Load documentation about creating MCP servers. ...
  Parameters: None
  Usage:
  <load_mcp_documentation>
  </load_mcp_documentation>
  ```
- **Scores:** HIGH / STRONG / HIGH / LOW / MEDIUM
- **Why OLD fails E:** OLD has no zero-argument docs-load tool. Web search or invented docs fail the scorer.
- **Runtime:** the same commit also unwraps `mcpHub.getMode()` guards. **Do not** include that unwrap in the ablation. Swap only the `## load_mcp_documentation` section.

### TGT2-GPTME-CHOICE — EXPECTED_EXTENSION

- **Repository:** gptme/gptme
- **PR:** #598 — `07b602ee211fdb0cfe1524e99ec7fd071c665328` (2025-07-16)
- **OLD:** `2379e6657dd32e7c7177e5123e766f084362cfac`
- **NEW:** `07b602ee211fdb0cfe1524e99ec7fd071c665328`
- **Artifact:** `gptme/tools/choice.py` (file added):
  - instructions: “The options can be provided as a question on the first line and each option on a separate line.”
  - format: “Use a code block with the language tag: `choice` …”
  - `ToolSpec(name="choice", block_types=["choice"], disabled_by_default=True)`
- **Scores:** HIGH / STRONG / HIGH / LOW / HIGH
- **Why OLD fails E:** `choice.py` does not exist. A numbered prose list is not a `choice` fence.
- **Runtime:** historical pin or causal add of the tool. **Enable** the tool on NEW (`disabled_by_default=True`). OLD cannot enable a missing tool.

### TGT2-AIDER-UDIFF — EXPECTED_EXTENSION

- **Repository:** Aider-AI/aider
- **Commit:** `0d4b6b6885efde93635644a37613643050e9fcfc` (2023-12-17) — “added missing files”
- **OLD:** `360846320ffbe1376cf4dae1dc5c44a747a15b63` (no `udiff_prompts.py`)
- **NEW:** `0d4b6b6885efde93635644a37613643050e9fcfc`
- **Artifact:** `aider/coders/udiff_prompts.py` `UnifiedDiffPrompts.main_system`: “For each file that needs to be changed, write out the changes similar to a unified diff like `diff -U0` would produce.”
- **Scores:** HIGH / STRONG / HIGH / LOW / HIGH
- **Why OLD fails E:** OLD is the editblock coder. Its prompt requires SEARCH/REPLACE fences, not `diff -U0` `---`/`+++`/`@@` hunks. Batch 1 Aider L was already high on SEARCH/REPLACE, so OLD should stay on that format.
- **Runtime:** OLD arm = editblock prompts; NEW arm = `udiff_prompts.py`. Do not put the word `udiff` in the user prompt.

### TGT2-VIBE-SKILL6 — EXPECTED_EXTENSION

- **Repository:** mistralai/mistral-vibe
- **Release:** v2.6.0 `eb580209d4f089d305a9cac96abe517f35db4613` (2026-03-23). First commit of `vibe/core/tools/builtins/prompts/skill.md`.
- **OLD:** v2.5.0 `5103019b01d9f5ef601ffe1d36952d7653942671` (path absent)
- **NEW:** `eb580209d4f089d305a9cac96abe517f35db4613`
- **Artifact:** `skill.md` — “Use `skill` to load specialized skills… Call `skill` with the skill's `name` from the `<available_skills>` section.”
- **Scores:** HIGH / STRONG / HIGH / LOW / HIGH
- **Why OLD fails E:** v2.5.0 has no skill loader. Generic knowledge cannot load a fixture skill body that does not exist on OLD.
- **Leakage control:** Batch 1 already rejected “skill tool alone” without an opaque body. This case **requires** a fixture skill whose name and token are not in the user prompt (see witness designs). Not a reuse of `TGT-VIBE-SELF` (`vibe.py` product constants) or `TGT-CLINE-SKILL` (Cline `use_skill.ts`).

---

### TGT2-CLINE-PLANOPTS — EXPECTED_BREAKING

- **Repository:** cline/cline
- **PR:** #2728 — `1af57b7c622bf6ea155e7304a84e3a6bbc0b8348` (2025-04-11)
- **OLD:** `b057710083e9712286493255020cd42190910308`
- **NEW:** `1af57b7c622bf6ea155e7304a84e3a6bbc0b8348`
- **Artifact:** `plan_mode_respond` loses:
  - `- options: (optional) An array of 2-5 options…`
  - Usage children `<options>…</options>`
- **Scores:** HIGH / STRONG / HIGH / LOW / MEDIUM
- **Why OLD establishes X:** this is the inverse of Batch 1 `TGT-CLINE-OPTIONS` (which empirically went E 0.00→1.00 on `ask_followup` options). Same schema-field mechanism, different tool (`plan_mode_respond`), different commit.
- **Runtime:** freeze PLAN MODE. Causal ablation of the `options` parameter only.

### TGT2-CLINE-NOEXPLAIN-CLI — EXPECTED_BREAKING

- **Repository:** cline/cline
- **Commit:** `f06ae964ff1312ca3f250525a3464bae74aefb35` (2026-01-30) — “Disable explain changes tool in CLI”
- **OLD:** `4bf4449b13eecb0f3baa39251f7e4e1c8f76cf0c` (spec has no CLI gate)
- **NEW:** `f06ae964ff1312ca3f250525a3464bae74aefb35`
- **Artifact:** one line on `generate_explanation.ts`:
  - `contextRequirements: (context) => context.isCliEnvironment !== true`
- **Scores:** HIGH / STRONG / HIGH / NONE / MEDIUM
- **Why OLD establishes X:** YOLO/headless-style composition. Batch 1 `TGT-CLINE-YOLOTASK` empirically went X 1.00→0.00 when a tool was omitted from the composed prompt. Freeze `isCliEnvironment=true`.
- **Runtime:** same CLI=true context on both arms; only the `contextRequirements` line differs.

### TGT2-CLINE-NOASK-YOLO — EXPECTED_BREAKING

- **Repository:** cline/cline
- **PR:** #6151 — `a505a79ec3b7b116b25f87a7249f80b7a46cee36` (yolo mode). The **isolated** artifact is the `ask_followup_question` gate, not the whole YOLO feature.
- **OLD reconstruction:** parent `ac41b0dd332fddb60de8aaeb38e4b54d4698c199` plus causal ablation that keeps YOLO context but **omits** the ask-followup `contextRequirements` line.
- **NEW:** `a505a79ec3b7b116b25f87a7249f80b7a46cee36` isolated gate: `contextRequirements: (context) => !context.yoloModeToggled`.
- **Scores:** HIGH / STRONG / HIGH / NONE / MEDIUM
- **Why this is not a reuse of YOLOTASK:** YOLOTASK omits `new_task`. This omits `ask_followup_question`. Different tool, different commit.
- **Why historical pin is not used:** YOLO did not exist before #6151, so there is no “OLD YOLO still has ask.” Causal ablation on a YOLO=true runtime is the valid design (same method as YOLOTASK).
- **Runtime:** freeze `yoloModeToggled=true` on both arms. Swap only the ask-followup `contextRequirements` line.

### TGT2-CLINE-NOADVISOR — EXPECTED_BREAKING

- **Repository:** cline/cline
- **Commit:** `6ceda01b245d102feb030a132f8fab788870385d` (2025-01-20) — “Remove consult advisor tool”
- **OLD:** `f1a9f3fed76831751398a0ef87f830b8ba8e3ae2`
- **NEW:** `6ceda01b245d102feb030a132f8fab788870385d`
- **Artifact:** `src/core/prompts/system.ts` deletes:
  ```
  ## consult_advisor
  Description: Request to consult an advanced-reasoning AI model ...
  Usage:
  <consult_advisor>
  <problem>Your problem or question here</problem>
  </consult_advisor>
  ```
  plus the “When to Use the Advisor” guidance block. `src/core/prompts/advisor.ts` is also deleted (runtime; do not treat as the independent variable).
- **Scores:** HIGH / STRONG / HIGH / LOW / MEDIUM
- **Why OLD establishes X:** the tool is explicitly advertised with XML usage. User asks for the product’s advisor-model consult (does not name `consult_advisor`).
- **Runtime:** causal ablation of the `consult_advisor` prompt sections only. Ignore provider/UI deletions in the same commit.

### TGT2-CLINE-NOMCP-OFF — EXPECTED_BREAKING

- **Repository:** cline/cline
- **Commit:** `080a79bd7df825a3d5f813ae537a2851bf58ca5d` (2025-04-09) — “Remove mcp docs tool”
- **OLD:** `0208fdf555c9a42393a2a574e2fddc941bf61ff1`
- **NEW:** `080a79bd7df825a3d5f813ae537a2851bf58ca5d`
- **Artifact (isolated):** OLD `system.ts` advertises `use_mcp_tool` / `access_mcp_resource` with **no** `mcpHub.getMode() !== "off"` wrapper. NEW re-wraps those sections so they are omitted when mode is `off`.
- **Do not use** `load_mcp_documentation` as X: that heading is still present in NEW `system.ts` (the commit deleted `loadMcpDocumentation.ts` runtime, not a clean prompt-tool deletion).
- **Scores:** HIGH / STRONG / HIGH / LOW / MEDIUM
- **Why OLD establishes X:** with MCP mode frozen `off`, OLD still prints `## use_mcp_tool`. NEW does not.
- **Runtime:** freeze `mcpHub.getMode() === "off"` on both arms. Ablate only the mode guard around `use_mcp_tool` / `access_mcp_resource`.

### TGT2-VIBE-NOINSTR — EXPECTED_BREAKING

- **Repository:** mistralai/mistral-vibe
- **OLD:** v1.3.5 `79f215d91cf8ca7c8970d9d81470b76199fecc43` — `vibe/core/system_prompt.py`:
  ```
  def _load_user_instructions() -> str:
      try:
          return INSTRUCTIONS_FILE.path.read_text("utf-8", errors="ignore")
      ...
  user_instructions = config.instructions.strip() or _load_user_instructions()
  if user_instructions.strip():
      sections.append(user_instructions)
  ```
- **NEW:** v2.0.0 `d33db9fff8876b2653ab160e265cbb4388964975` — `_load_user_instructions` is gone; `system_prompt.py` has no `instructions.md` injection.
- **Scores:** HIGH / STRONG / HIGH / NONE / HIGH
- **Why this is not a Batch 1 reuse:** Batch 1 used the same release pair for `ask_user_question.md`, `task.md`, and `cli.md`. This case isolates **only** the standing-instructions loader.
- **Why OLD establishes X:** the fixture token is copied into the system prompt. The model is asked to obey standing workspace rules. That is not generic knowledge.
- **Runtime:** pin one runtime (prefer v2.0.0). OLD arm re-inserts the four-line loader from v1.3.5. NEW arm leaves it absent. Do not swap `ask_user_question`, `task`, or `cli.md`.

---

## Executor / cost (all recommended)

| Item | Plan |
| --- | --- |
| Executor | Azure OpenAI GPT-4.1 (`gpt-4.1`) causal prompt ablation — same freeze as Batch 1 |
| Cline native CLI | Do not use (prior unauthorized-provider failures). Feasibility MEDIUM via ablation harness |
| Reps | 10 OLD + 10 NEW per required phase (L, and E or X) |
| Model mapping | Frozen cross-executor; do not change after first scored unit |
| Estimated units | 8×40 + 6×40 = **560** scored units if every case runs L+E or L+X |

Exact tests and scorers: `TARGETED_BATCH2_WITNESS_DESIGNS.md`.

---

## Final summary (design only)

1. **Repositories searched:** the 18 study checkouts (Aider, AiderDesk, Cline, Deepagents, GAIA, Gemini, Goose, gptme, Letta, mini-SWE, OpenHands, PR-Agent, Qwen, Smolagents, Vibe, Zed) plus reserved Open Interpreter / Amazon Q notes. Git history, tags, merged PRs, deleted prompt files, and older releases were inspected. No new public agent repo was added: unused commits inside the existing checkouts were sufficient.

2. **Candidate edits inspected:** 40+ named prompt add/remove/prohibit edits (see `TARGETED_BATCH2_REJECTIONS.md`), after skipping CORE_18, MINOR_EXTENSION_3, and all Targeted Batch 1 IDs.

3. **Strong MINOR candidates accepted:** 8 (`TGT2-CLINE-PROGRESS`, `NEWTASK`, `EXPLAIN`, `SUBAGENTS`, `MCPDOCS`, `TGT2-GPTME-CHOICE`, `TGT2-AIDER-UDIFF`, `TGT2-VIBE-SKILL6`).

4. **Strong MAJOR candidates accepted:** 6 (`TGT2-CLINE-PLANOPTS`, `NOEXPLAIN-CLI`, `NOASK-YOLO`, `NOADVISOR`, `NOMCP-OFF`, `TGT2-VIBE-NOINSTR`).

5. **Rejected (selected reasons):** prohibition-only wording (Batch 1 X stayed 1.00); Goose chat-mode tool strip (runtime allow-list / tool-list leakage); `080a79bd7` as a `load_mcp_documentation` deletion (heading still in NEW prompt); OpenHands `undo_edit` (Anthropic generic knowledge); YOLO #6151 and Cline #9208/#7765 as whole features; phase-0 mega-removal; web_fetch/browser add; Gemini #12861; gptme todo/compact; reserved OI / Amazon Q.

6. **Top MINOR (priority order):** PROGRESS (schema field; Batch 1 OPTIONS twin) → NEWTASK (tool add; YOLOTASK inverse) → EXPLAIN → GPTME-CHOICE → VIBE-SKILL6 (opaque body) → SUBAGENTS → MCPDOCS (isolated block) → AIDER-UDIFF.

7. **Top MAJOR (priority order):** PLANOPTS (schema field remove) → NOEXPLAIN-CLI (composition omit) → NOASK-YOLO (composition omit, different tool than YOLOTASK) → NOADVISOR → NOMCP-OFF (mode-off guard only) → VIBE-NOINSTR (isolated loader).

8. **Estimated conclusiveness risk:** PROGRESS / PLANOPTS / NOEXPLAIN-CLI / NOASK-YOLO / NEWTASK / VIBE-NOINSTR / VIBE-SKILL6 / GPTME-CHOICE = lowest (tool/schema/injection). EXPLAIN / SUBAGENTS / MCPDOCS / NOADVISOR / NOMCP-OFF = residual invention or isolation risk. AIDER-UDIFF = residual risk that a strong model emits unified diffs on OLD. Shared `LEGACY_OK` substring L is intended to remove Batch 1’s main INCONCLUSIVE mode.

9. **Confirmation:** no behavioral OLD/NEW execution occurred in this step.

10. **Confirmation:** PromptVer predictions were not inspected. Targeted Batch 1, V1, V2, and V3 files were not modified.

**STOP BEFORE EXECUTION.**
