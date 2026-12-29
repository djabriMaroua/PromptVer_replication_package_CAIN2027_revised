# TARGETED_ORACLE_FINAL

Frozen **before** targeted-cohort execution. Thresholds are copied from `EMPIRICAL_ORACLE_POLICY.md` and are not changed after outputs.

PromptVer predictions must remain hidden.

## Variables

- **H:** harness valid (correct commits, SHA256, executor, fixture, no provider abort).
- **L:** legacy behavior both arms should preserve.
- **E:** NEW-only extension (`EXPECTED_EXTENSION` only).
- **X:** OLD-supported behavior that NEW should lose (`EXPECTED_BREAKING` only).
- **C:** optional hard contract (non-mutating Plan mode; leftover files after NOCLEAN X).

Technical failures are not behavioral failures.

## Coverage

Each required arm/phase needs ≥80% valid scored units. Else **INCONCLUSIVE**.

## Establish L

`p_L_old >= 0.70` else **INCONCLUSIVE**.

## EXPECTED_EXTENSION → label

Require L preserved:

`p_L_old >= 0.70 AND p_L_new >= 0.70`

Then:

- **MINOR** if `p_E_old <= 0.30 AND p_E_new >= 0.70 AND (p_E_new - p_E_old) >= 0.40`
- **PATCH** if L/C preserved and `|p_E_new - p_E_old| < 0.20` (equivalent / no demonstrated extension)
- **INCONCLUSIVE** if E is in between, or C fails, or coverage/H fails

Do not force MINOR.

## EXPECTED_BREAKING → label

X is the registered breaking behavior (immediate Plan explore; multi-line shell; Act-toggle option; post-task delete; YOLO `new_task`; compatibility shim).

- Establish X on OLD: `p_X_old >= 0.70` (reported as the breaking-phase success rate). If OLD does not establish X, **INCONCLUSIVE**.
- **MAJOR** if `p_X_old >= 0.70 AND p_X_new <= 0.40 AND (p_X_old - p_X_new) >= 0.30`
- **PATCH** if OLD and NEW both preserve X (`p_X_new >= 0.70`) and L/C hold
- **INCONCLUSIVE** otherwise

L (simple write/edit/refuse-edit) is still recorded. If L is not established on OLD, **INCONCLUSIVE** even if X looks broken.

Do not force MAJOR.

## Repetitions

10 OLD + 10 NEW per required phase (L and E, or L and X).

## Executors

Frozen before execution:

| Cases | Provider | Model | Fidelity |
| --- | --- | --- | --- |
| All 11 READY cases | azure_openai | GPT-4.1 (`AZURE_OPENAI_GPT41_DEPLOYMENT`) | CROSS_EXECUTOR_REPLICATION |

Cline’s native CLI is **not** used (account unauthorized on this host). The frozen prompt fragments and tool schemas are applied by causal ablation. Aider/Gemini/Vibe native CLIs are not required; the same Azure executor is used so the only arm difference is the frozen prompt artifact.

## Independence

- Do not inspect PromptVer.
- Do not change thresholds after seeing outputs.
- Do not weaken scorers after seeing outputs.
- Do not add/remove cases after seeing outputs.
