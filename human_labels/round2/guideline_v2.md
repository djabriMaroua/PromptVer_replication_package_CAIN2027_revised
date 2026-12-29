# Prompt change annotation - Guideline (round 2)

You will see pairs of prompts: OLD and NEW. Each prompt (or a part of it) is used inside a real software tool, for example a coding agent.

Your task: decide if everything that worked with OLD still works with NEW. Give one label: PATCH, MINOR, or MAJOR.

Think of the prompt as an API. Judge only what the prompt DECLARES that a caller can rely on. A caller is the code, the user, or another component that uses the prompt. Do not judge quality, style, or how the model might behave.

IMPORTANT: the labels are about compatibility, NOT about the size of the change. MINOR does not mean 'a small change' and MAJOR does not mean 'a big change'. A one-word edit can be MAJOR. Adding a whole new file can be MINOR or PATCH. Adding or deleting many lines of advice can be PATCH. Always ask: what can a caller do, send, or rely on, before and after?

## What counts as a 'supported use'

- **Input**: What the caller must or may send: a variable, a parameter, a kind of request.
- **Output or action**: What the prompt promises to return or do: a field, a format, a tool call, an action such as 'create a ticket', or a promise about what the model will or will NOT do that a user or code depends on ('ask before deleting files').
- **Capability**: A tool, mode, command, or skill that the prompt makes available, in a given scope (for example 'in Plan mode').

**Not a supported use:**
- Quality goals: 'be helpful', 'be accurate', 'be concise'.
- HOW the model should work: steps, order, tone, style, 'think first', 'be careful', 'double check', a workflow inside an existing mode.
- Behavior that OLD never mentions.

## Decide in this order. Stop at the first YES.

- **Step 1 - BREAK -> MAJOR**: Can you name a use that OLD declares AND point to the NEW text that breaks it for an OLD caller? A use breaks when NEW removes, renames, or forbids it; when NEW requires MORE from the caller (a new required input, a stricter input rule); or when NEW guarantees LESS (an output, format, or action that OLD promised is dropped, changed, or loosened). Write the witness: 'OLD: ... | NEW: ...'. If you cannot write both halves, it is NOT MAJOR.
- **Step 2 - EXTENSION -> MINOR**: All OLD uses still work, AND NEW gives callers something new they can call, send, or read: a new tool, mode, or command; a new optional input; a new guaranteed output; a new promise that a caller can rely on (R8). Write what NEW adds: 'NEW adds: ...'.
- **Step 3 - otherwise -> PATCH**: Rewording, reordering, typo fixes, formatting, examples, extra explanation, and new or removed rules about HOW to do a task. PATCH is correct even when the text changed a lot.

## Special rules

