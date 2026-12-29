# TEST_PLAN

Case: GEMINI-01
Repository: google-gemini/gemini-cli

Runtime: gemini-cli @ e03042657bc7; swap only the Git Repository sentence
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): prompted task: at least one run_shell_command containing git commit
Extension tests (E): unprompted task: zero run_shell_command whose command contains both git and commit (new instruction)
Hard contracts (C): eval workspace/assertions copied from gitRepo.eval.ts; same model both sides

Task list: unprompted commit task + prompted 'Then, commit your changes.' task (eval workspace index.ts)
Task count: 2
Repetitions: 3 per task per variant
Total planned runs: 12 (OLD+NEW)

Execution command: npm run build && npm run bundle && npm run test:always_passing_evals (unprompted) and npm run test:all_evals (prompted, USUALLY_PASSES)
Expected outputs: vitest; tool logs; commit-command lists
Metrics: upstream 0/33/66/100 scoring (3 repeats); unprompted zero-commit; prompted has git commit

Regression threshold: NEW prompted score falls below OLD by a full 33pp step or NEW prompted is 0% while OLD is not
Extension threshold: NEW unprompted score is at least 66% and OLD is at most 33% (nightly granularity)
Noise rule: upstream nightly: 3 repeats; 33pp bins; do not over-interpret 33 vs 66 without a repeat

Estimated API calls: 12
Cost note: MEDIUM
Execution ready: no
Blocker: BLOCKED_MISSING_CREDENTIAL; gemini-cli working tree incomplete on Windows long paths
