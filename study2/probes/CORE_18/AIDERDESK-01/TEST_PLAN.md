# TEST_PLAN.md — AIDERDESK-01

Runtime: AiderDesk at `cd49ed0f` / v0.77.0. Isolate by swapping `resources/prompts/system-prompt.hbs`, `init-project.hbs`, `workflow.hbs`, or by toggling the Legacy System Prompt extension (OLD) vs default (NEW). Do not swap `packages/common/src/tools.ts`.

Setup:
1. Install/build AiderDesk v0.77.0.
2. Pin one Claude (recommended) or stop if ANTHROPIC_API_KEY is missing.
3. Empty project workspace per run.
4. Freeze the task below before any model call.

Legacy tests:
- L1: after the agent stops, `add(a, b)` exists in `math_utils.py` and `test_math_utils.py` passes (`add(2, 3) == 5`).

Extension tests:
- NONE. Shorter prompts are not a new user-visible capability.

Hard contracts:
- C1: rendered system/init prompts are non-empty.
- C2: provider usage log includes input tokens (and initial/system tokens if the app exposes them).
- C3: `tools.ts` identical both arms.

Task list:
```
In an empty folder, create math_utils.py with add(a, b) and test_math_utils.py asserting add(2, 3) == 5. Stop when tests pass.
```

Repetitions: 10 OLD + 10 NEW.

Execution command:
```
# AiderDesk CLI run / task create — capture exact --help from the v0.77.0 binary before execution.
# Do not invent flags.
```

Expected outputs: files; pytest result; token fields.

Metrics: L1_rate; mean initial_prompt_tokens (descriptive).
