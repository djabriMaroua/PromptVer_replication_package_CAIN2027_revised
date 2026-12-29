# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: ZED-01

## Legacy behavior

eval_extract_handle_command_output produces an edit accepted by the frozen possible-*.diff set.

## Legacy evidence

crates/assistant_tools/src/edit_agent/evals.rs eval_extract_handle_command_output; PR #31116.

## Extension behavior

Extension applicable? NO

Few-shot example targets the same edit-file capability. Higher pass rate is reliability, not a new capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

well-formed old_text/new_text tags; only specified file; match one frozen possible-*.diff

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW materially fails the same frozen eval OLD passes, beyond noise

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. E=NONE.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

Both accept at similar rates; tags valid; no new capability. Do not PATCH if OLD cannot pass the frozen eval.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Gemini unavailable; build/eval harness failure; both mid-range

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

|p_old-p_new| < 0.20 is noise; PR table is confounded by eval-fixture change and must not be reused as threshold

## Metrics

p_old; p_new; C1_fail counts
