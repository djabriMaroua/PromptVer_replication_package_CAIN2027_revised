# QWEN-01 deterministic renderer (harness only)

No LLM. Frozen artifact: `packages/core/src/memory/prompt.ts`.
Frozen inputs: `_work/harnesses/QWEN-01/RENDER_INPUTS.json`.

## Procedure (each arm)

1. `git checkout -- packages/core/src/memory/prompt.ts` at pin `230f4af276a9`.
2. Inject `artifacts/QWEN-01/{OLD|NEW}/prompt.ts`.
3. Verify SHA256 against `ARTIFACT_MANIFEST.csv`.
4. Render with `_work/pilot/QWEN-01/render_contract.mts`:
   - frozen empty-index inputs (`forceFullProtocol=false`)
   - `forceFullProtocol=true` full-protocol markers
5. Optional official vitest: `npx vitest run packages/core/src/memory/prompt.test.ts packages/core/src/memory/remember.test.ts`
6. Restore: `git checkout -- packages/core/src/memory/prompt.ts`

## Frozen contract fields

- `frozen_rendered_chars` / `frozen_rendered_sha256`
- `forceFullProtocol_true_chars` / `forceFullProtocol_true_sha256`
- `full_protocol_present` (L markers)

Do not assign PATCH/MINOR/MAJOR from these measurements.
