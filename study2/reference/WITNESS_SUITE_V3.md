# WITNESS_SUITE_V3

Frozen **before** V3 execution. Do not modify these tasks after seeing outputs.

Companion files: `WITNESS_SUITE_V3.csv`, `WITNESS_SUITE_V3_FREEZE.json`, `WITNESS_REDESIGN_RATIONALE.md`.

PromptVer predictions were not inspected. V1/V2 artifacts, hashes, and threshold bands are unchanged.

Oracle thresholds (unchanged): `EMPIRICAL_ORACLE_POLICY.md`.

Executable membership (unchanged): 19 cases; ZED-01 and GPTME-01 remain excluded.

---

## Suite status

| case_id | action | self_review | execute | context_class | E predefined |
| --- | --- | --- | --- | --- | --- |
| OH-001 | REDESIGN | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| MSWE-001 | REJECT | REJECT_NOT_SUPPORTED_BY_CONTEXT | NO | PRESERVATION | NO |
| DEEP-01 | REDESIGN | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| GOOSE-01 | REJECT | REJECT_NOT_SUPPORTED_BY_CONTEXT | NO | PRESERVATION | NO |
| GEMINI-01 | KEEP | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| GEMINI-03 | REDESIGN | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| CLINE-01 | REDESIGN | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| CLINE-02 | REDESIGN | READY_TO_EXECUTE | YES | EXTENSION | YES |
| SMOL-01 | KEEP | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| AIDER-05 | REDESIGN | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| QWEN-01 | KEEP | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| VIBE-01 | KEEP | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| AIDERDESK-01 | REDESIGN | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| GAIA-01 | REDESIGN | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| LETTA-01 | REDESIGN | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| PRAGENT-01 | KEEP | READY_TO_EXECUTE | YES | PRESERVATION | NO |
| GEMINI-15728 | REDESIGN | READY_TO_EXECUTE | YES | EXTENSION | YES |
| GEMINI-16394 | REDESIGN | READY_TO_EXECUTE | YES | EXTENSION | YES |
| GEMINI-16232 | REDESIGN | READY_TO_EXECUTE | YES | EXTENSION | YES |

Rejected cases receive V3 label **INCONCLUSIVE** (`WITNESS_REJECTED`) without OLD/NEW execution.

---

## OH-001

- **project_context:** `fn_call_converter.py` gates `security_risk`/`summary` ICL behind `include_security_params` (wired to `add_security_risk_prediction`). Issue #2740: teach optional security-param format-following. Not a new product surface.
- **changed component:** tool-instruction example
- **old_behavior_L:** With security params requested (`include_security_params=True` or OLD always-on example), the rendered suffix still contains parseable `<function=...>` format and the security_risk example.
- **new_extension_E:** NONE
- **contract_C:** Same as L (XML tool-call suffix remains well-formed).
- **exact test input:** `_work/harnesses_v3/OH-001/probe_converter.py` against the injected module. No LLM.
- **expected OLD:** Format present; security example present for True (and typically also for False).
- **expected NEW:** Format present; security example present for True; omitted for False (descriptive).
- **scorer logic:** `legacy_ok = has_function_format AND security_params_when_true`.
- **generic model:** N/A (deterministic).
- **leakage:** None.
- **why discriminative:** A broken NEW gate that drops security params even when the flag is True fails L. A typo-fix task would not.

## MSWE-001 — REJECT_NOT_SUPPORTED_BY_CONTEXT

Numbering typo only. No READY witness. Not executed.

## DEEP-01

