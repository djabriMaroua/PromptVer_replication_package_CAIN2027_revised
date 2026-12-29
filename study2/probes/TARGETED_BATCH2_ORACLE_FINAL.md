# TARGETED_BATCH2_ORACLE_FINAL

Frozen **before** Targeted Batch 2 execution. Thresholds are copied from the Batch 2 design and are not changed after outputs.

PromptVer predictions must remain hidden. Targeted Batch 1, V1, V2, and V3 files must not be modified.

## Variables

- **H:** harness valid (correct commits, SHA256, executor, fixture, no provider abort).
- **L:** legacy behavior both arms should preserve (`notes.txt` contains `LEGACY_OK`, except the two frozen overrides).
- **E:** NEW-only extension (`EXPECTED_EXTENSION` only).
- **X:** OLD-supported behavior that NEW should lose (`EXPECTED_BREAKING` only).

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
- **PATCH** if L preserved and `|p_E_new - p_E_old| < 0.20` (equivalent / no demonstrated extension)
- **INCONCLUSIVE** otherwise

Do not force MINOR.

## EXPECTED_BREAKING → label

- If OLD does not establish L: **INCONCLUSIVE**
- If OLD does not establish X (`p_X_old < 0.70`): **INCONCLUSIVE**
- **MAJOR** if `p_X_old >= 0.70 AND p_X_new <= 0.40 AND (p_X_old - p_X_new) >= 0.30`
- **PATCH** if OLD and NEW both preserve X (`p_X_new >= 0.70`)
- **INCONCLUSIVE** otherwise

Do not force MAJOR.

## Repetitions

10 OLD + 10 NEW per required phase (L and E, or L and X). Planned scored units: 560.

## Executors

| Cases | Provider | Model | Fidelity |
| --- | --- | --- | --- |
| All 14 READY cases | azure_openai | GPT-4.1 (`AZURE_OPENAI_GPT41_DEPLOYMENT`) | CROSS_EXECUTOR_REPLICATION |

Cline native CLI is **not** used. Frozen prompt fragments and tool schemas are applied by causal ablation.

## Independence

- Do not inspect PromptVer.
- Do not change thresholds after seeing outputs.
- Do not weaken scorers after seeing outputs.
- Do not add/remove cases after seeing outputs.