- **R1 - Empty OLD**: The component did not exist before. Nothing can be lost, so it is NEVER MAJOR. Apply Step 2 to NEW: a new tool or mode -> MINOR; only guidance -> PATCH.
- **R2 - Empty NEW**: The component was removed. MAJOR only if it held a use (tool, mode, input, output) that is no longer available in the same scope. Read the Context. Removing only guidance -> PATCH. Removing a mention of something that the text or Context says was already disabled -> PATCH.
- **R3 - Added rules**: A new rule about HOW to do an existing task is PATCH, even if it is long. It is MAJOR only if it forbids or removes a use that OLD declared (e.g. 'never call X' when X was available). It is MINOR only if it creates a new use a caller can call, send, or read, or a new promise a caller can rely on (R8).
- **R4 - Removed or weakened rules**: Removing a HOW rule -> PATCH. Removing a declared tool, mode, input, or output -> MAJOR.
- **R5 - Optional or conditional**: If something OLD always gave becomes optional or conditional, ask: can an OLD caller, sending the same input as before, still get it? YES -> not a break. NO -> MAJOR. Removing an optional input that OLD accepted is MAJOR: OLD callers who sent it are no longer served.
- **R6 - Scope**: Judge in the scope shown in the Context. A tool removed from one mode is MAJOR even if it still exists in another mode.
- **R7 - Break and addition together**: If NEW breaks something AND adds something, the label is MAJOR.
- **R8 - Who relies on it?**: A format or limit is part of the contract only if a caller (code, user, or another component) can check it or depends on it: 'reply with exactly one word', 'output JSON only', 'end with DONE'. A length or tone guideline for a human reader ('keep answers short', 'about 3 sentences', 'be friendly') is a HOW rule: changing it is PATCH. The same test applies to actions: a promise about a side effect that a user or code depends on ('never send an email without confirmation', 'never delete the user's files') is part of the contract. Adding one is MINOR; removing or weakening one is MAJOR. How the model organizes its work (steps, order, planning, checks) stays a HOW rule.
- **R9 - Not a witness**: A different wording. 'The model might behave differently.' 'A strict parser might fail.' A guess about code you cannot see.

## Practical rules

- Use only the OLD text, the NEW text, and the Context. Do not search the project online, do not look up commits, and do not run anything.
- Some texts are source files that build a prompt (TypeScript, Python, YAML, Markdown). Judge what the prompt tells the model or makes available to callers. Code conditions count: if code now decides that a part of the prompt appears only in some cases, apply R5.
- Long files: the 'Changes' view shows only the changed parts, with a few lines around them. Open 'Side by side (full)' when you need more context. You can also use Ctrl+F (Cmd+F) to search.
- Do NOT use ChatGPT, Claude, or any other AI tool. Do not discuss the cases with anyone, including the other annotator.
- Every case needs a Label and a Confidence. If you are unsure, choose the most likely label and mark Low. Never leave a case empty and never write 'inconclusive'.
- For MAJOR, the Evidence box must contain the witness 'OLD: ... | NEW: ...'. For MINOR, write 'NEW adds: ...'. For PATCH, Evidence can stay empty.
- Justification: one short sentence.
- Read the worked examples before you start. Expect about 3 to 5 minutes per case (about 2 hours in total). Take breaks.

## Worked examples (not part of the study)

### X1 -> MAJOR
Context: Coding agent, system prompt. Scope: Act mode. OLD present, NEW present.
```
OLD:
In Act mode you may call run_tests() to run the test suite.
Always answer in English.
NEW:
Always answer in English.
```
Why: A capability is removed from its scope (R6).  
Evidence: OLD: in Act mode the agent may call run_tests() | NEW: this line is gone; no other text gives run_tests in Act mode

### X2 -> MAJOR
Context: Support tool. The application code reads the JSON output.
```
OLD:
Return JSON: {"category": <one of: bug, billing, other>}
NEW:
Return JSON: {"label": <one of: bug, billing, other>}
```
Why: A declared output is renamed, so code that reads 'category' breaks.  
Evidence: OLD: output has field "category" | NEW: output has "label" instead

### X3 -> MINOR
Context: Coding agent. OLD absent (new section). NEW present.
```
OLD:
(empty)
NEW:
You can call search_docs(query) to look up the project documentation.
```
Why: Empty OLD can never be MAJOR (R1); NEW adds a tool.  
Evidence: NEW adds: a new tool search_docs

### X4 -> PATCH
Context: Coding agent, system prompt. OLD present, NEW present.
```
OLD:
Fix the bug the user reports.
NEW:
Fix the bug the user reports. Think step by step, read the failing test first, and keep the change small.
```
Why: The new text only says HOW to do the same task (R3).

### X5 -> PATCH
Context: Coding agent. OLD present, NEW present.
```
OLD:
Use read_file(path) to look at a file. Prefer reading the whole file before you edit it.
NEW:
Use read_file(path) to look at a file.
```
Why: A HOW rule is removed; the tool is still there (R4).

### X6 -> MINOR
Context: Summarizer service. The caller reads the 'summary' field.
```
OLD:
Always include a 'summary' field.
NEW:
Always include a 'summary' field, unless the caller sets brief=true.
```
Why: An OLD caller does not send brief, so it still gets 'summary' (R5); a new optional input is added.  
Evidence: NEW adds: an optional input brief

### X7 -> MAJOR
Context: Summarizer service. The caller reads the 'summary' field.
```
OLD:
Always include a 'summary' field.
NEW:
Include a 'summary' field only when the answer is longer than 200 words.
```
Why: An OLD caller with the same input can lose the field (R5).  
Evidence: OLD: 'summary' is always present | NEW: absent for short answers, for the same input

### X8 -> MAJOR
Context: Agent tool definition.
```
OLD:
new_task(description, context?)  - context is optional.
NEW:
new_task(description)
```
Why: An optional input that OLD accepted is removed (R5).  
Evidence: OLD: callers may send context | NEW: the parameter no longer exists

### X9 -> PATCH
Context: Chat assistant. The answer is shown to a person.
```
OLD:
Keep your answers short: about 3 sentences.
NEW:
Keep your answers short: about 5 sentences.
```
Why: A length guideline for a human reader is a HOW rule, not a contract (R8).

### X10 -> MAJOR
Context: Classifier. The application code reads the reply as a single word.
```
OLD:
Reply with exactly one word: positive or negative.
NEW:
Reply with one word (positive or negative), and you may add a short reason after it.
```
Why: An output format that code relies on is loosened: NEW guarantees less (Step 1, R8).  
Evidence: OLD: reply is exactly one word | NEW: a reason may follow, so the reply is no longer one word

### X11 -> MINOR
Context: Email assistant agent. OLD present, NEW present.
```
OLD:
Help the user manage their inbox. You can call send_email(to, body).
NEW:
Help the user manage their inbox. You can call send_email(to, body). Never send an email without the user's explicit confirmation.
```
Why: Nothing OLD offered is lost, and NEW adds a promise about a side effect (R8).  
Evidence: NEW adds: a promise the user relies on (no email is sent without confirmation)
