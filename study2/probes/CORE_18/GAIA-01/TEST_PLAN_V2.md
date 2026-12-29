# TEST_PLAN_V2

Case: GAIA-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: amd/gaia
Runtime: EmailTriageAgent at 733822e2 runtime; swap only _SYSTEM_PROMPT; do not checkout full 84404a6e scan runtime
Setup command: `Install GAIA/Lemonade with Gemma-4-E4B-it-GGUF; inject frozen _SYSTEM_PROMPT only`
Model: `Gemma-4-E4B-it-GGUF`
Provider: `local GAIA/Lemonade GGUF`
Historical model evidence: Issue #2673 measurements use Gemma-4-E4B-it-GGUF on the email triage benchmark.

Legacy test/task:
tools_called includes triage_inbox and total_emails>0

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: PRE-SCAN paragraph is extra instruction on the same triage contract, not a new supported capability. Coverage wording is not on this benchmark path.

Hard contracts:
scorecard has tools_called; if triage_inbox then total_emails>0; process exits; prompt-only injection

Exact evaluation command:
```
gaia eval benchmark --mbox-path tests/fixtures/email/synthetic_inbox.mbox --ground-truth tests/fixtures/email/ground_truth.json --limit 100 --ctx-size 32768 --output-dir execution_plan/GAIA-01/runs
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: scorecard.json tools_called total_emails category_accuracy
Metrics: triage_inbox_rate; total_emails
Known blockers: Gemma-4-E4B-it-GGUF / Lemonade / gaia CLI not found on this machine

Notes: Do not substitute a cloud model without pre-registering a new model_choice_type row.
