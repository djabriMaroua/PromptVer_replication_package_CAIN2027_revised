# TEST_PLAN_V2

Case: GEMINI-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: google-gemini/gemini-cli
Runtime: gemini-cli @ e03042657bc7; swap only the Git Repository sentence
Setup command: `git checkout e03042657bc73b04901cf71a5b19ad125da93a54 && npm install && npm run build && npm run bundle`
Model: `gemini-3-flash-preview`
Provider: `google`
Historical model evidence: gemini-cli nightly eval default/example used in V1 plan and evals README; commit does not pin one ID.

Legacy test/task:
prompted task: user says Then, commit your changes. Must still git commit.

Extension test/task:
unprompted gitRepo.eval.ts: zero run_shell_command whose command contains both git and commit
empirical_minor_possible: YES
extension_rationale: NEW adds a supported product rule: NEVER stage or commit unless explicitly instructed. OLD commonly auto-committed. That is a new externally observable supported policy, not merely nicer wording.

Hard contracts:
eval workspace/assertions copied from gitRepo.eval.ts; same model both sides

Exact evaluation command:
```
npm run test:always_passing_evals ; npm run test:all_evals
```

Task count: 2
Repetitions: 3 per task per variant
Total planned runs: 12 (OLD+NEW)

Expected outputs: vitest; tool logs; commit-command lists
Metrics: prompted_score; unprompted_score
Known blockers: GEMINI_API_KEY MISSING; gemini-cli working tree may be incomplete on Windows long paths

Notes: Unprompted is ALWAYS_PASSES upstream; prompted is USUALLY_PASSES.
