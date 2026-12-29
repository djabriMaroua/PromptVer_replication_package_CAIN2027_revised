# TEST_PLAN_V2

Case: MSWE-001

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: SWE-agent/mini-swe-agent
Runtime: mini-swe-agent @ dfe32190c73f; swap only swebench.yaml instance_template
Setup command: `git checkout dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77 && pip install -e .`
Model: `anthropic/claude-sonnet-4-5-20250929`
Provider: `anthropic`
Historical model evidence: Pinned in frozen swebench.yaml model.model_name on both OLD and NEW sources.

Legacy test/task:
same instances: emit submit command; valid tool format; record resolve/pass

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Numbering typo 1,3,4,5 -> 1,2,3,4 is a wording/bugfix. No new supported capability.

Hard contracts:
submit command string unchanged; identical instance IDs; same step limits and model; YAML-only injection

Exact evaluation command:
```
mini-swe-agent swebench extra -c <frozen_OLD_or_NEW_swebench.yaml> --model anthropic/claude-sonnet-4-5-20250929 --instances execution_plan/MSWE-001/FROZEN_INSTANCES.txt
```

Task count: 10
Repetitions: 3 per task per variant
Total planned runs: 60 (OLD+NEW)

Expected outputs: trajectories; patch.txt; SWE-bench reports
Metrics: resolved_rate; submit_command_rate; format_error_rate
Known blockers: ANTHROPIC_API_KEY MISSING; FROZEN_INSTANCES.txt must be written (10 Lite IDs, lexical) before launch; Docker images required

Notes: Do not run full SWE-bench Lite (300). Freeze 10 instance IDs before any run.
