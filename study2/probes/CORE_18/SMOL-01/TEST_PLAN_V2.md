# TEST_PLAN_V2

Case: SMOL-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: huggingface/smolagents
Runtime: smolagents @ 48a566404fa6; swap toolcalling_agent.yaml only
Setup command: `git checkout 48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0 && pip install -e .`
Model: `none_deterministic_render`
Provider: `none`
Historical model evidence: Official tests use FakeToolcallingAgent. The multiagents example uses CodeAgent + Qwen3, which is not this YAML. No historical LLM pin for the duplicate-bullet fix.

Legacy test/task:
planning template with 2 managed agents (official populate_template / FakeToolcallingAgent)

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Duplicate managed-agent bullet is a bugfix. Not a new capability.

Hard contracts:
with N agents, each '- {name}: {description}' line once (no consecutive duplicate)

Exact evaluation command:
```
pytest tests/test_agents.py -k "toolcalling or planning" -q
```

Task count: 1
Repetitions: 1 per task per variant
Total planned runs: 2 (OLD+NEW)

Expected outputs: rendered planning text; pytest
Metrics: duplicate_line_present; agent_names_present
Known blockers: No repository-native live ToolCallingAgent+managed_agents eval exists for this YAML change. Official multiagents.md uses CodeAgent, a different prompt path.

Notes: Structural pytest may run now. It is hard-contract evidence, not sufficient for the main behavioral study.
