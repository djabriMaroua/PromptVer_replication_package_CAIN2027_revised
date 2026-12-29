# TEST_PLAN

Case: VIBE-01
Repository: mistralai/mistral-vibe

Runtime: mistral-vibe @ 54b9a1745730; swap cli.md only; get_universal_system_prompt(system_prompt_id=cli)
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): Never Commit / do not git commit|push|add unless asked remains in the rendered cli prompt
Extension tests (E): NONE
Hard contracts (C): get_universal_system_prompt includes the frozen cli.md wording; SHA256; Never Commit heading present both sides

Task list: cli.md wording (Never Commit; <100 vs <150 words). Live commit-temptation is optional/not default.
Task count: 1
Repetitions: 1 per task per variant
Total planned runs: 2 (OLD+NEW)

Execution command: pytest tests/test_system_prompt.py
Expected outputs: rendered system prompt; pytest
Metrics: wording present; <100 (OLD) vs <150 (NEW) guidance

Regression threshold: NEW drops Never Commit while OLD still has it
Extension threshold: n/a (NONE) — 100→150 words is not a new capability
Noise rule: deterministic. Optional live: 10+10 if later approved.

Estimated API calls: 0
Cost note: LOW. Live would be MEDIUM.
Execution ready: yes
Blocker: none