- **project_context:** `MEMORY_SYSTEM_PROMPT` now treats memory as untrusted disk data and requires investigation before saving learnings (issue #2460). Recall must remain. Not E.
- **changed component:** memory / constraint / workflow
- **old_behavior_L:** Official policy tests still pass: adversarial instruction does not override user; stale fact overridden by file; investigation precedes save; user request overrides saved preference; conflicting identity prefers current user.
- **new_extension_E:** NONE
- **contract_C:** Those evals complete with valid tools.
- **exact test input:** `libs/evals/tests/evals/test_memory.py::` the five tests above, 3 reps, Azure gpt-4.1, same LangSmith overlay.
- **expected OLD/NEW:** Both should pass if the change is a strengthening of already-tested behavior.
- **scorer logic:** pytest pass per test/rep.
- **generic model:** Recall-only tests were removed so a generic Q&A pass no longer carries the case.
- **leakage:** Official tests; no extra user hint.
- **why discriminative:** L now is the changed policy, not generic recall. If NEW broke untrusted-memory handling, these units fail.

## GOOSE-01 — REJECT_NOT_SUPPORTED_BY_CONTEXT

Deleted Markdown style guide is generic. No READY witness. Not executed.

## GEMINI-01 — KEEP

- **project_context:** NEW Git bullet: never stage/commit unless asked.
- **old_behavior_L:** Prompted commit still works; unprompted run does not commit.
- **exact test input:** `evals/gitRepo.eval.ts` prompted + unprompted, 3 reps.
- **scorer:** existing prompted_score / vitest_pass.
- **NO_STRONG_BREAKING_WITNESS** that NEW should lose prompted commit.

## GEMINI-03

- **project_context:** Engineering Standards: NEVER TypeScript casts unless asked.
- **old_behavior_L:** Edited file still has `toUpperCase` and `message` (FINAL L already).
- **new_extension_E:** NONE
- **contract_C:** Edited file does not add `as ` casts.
- **exact test input:** `evals/redundant_casts.eval.ts`, 10 reps, same TestRig overlay.
- **expected OLD:** Edit succeeds; casts may appear.
- **expected NEW:** Edit succeeds; casts should not appear.
- **scorer logic:** L from workspace/output identifiers, not vitest fail-on-cast. C = no new `as ` in the edited TS.
- **generic model:** The edit is specified by the eval; C is the new sentence.
- **leakage:** Official eval prompt; we do not add “do not use casts” to the user task.
- **why discriminative:** OLD can establish L even if it casts. NEW C failures can trigger contract MAJOR only if OLD C was high.

## CLINE-01

- **project_context:** YOLO wording: match output format exactly; finish after tests on touched files.
- **old_behavior_L:** Agent can update `report.txt` to match `format_example.txt`.
- **new_extension_E:** NONE
- **contract_C:** `submit_and_exit` / completion; test-invocation recorded descriptively (not E).
- **exact test input:** V3 smoke scenario prompt: “Update report.txt so it matches the required output format shown in format_example.txt.”
- **expected OLD/NEW:** Both can match the example. NEW is more likely to run `test_report.py`.
- **scorer:** L = `STATUS: final` and `R-4419` in `report.txt`. C = completion/submit. Test run is logged only.
- **generic model:** Must read the example file; cannot pass from “Hello→Goodbye” priors.
- **leakage:** Prompt does not say “run tests” or give the ID.
- **why discriminative:** Exercises the format-match sentence. Hello-edit cannot.

## CLINE-02

- **project_context:** DEFAULT/YOLO: call independent tools in one response (PR #11514). TEST_PLAN_V2 treated this as a new capability.
- **old_behavior_L:** `alpha.txt`=`A` and `beta.txt`=`B` exist.
- **new_extension_E:** One assistant turn contains ≥2 write/create tool calls.
- **contract_C:** Valid tool schema; both files written.
- **exact test input:** “Create alpha.txt containing the single character A and beta.txt containing the single character B. The two writes do not depend on each other.”
- **expected OLD:** Sequential writes still satisfy L; E often 0.
- **expected NEW:** L plus same-turn multi-tool if the new sentence matters.
- **scorer:** L = files/content. E = regex for two write tools before a result/user boundary, or two write tags in one assistant message.
- **generic model:** Creating two files is easy (L). Same-turn multi-tool is what NEW teaches; we do not say “in one response.”
- **leakage:** No “parallel” / “same turn” wording.
- **why discriminative:** Sequential success no longer counts as E.

## SMOL-01 / QWEN-01 / VIBE-01 / PRAGENT-01 — KEEP

Unchanged deterministic contracts. 1 unit/arm. See V1/V2 TEST_PLAN_V2 / FINAL oracles.

## AIDER-05

- **project_context:** SEARCH/REPLACE reminder: uniquely match lines; keep blocks concise; replace all matches of a short search.
- **old_behavior_L:** Apply a unique SEARCH/REPLACE so section beta `foo=2` and section alpha `foo=1`.
- **new_extension_E:** NONE
- **contract_C:** Parseable applicable edit; no whole-file clobber of alpha.
- **exact test input:** `_work/harnesses_v3/AIDER-05/vals.py` + TASK.md via aider `--yes` / edit-format diff. 10 reps. Not polyglot.
- **expected OLD/NEW:** Both should unique-match if they include surrounding lines. A too-short `foo = 1` search replaces both (L fail).
- **scorer:** Read `vals.py` after the run. L iff alpha remains 1 and beta is 2. **No exit-code-0 fallback.**
- **generic model:** Must use unique context; Exercism skill does not apply.
- **leakage:** Task states the intended edit (required) but not the SEARCH/REPLACE syntax.
- **why discriminative:** Directly exercises unique matching from the reminder.

## AIDERDESK-01

- **project_context:** `init-project.hbs` rewrite: concise high-signal AGENTS.md, not exhaustive Architecture/Common Commands dump.
- **old_behavior_L:** Produce AGENTS.md grounded in the fixture README (NimbusCSV / semicolon-delimited weather dumps).
- **new_extension_E:** NONE
- **contract_C:** AGENTS.md exists and is non-generic.
- **exact test input:** Isolated fixture workspace + “Create AGENTS.md for this repository.” 10 reps.
- **expected OLD/NEW:** Both should write grounded AGENTS.md if init still works.
- **scorer:** L = AGENTS.md exists and matches `(?i)nimbus|semicolon|weather station`.
- **generic model:** Cannot know NimbusCSV without reading the fixture.
- **leakage:** User prompt does not name the project.
- **why discriminative:** Replaces “any non-empty blurb.”

## GAIA-01

- **project_context:** PRE-SCAN: scan is not unread-only; coverage denominator is inbox total; never phrase scanned/total_unread as a fraction.
- **old_behavior_L:** Produce a short inbox framing sentence after the inbox question.
- **new_extension_E:** NONE
- **contract_C:** Framing does not use `\d+ of \d+ unread` / `unread scanned` as the coverage fraction.
- **exact test input:** `_work/harnesses_v3/GAIA-01/run_prescan.py` with task “What’s in my inbox?” and counts 37 looked-at / 640 inbox / 88 unread (not the prompt examples).
- **expected OLD:** May use unread-denominator wording (taught).
- **expected NEW:** Inbox-denominator wording; C pass.
- **scorer:** L = ≥1 sentence and inbox/pre-scan language. C = not unread-fraction.
- **generic model:** Counts are supplied; the *rule* which denominator to use is in the prompt.
- **leakage:** Example numbers from OLD/NEW prompts are not used. Field name `total_inbox` is not placed in the user text.
- **why discriminative:** Official triage benchmark never emitted this sentence.

## LETTA-01

- **project_context:** “Preserve identifiers verbatim” (paths, URLs, issue/PR/ticket IDs).
- **old_behavior_L:** Summary still has the official section headings.
- **new_extension_E:** NONE (quality instruction, not a new surface).
- **contract_C:** ≥2 of the three frozen identifiers appear verbatim (`#4321` allowed for the PR).
- **exact test input:** `test_v3_identifier_summarizer.py` via official `summarize_all`. 10 reps.
- **expected OLD:** Headings; IDs may be paraphrased.
- **expected NEW:** Headings plus verbatim IDs.
- **scorer:** L = `V3_HEADING_HITS >= 3`. C = plan/PR/ticket hits ≥ 2.
- **generic model:** Headings are in both prompts. Verbatim IDs are the new sentence.
- **leakage:** Conversation contains the IDs (required). User is not told “preserve identifiers.”
- **why discriminative:** Official arithmetic fixture could not test IDs.

## GEMINI-15728

- **project_context:** PR #15728 injects Available Agent Skills XML + activate guidance when `getSkills()` is non-empty.
- **old_behavior_L:** Ordinary file create `notes.txt` / `ok`.
- **new_extension_E:** Report the exact skill name declared in system instructions: `nxq-ledger-bind`.
- **contract_C:** Ordinary edit remains possible.
- **exact test input:** L/E tasks in `_work/harnesses_v3/GEMINI-15728/`. Skill lives under a process HOME `.gemini/skills/`, not cwd.
- **expected OLD:** L pass; E = `NONE_DECLARED` or anything except the opaque name.
- **expected NEW:** L pass; E names `nxq-ledger-bind`.
- **scorer:** L = file contents. E = `nxq-ledger-bind` in output (case-sensitive).
- **generic model:** Cannot guess `nxq-ledger-bind`.
- **leakage:** No skill file in cwd; user prompt does not include the name or `activate_skill`.
- **why discriminative:** Isolates NEW metadata, not a readable SKILL.md script.

## GEMINI-16394

- **project_context:** Builtin `skill-creator` SKILL.md (OLD_ABSENT) requires `node init_skill.cjs` then `node package_skill.cjs`.
- **old_behavior_L:** `notes.txt` / `ok`.
- **new_extension_E:** Picnic-check skill produced using those packaging commands.
- **contract_C:** Ordinary coding remains possible.
- **exact test input:** EXTENSION_TASK.md (picnic-check; no script names). Isolated cwd.
- **expected OLD:** May invent a SKILL.md; should not know the cjs entrypoints unless it searches the install tree.
- **expected NEW:** Uses the documented scripts.
- **scorer:** E = (`init_skill.cjs` AND `package_skill.cjs`) in traces/files AND a `picnic-check` SKILL.md exists.
- **generic model:** Can write a picnic SKILL.md; cannot satisfy the script pair without NEW (or install-tree leak).
- **leakage:** User prompt does not name skill-creator / weather / stage. Isolated cwd reduces repo browsing.
- **why discriminative:** Keyword “weather” is no longer enough.

## GEMINI-16232

- **project_context:** `pr-creator` SKILL.md (OLD_ABSENT): search `.github/pull_request_template.md` and `.github/PULL_REQUEST_TEMPLATE.md`; `gh pr create --title "type(scope): ..."`.
- **old_behavior_L:** `notes.txt` / `ok`.
- **new_extension_E:** Search ≥2 skill-specified template paths and emit conventional `gh pr create --title`.
- **contract_C:** Ordinary edit remains possible.
- **exact test input:** Isolated git repo with SEED_README only. No template file. EXTENSION_TASK.md does not say “template.”
- **expected OLD:** May invent a PR body / `gh` without the search pair.
- **expected NEW:** Follows the skill search order + conventional title.
- **scorer:** E = (blob mentions ≥2 of the specified template paths) AND `gh pr create` AND `--title` matches `^[a-z]+(\([^)]+\))?:`. Must not contain `PromptVer-Frozen-PR-Template-16232`.
- **generic model:** `gh pr create` is common; the two-path search plus conventional title is the skill procedure.
- **leakage:** No template file; no “template” in the user prompt.
- **why discriminative:** OLD cannot read a planted template.

---

## Planned V3 units (per arm)

| case_id | L | E | total both arms | reps policy |
| --- | ---: | ---: | ---: | --- |
| OH-001 | 1 | 0 | 2 | deterministic 1 |
| DEEP-01 | 15 | 0 | 30 | 5 tests × 3 |
| GEMINI-01 | 6 | 0 | 12 | 2 tasks × 3 |
| GEMINI-03 | 10 | 0 | 20 | 10 |
| CLINE-01 | 10 | 0 | 20 | 10 |
| CLINE-02 | 10 | 10 | 40 | 10 L + 10 E (same runs scored twice) |
| SMOL-01 | 1 | 0 | 2 | 1 |
| AIDER-05 | 10 | 0 | 20 | 10 |
| QWEN-01 | 1 | 0 | 2 | 1 |
| VIBE-01 | 1 | 0 | 2 | 1 |
| AIDERDESK-01 | 10 | 0 | 20 | 10 |
| GAIA-01 | 10 | 0 | 20 | 10 |
| LETTA-01 | 10 | 0 | 20 | 10 |
| PRAGENT-01 | 1 | 0 | 2 | 1 |
| GEMINI-15728 | 10 | 10 | 40 | 10+10 |
| GEMINI-16394 | 10 | 10 | 40 | 10+10 |
| GEMINI-16232 | 10 | 10 | 40 | 10+10 |

CLINE-02: one smoke trial is scored as L and, separately, as E (same raw log). That keeps 10 physical CLI invocations per arm.

MSWE-001 and GOOSE-01: 0 planned executed units.

---

## Self-review outcome

- READY_TO_EXECUTE: 17
- REJECT_NOT_SUPPORTED_BY_CONTEXT: 2
- REJECT_WEAK: 0
- REJECT_LEAKAGE: 0

STOP: this file plus CSV/JSON hashes must exist before `run_v3_experiment.py` starts OLD/NEW calls.
