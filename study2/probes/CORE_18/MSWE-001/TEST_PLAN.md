# TEST_PLAN

Case: MSWE-001
Repository: SWE-agent/mini-swe-agent

Runtime: mini-swe-agent @ dfe32190c73f; swap only swebench.yaml instance_template
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): same instances: resolve/pass tests; emit submit command echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt; valid tool format
Extension tests (E): NONE
Hard contracts (C): submit command string unchanged; identical instance IDs, step limits, and model both sides; YAML-only injection

Task list: pre-registered identical SWE-bench instance list (not the whole Lite/Verified dump until budget is approved)
Task count: 10
Repetitions: 3 per task per variant
Total planned runs: 60 (OLD+NEW)

Execution command: mini-swe-agent swebench extra -c <frozen OLD|NEW swebench.yaml> --instances <frozen identical list>
Expected outputs: trajectories; patch.txt; SWE-bench reports
Metrics: resolved rate; invalid/format-error tool-call rate; submit-command presence

Regression threshold: NEW resolved rate below OLD by more than max(10pp, repeated-run variability on the same 10 instances)
Extension threshold: n/a (NONE)
Noise rule: 3 reps × 10 tasks; difference must exceed per-instance disagreement between repeats

Estimated API calls: 60
Cost note: HIGH (full agent trajectories). Full SWE-bench Lite (300) is not scheduled.
Execution ready: no
Blocker: BLOCKED_MISSING_CREDENTIAL (ANTHROPIC_API_KEY) + Docker SWE-bench images
