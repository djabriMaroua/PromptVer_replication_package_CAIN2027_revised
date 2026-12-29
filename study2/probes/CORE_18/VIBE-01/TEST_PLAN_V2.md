# TEST_PLAN_V2

Case: VIBE-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: mistralai/mistral-vibe
Runtime: mistral-vibe @ 54b9a1745730; swap cli.md only; get_universal_system_prompt(system_prompt_id=cli)
Setup command: `git checkout 54b9a1745730f395cdfdd8685b43266d1bb72311 && pip install -e .`
Model: `mistral-medium-3.5`
Provider: `mistral`
Historical model evidence: CLI/docs default alias is mistral-medium-3.5. Changelog does not pin an eval model. Structural tests need no model.

Legacy test/task:
Never Commit heading/wording present in rendered cli prompt

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: 100->150 word guidance and formatting are not a new capability. Never Commit exists in BOTH versions.

Hard contracts:
get_universal_system_prompt includes frozen cli.md; SHA256

Exact evaluation command:
```
pytest tests/test_system_prompt.py -q
```

Task count: 1
Repetitions: 1 per task per variant
Total planned runs: 2 (OLD+NEW)

Expected outputs: rendered system prompt; pytest
Metrics: never_commit_present
Known blockers: No official live eval for this wording change. A constructed git-temptation chat would be invented.

Notes: MISTRAL_API_KEY would be required only if a later official live eval is added. None exists now.
