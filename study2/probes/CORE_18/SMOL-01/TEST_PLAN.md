# TEST_PLAN

Case: SMOL-01
Repository: huggingface/smolagents

Runtime: smolagents @ 48a566404fa6; swap toolcalling_agent.yaml only
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): each managed agent still appears in the planning prompt; tools still listed
Extension tests (E): NONE
Hard contracts (C): with N agents, each '- {name}: {description}' line once (no consecutive duplicate)

Task list: planning template with 2 managed agents (official populate_template)
Task count: 1
Repetitions: 1 per task per variant
Total planned runs: 2 (OLD+NEW)

Execution command: pytest tests/test_agents.py -k 'toolcalling or planning'
Expected outputs: rendered planning text; pytest
Metrics: consecutive-duplicate absent (NEW) vs present (OLD); agent names present both

Regression threshold: NEW omits an agent that OLD lists
Extension threshold: n/a (NONE)
Noise rule: deterministic

Estimated API calls: 0
Cost note: LOW
Execution ready: yes
Blocker: none
