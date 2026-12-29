# MODEL_DECISION_FINAL

Case: SMOL-01

## Primary empirical executor

- Evidence mode: `DETERMINISTIC_CONTRACT`
- Execution model: `none_deterministic_render`
- Provider: `none`
- Required credential: `NOT_REQUIRED`
- Access status: `NOT_REQUIRED`

The current repository-native plan for this case does **not** contain a defensible live LLM OLD/NEW harness. Its primary evidence is deterministic rendering/contract replay. Do not invent a chat task merely to force model execution.

## Reference model from V2 planning

The V2 planning material referenced `none_deterministic_render` where applicable, but that model is not used for the FINAL primary empirical evidence. If a repository-native live harness is added later, create a new execution row, freeze it, and keep it separate from this deterministic result.

## Binding rule

OLD and NEW must use identical renderer inputs/runtime except for the frozen prompt artifact. Renderer/config hashes must be captured.
