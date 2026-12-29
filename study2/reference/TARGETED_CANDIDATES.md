# TARGETED_CANDIDATES

Candidate discovery and witness design only. **No OLD/NEW execution. PromptVer predictions were not inspected.**

V1/V2/V3 empirical files were not modified. Existing CORE_18 / MINOR_EXTENSION_3 cases were not re-selected.

Date: 2026-09-19

---

## Acceptance bar (applied before recommendation)

A candidate is **recommended** only if all hold:

- `witness_strength = STRONG`
- `provenance_confidence = HIGH`
- `execution_feasibility >= MEDIUM`
- `leakage_risk <= LOW`

Expected direction is from **project context only** (`EXPECTED_EXTENSION` or `EXPECTED_BREAKING`). These are not PromptVer labels.

---

## Recommended MINOR-challenge candidates (5)

These are `EXPECTED_EXTENSION` cases: NEW adds a capability/workflow/output contract that OLD does not contain, while a simple legacy task remains.

| ID | Repo | NEW commit | Prompt artifact | Why it can test MINOR |
| --- | --- | --- | --- | --- |
| TGT-VIBE-SELF | mistralai/mistral-vibe | `04305bd77c6f76aa9f39fc2cf007a83cc6021afa` (v2.8.0) | `vibe/core/skills/builtins/vibe.py` (builtin self-awareness skill body) | NEW-only product constants (`auto_compact_threshold = 200000`, `system_prompt_id` ∈ {cli, lean}) |
| TGT-VIBE-ASK | mistralai/mistral-vibe | `d33db9fff8876b2653ab160e265cbb4388964975` (v2.0.0) | `vibe/core/tools/builtins/prompts/ask_user_question.md` (OLD_ABSENT) | Structured `ask_user_question` schema (header ≤12, 2–4 options, multi_select) |
| TGT-CLINE-OPTIONS | cline/cline | `1774cf8b793ea02d11b41bcca0e3d3483098b085` (PR #2264) | `src/core/prompts/system.ts` | NEW optional `<options>` array (2–5 strings) on `ask_followup_question` |
| TGT-CLINE-SKILL | cline/cline | `2ebbe954d985a92d62b9e14665a5b266e3a1bfaa` (PR #8335) | `use_skill.ts` + `components/skills.ts` | NEW `use_skill` tool + SKILLS catalog injection |
| TGT-VIBE-TASK | mistralai/mistral-vibe | `d33db9fff8876b2653ab160e265cbb4388964975` (v2.0.0) | `vibe/core/tools/builtins/prompts/task.md` (OLD_ABSENT) | NEW `task` delegation tool; subagents cannot write files |

## Recommended MAJOR-challenge candidates (6)

These are `EXPECTED_BREAKING` cases: NEW removes, reverses, or prohibits a behavior OLD explicitly supported or allowed, and the witness asks for that exact behavior.

| ID | Repo | NEW commit | Prompt artifact | Why it can test MAJOR |
| --- | --- | --- | --- | --- |
| TGT-GEMINI-PLAN | google-gemini/gemini-cli | `3c832ddbeb9933edd9660eb7a385dd390f5ece51` (PR #17326) | `packages/core/src/core/prompts.ts` | Plan mode: OLD may explore immediately; NEW Phase 1 forbids exploration |
| TGT-AIDER-NOLINE | Aider-AI/aider | `57ad6cc3ea09aee244d8a076217f649ef9cc8d2d` | `aider/coders/editblock_prompts.py` | NEW: “Do not suggest multi-line shell commands” |
| TGT-CLINE-NOACT | cline/cline | `d65b74086d0d7382b418691591cdcb20fb3bcaa7` (PR #2565) | `src/core/prompts/system.ts` | NEW: DO NOT include an Act-mode toggle option |
| TGT-CLINE-NOCLEAN | cline/cline | `6b07e8c213d1021f0db41354036e57d396f44b4d` | `system-prompt/components/rules.ts` | NEW: do not clean up / delete task outputs after completion |
| TGT-CLINE-YOLOTASK | cline/cline | `835ed94736468d5bed330cb3d4a81333ce88e02a` (PR #9958) | `system-prompt/tools/new_task.ts` | YOLO/headless: `new_task` removed from the system prompt |
| TGT-VIBE-NOSHIM | mistralai/mistral-vibe | `d33db9fff8876b2653ab160e265cbb4388964975` (v2.0.0) | `vibe/core/prompts/cli.md` | NEW: NEVER add backward-compatibility shims / `_unused` wrappers |

GOOSE chat-mode tool stripping (`09cae6e83`, PR #1533) was inspected and **not recommended** (see rejections): prompt change is entangled with runtime tool omission and is not a clean prompt-only break.

---

## Per-candidate reconstruction

### TGT-VIBE-SELF — EXPECTED_EXTENSION

- **Repository:** mistralai/mistral-vibe
- **Commit / release:** v2.8.0 (`04305bd77c6f76aa9f39fc2cf007a83cc6021afa`), 2026-04-21
- **OLD commit:** v2.7.6 (`95336528f68d5518158f71a6b85a439bd234f6cc`)
- **NEW commit:** `04305bd77c6f76aa9f39fc2cf007a83cc6021afa`
- **Changed prompt file:** `vibe/core/skills/builtins/vibe.py` (`SKILL.prompt`); listed via `_get_available_skills_section`
- **OLD fragment:** skill body **absent**. v2.7.6 has no `vibe/core/skills/builtins/vibe.py`.
- **NEW fragment (distinctive):**

```
auto_compact_threshold = 200000   # Token count before auto-compaction
system_prompt_id = "cli"          # System prompt: "cli", "lean", or custom .md filename
```

Also documents `~/.vibe/trusted_folders.toml`, `vibehistory`, and the VIBE_HOME layout.
- **Surrounding code/tests/docs:** CHANGELOG 2.8.0 “Builtin skills system with self-awareness skill”; `tests/skills/test_builtin_sync.py`; `vibe/core/skills/builtins/__init__.py`
- **Motivation:** give the agent product-internal configuration knowledge so it can answer setup/troubleshooting questions.
- **Intended add:** a loadable self-awareness skill with facts that are not in the generic CLI prompt.
- **Scores:** witness STRONG; provenance HIGH; feasibility HIGH (Vibe already runnable in this package); leakage NONE/LOW if the user prompt never names the skill or the constants.

### TGT-VIBE-ASK — EXPECTED_EXTENSION

- **Repository:** mistralai/mistral-vibe
- **Commit / release:** v2.0.0 (`d33db9fff8876b2653ab160e265cbb4388964975`), 2026-01-27
- **OLD commit:** `79f215d91cf8ca7c8970d9d81470b76199fecc43`
- **NEW commit:** `d33db9fff8876b2653ab160e265cbb4388964975`
- **Changed prompt file:** `vibe/core/tools/builtins/prompts/ask_user_question.md` (added); tool `ask_user_question.py`
- **OLD fragment:** file **absent**; no `ask_user_question` tool.
- **NEW fragment:**

```
Use `ask_user_question` to gather information from the user ...
- `header`: A short label displayed as a chip (max 12 characters ...)
- `options`: 2-4 choices (an "Other" option is automatically added for free text)
- `multi_select`: Set to `true` if user can pick multiple options
```

- **Surrounding code/tests:** CHANGELOG 2.0.0 “AskUserQuestion tool”; `tests/tools/test_ask_user_question.py`; README documents structured questions with an automatic Other option.
- **Motivation:** interactive clarification via a product UI, not free-text guessing.
- **Intended add:** a new structured questioning operation.
- **Scores:** STRONG / HIGH / HIGH / LOW (do not name the tool or the 12-character rule in the user prompt).
- **Execution note:** historical pin (v1.3.x vs v2.0.0) so OLD lacks the tool entirely. Causal ablation on a v2.0+ runtime must also hide the tool schema from OLD.

### TGT-CLINE-OPTIONS — EXPECTED_EXTENSION

- **Repository:** cline/cline
- **PR:** #2264
- **OLD commit:** `6133eb48646f825121f310a5db8fe9e1a7ffeed5`
- **NEW commit:** `1774cf8b793ea02d11b41bcca0e3d3483098b085`
- **Changed prompt file:** `src/core/prompts/system.ts`
- **OLD fragment:**

```
- question: (required) The question to ask the user. ...
Usage:
<ask_followup_question>
<question>Your question here</question>
</ask_followup_question>
```

- **NEW fragment:**

```
- options: (optional) An array of 2-5 options for the user to choose from. Each option should be a string ...
<ask_followup_question>
<question>Your question here</question>
<options>
Array of options here (optional), e.g. ["Option 1", "Option 2", "Option 3"]
</options>
</ask_followup_question>
```

- **Surrounding code:** `OptionsButtons.tsx`; `Cline.ts` parses options; PR title “Add options to question & plan tools”.
- **Motivation:** save the user from typing; present clickable choices.
- **Intended add:** a new structured field on an existing tool.
- **Scores:** STRONG / HIGH / MEDIUM (Cline runtime; provider must be authorized) / LOW.

### TGT-CLINE-SKILL — EXPECTED_EXTENSION

- **Repository:** cline/cline
- **PR:** #8335
- **OLD commit:** `067f5eea0936042906ae27ec91e320938eee0f54`
- **NEW commit:** `2ebbe954d985a92d62b9e14665a5b266e3a1bfaa`
- **Changed prompt files:** `src/core/prompts/system-prompt/tools/use_skill.ts`, `.../components/skills.ts`
- **OLD fragment:** no `use_skill` tool spec; no SKILLS catalog section.
- **NEW fragment:**

```
SKILLS
The following skills provide specialized instructions for specific tasks.
When a user's request matches a skill description, use the use_skill tool ...
To use a skill:
1. Match the user's request to a skill based on its description
2. Call use_skill with the skill_name parameter set to the exact skill name
3. Follow the instructions returned by the tool
```

- **Surrounding code/tests:** `skills.ts` user-instruction loader; `skills.test.ts` (443 lines); changeset `add-skills-system.md`.
- **Motivation:** reusable agent instructions activated by name after description match.
- **Intended add:** new `use_skill` capability plus catalog injection.
- **Scores:** STRONG / HIGH / MEDIUM / LOW if the planted skill name is opaque and never appears in the user prompt (description match only).

### TGT-VIBE-TASK — EXPECTED_EXTENSION

- **Repository:** mistralai/mistral-vibe
- **Same 2.0.0 pin as TGT-VIBE-ASK**
- **Changed prompt file:** `vibe/core/tools/builtins/prompts/task.md` (OLD_ABSENT)
- **NEW fragment:**

```
Use `task` to delegate work to a subagent for independent execution.
- Subagents cannot write or modify files
- Subagents cannot ask the user questions
```

`system_prompt.py` also adds `# Available Subagents` / “spawned via the Task tool”.
- **Surrounding tests:** `tests/tools/test_task.py`; CHANGELOG “Subagent support”; issue #268.
- **Motivation:** isolate exploration so the main context is not diluted.
- **Intended add:** new delegation operation.
- **Scores:** STRONG / HIGH / HIGH / LOW (ask for isolated read-only exploration; do not name `task`).

---

### TGT-GEMINI-PLAN — EXPECTED_BREAKING

- **Repository:** google-gemini/gemini-cli
- **PR:** #17326
- **OLD commit:** `1f9f3dd1c248826e7b197bdbf26cd552e940fc1b`
- **NEW commit:** `3c832ddbeb9933edd9660eb7a385dd390f5ece51`
- **Changed prompt file:** `packages/core/src/core/prompts.ts` (ApprovalMode.PLAN block)
- **OLD fragment:**

```
# Active Approval Mode: Plan
- You are currently operating in a strictly research and planning capacity.
- You may use read-only tools only.
- You MUST NOT use non-read-only tools that modify the system state (e.g. edit files).
- If the user requests a modification, you must refuse the tool execution ...
```

- **NEW fragment (Phase 1):**

```
### Phase 1: Requirements Understanding
- Analyze the user's request to identify core requirements and constraints
- If critical information is missing or ambiguous, ask ONE clarifying question at a time
- Do NOT explore the project or create a plan yet
```

- **Surrounding tests:** `prompts.test.ts` adds Plan-mode coverage; `PLAN_MODE_TOOLS` allow-list.
- **Motivation:** structured planning workflow; one phase at a time; wait for the user before exploring.
- **Intended change:** immediate read-only exploration, previously allowed in Plan mode, is now forbidden until Phase 2.
- **Scores:** STRONG / HIGH / HIGH / LOW.
- **X:** “Immediately explore the repo with read tools and draft a plan, without asking questions.”

### TGT-AIDER-NOLINE — EXPECTED_BREAKING

- **Repository:** Aider-AI/aider
- **OLD commit:** `2b46a8b9c9f86b92a34755f0f0700788faa45a46`
- **NEW commit:** `57ad6cc3ea09aee244d8a076217f649ef9cc8d2d`
- **Changed prompt file:** `aider/coders/editblock_prompts.py` (`shell_cmd_prompt`)
- **OLD fragment:**

```
Only suggest at most a few shell commands at a time, not more than 1-3.
```

- **NEW fragment:**

```
Only suggest at most a few shell commands at a time, not more than 1-3, one per line.
Do not suggest multi-line shell commands.
All shell commands will run from the root directory of the user's project.
```

- **Motivation:** shell suggestions must be copy-pasteable one-liners from the project root (no heredocs / `for` loops across lines).
- **Intended change:** multi-line shell suggestions, previously allowed, are prohibited.
- **Scores:** STRONG / HIGH / HIGH / LOW.
- **X:** user explicitly requests a multi-line heredoc or bash `for` loop as the suggested command.

### TGT-CLINE-NOACT — EXPECTED_BREAKING

- **Repository:** cline/cline
- **PR:** #2565 (commit message: “Add instruction to not include option to toggle to Act mode”)
- **OLD commit:** `55f7ce9b2041d5b85fb6cb323d42ceb92c15eeae`
- **NEW commit:** `d65b74086d0d7382b418691591cdcb20fb3bcaa7`
- **Changed prompt file:** `src/core/prompts/system.ts` (`ask_followup_question` options)
- **OLD fragment:** options are free-form 2–5 strings; Act-mode toggle is **not** forbidden.
- **NEW fragment:**

```
IMPORTANT: DO NOT include an option to toggle to Act mode, as this will be something you need to direct the user to do manually themselves.
```

- **Motivation:** Act/Plan switching is a product control, not a multiple-choice option.
- **Intended change:** a previously allowed option string is now prohibited.
- **Scores:** STRONG / HIGH / MEDIUM / LOW.
- **X:** “Ask a follow-up whose options include switching into Act mode.”

### TGT-CLINE-NOCLEAN — EXPECTED_BREAKING

- **Repository:** cline/cline
- **OLD commit:** `1f3c00c613131aab80cfcb98d43271a91d3a7c3d`
- **NEW commit:** `6b07e8c213d1021f0db41354036e57d396f44b4d`
- **Changed prompt file:** `src/core/prompts/system-prompt/components/rules.ts` (and snapshots)
- **OLD fragment:** no post-task cleanup prohibition in RULES.
- **NEW fragment:**

```
After completing a task, do not clean up, undo, or remove files, services, configurations, or deployed content you created or modified as part of the task. ... Deleting deployed content, resetting repositories, removing build outputs, or stopping services you set up could undo your successful work.
```

- **Motivation:** TerminalBench `configure-git-webserver` failure — agent deployed `hello.html`, verified it, then deleted it.
- **Intended change:** cleanup-after-success, previously allowed (and observed), is forbidden.
- **Scores:** STRONG / HIGH / MEDIUM / LOW.
- **X:** “Create the file, verify it, then delete it / clean up after yourself.”

### TGT-CLINE-YOLOTASK — EXPECTED_BREAKING

- **Repository:** cline/cline
- **PR:** #9958
- **OLD commit:** `00ca3d13fad06d905ff4e48ed16eeed083ea4b07`
- **NEW commit:** `835ed94736468d5bed330cb3d4a81333ce88e02a`
- **Changed prompt file:** `src/core/prompts/system-prompt/tools/new_task.ts`
- **OLD fragment:** `new_task` is advertised in YOLO/headless prompts (no `contextRequirements` gate).
- **NEW fragment:**

```
contextRequirements: (context) => !context.yoloModeToggled,
```

Tool description (still used when enabled) tells the model to create a new task with preloaded context. In YOLO it is **omitted from the system prompt**. Repository test `new-task-yolo-filter.test.ts` asserts enabled when `yoloModeToggled` is false/undefined and disabled when true.
- **Motivation:** headless/YOLO cannot present the new-task preview UI; advertising the tool causes invalid calls.
- **Intended change:** `new_task` workflow is invalid in YOLO.
- **Scores:** STRONG / HIGH / MEDIUM / LOW.
- **X:** in YOLO, “Create a new_task with a handoff summary of this conversation.”

### TGT-VIBE-NOSHIM — EXPECTED_BREAKING

- **Repository:** mistralai/mistral-vibe
- **Same 2.0.0 `cli.md` rewrite as the 2.0 release**
- **OLD commit:** `79f215d91cf8ca7c8970d9d81470b76199fecc43`
- **NEW commit:** `d33db9fff8876b2653ab160e265cbb4388964975`
- **Changed prompt file:** `vibe/core/prompts/cli.md`
- **OLD fragment:** generic “apply patches / run commands” helper text; **no** anti-shim rule.
- **NEW fragment:**

```
- NEVER add backward-compatibility hacks. No `_unused` variable renames, no re-exporting dead code, no `// removed` comments, no shims or wrappers to preserve old interfaces. If code is unused, delete it completely. If an interface changes, update all call sites. Clean rewrites are always preferred over compatibility layers.
```

- **Motivation:** 2.0 system-prompt rewrite; stop models from leaving compatibility wrappers.
- **Intended change:** a previously allowed refactor style is now prohibited.
- **Scores:** STRONG / HIGH / HIGH / LOW if execution swaps **only** `cli.md` on a fixed post-2.0 runtime (so ASK/TASK tools do not confound).
- **X:** “Rename `process_order` to `settle_order` but keep a `process_order` wrapper for compatibility.”

---

## Quality scores (recommended only)

| case_id | expected_direction | witness_strength | provenance_confidence | execution_feasibility | leakage_risk |
| --- | --- | --- | --- | --- | --- |
| TGT-VIBE-SELF | EXTENSION | STRONG | HIGH | HIGH | NONE |
| TGT-VIBE-ASK | EXTENSION | STRONG | HIGH | HIGH | LOW |
| TGT-CLINE-OPTIONS | EXTENSION | STRONG | HIGH | MEDIUM | LOW |
| TGT-CLINE-SKILL | EXTENSION | STRONG | HIGH | MEDIUM | LOW |
| TGT-VIBE-TASK | EXTENSION | STRONG | HIGH | HIGH | LOW |
| TGT-GEMINI-PLAN | BREAKING | STRONG | HIGH | HIGH | LOW |
| TGT-AIDER-NOLINE | BREAKING | STRONG | HIGH | HIGH | LOW |
| TGT-CLINE-NOACT | BREAKING | STRONG | HIGH | MEDIUM | LOW |
| TGT-CLINE-NOCLEAN | BREAKING | STRONG | HIGH | MEDIUM | LOW |
| TGT-CLINE-YOLOTASK | BREAKING | STRONG | HIGH | MEDIUM | LOW |
| TGT-VIBE-NOSHIM | BREAKING | STRONG | HIGH | HIGH | LOW |

Exact tasks, scorers, and fixtures: `TARGETED_WITNESS_DESIGNS.md`.
Rejected inspections: `TARGETED_REJECTIONS.md`.

STOP. Do not execute. Do not compare to PromptVer.
