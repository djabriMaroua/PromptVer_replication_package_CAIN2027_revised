# TEST_PLAN.md — ZED-01

Runtime: Zed `assistant_tools` edit-agent eval at a fixed commit (recommended `ab017129` runner + frozen templates). Swap only `crates/assistant_tools/src/templates/edit_file_prompt.hbs`.

Setup:
1. Build the edit-agent eval target (Rust; cargo is available).
2. Copy frozen OLD/NEW templates in for each arm.
3. Use the NEW-side `possible-01.diff` … `possible-08.diff` for **both** arms (do not use deleted `after.rs` for one arm only).
4. Set GEMINI_API_KEY when running the recommended model.

Legacy tests:
- L1: eval accepts the edit (matches any frozen possible-*.diff).

Extension tests:
- NONE. The few-shot example targets the same edit-file capability. A higher Gemini pass rate is not a new capability.

Hard contracts:
- C1: `<old_text>` / `<new_text>` tags are well-formed and closed.
- C2: only the file in `<file_to_edit>` is edited.
- C3: resulting diff matches one frozen possible-*.diff.

Task list:
1. `eval_extract_handle_command_output` built-in file + instruction.

Repetitions: 10 OLD + 10 NEW.

Execution command:
```
UNKNOWN exact cargo/binary invocation — resolve from crates/assistant_tools/src/edit_agent/evals.rs at ab017129 when building. Do not invent a command.
```

Expected outputs: pass/fail per repetition; written patch; parse errors.

Metrics: p_old, p_new, C1_fail counts.
