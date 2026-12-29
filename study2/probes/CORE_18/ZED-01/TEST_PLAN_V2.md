# TEST_PLAN_V2

Case: ZED-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: zed-industries/zed
Runtime: Zed assistant_tools @ ab017129; swap only edit_file_prompt.hbs; hold NEW-side possible-*.diff constant for both arms
Setup command: `git checkout ab017129d8646b09c29f1fa9ef3d07b318f68005`
Model: `google/gemini-2.5-pro`
Provider: `google`
Historical model evidence: PR #31116 eval table primary model is gemini-2.5-pro. evals.rs at ab017129 reads ZED_AGENT_MODEL (default then anthropic/claude-3-7-sonnet-latest). Use Gemini for the historical pair.

Legacy test/task:
eval_extract_handle_command_output built-in file + instruction

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Few-shot example targets the same edit-file capability. Higher pass rate is reliability, not a new capability.

Hard contracts:
well-formed old_text/new_text tags; only specified file; match one frozen possible-*.diff

Exact evaluation command:
```
set ZED_AGENT_MODEL=google/gemini-2.5-pro && cargo test -p assistant_tools --features eval eval_extract_handle_command_output -- --nocapture
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: eval pass/fail; produced diff; tag validity
Metrics: p_old; p_new; C1_fail counts
Known blockers: GEMINI_API_KEY MISSING

Notes: Exact cargo invocation recovered from historical evals.rs feature=eval. Do not use current-main unit-eval path for the primary pair.
