# End-to-end test scenario – Prompt Versioning Tool

Run these steps in order from a **new** test repo (or reset `pv-test-repo`). Compare your output to the **Expected** column and report any mismatch.

---

## Setup: fresh repo with one prompt

**Commands:**

```powershell
cd c:\pfe\remantada\Tool_implmentation
mkdir pv-scenario-test
cd pv-scenario-test
git init
mkdir prompts
```

Create `prompts/chat.yaml` with:

```yaml
id: my-chat
name: My Chat
system: ""
instruction: Answer in one word.
context: ""
examples:
metadata: {}
```

**Expected:** No tool output; repo and one prompt file exist.

---

## Step 1: Initialize prompt versioning

**Command:** `pv init`

**Expected:**
- Message like: `Initialized prompt versioning` (or similar)
- Optional: hooks installed message
- No error

---

## Step 2: Status with no commit yet

**Command:** `pv status`

**Expected:**
- Message indicating uncommitted changes or that there are prompt files to track
- May say "Not a Git repository" if something is wrong; otherwise list or mention prompts / changes
- No crash

---

## Step 3: First commit (prompts only)

**Command:** `pv commit -m "Add initial chat prompt"`

**Expected:**
- Commit succeeds (e.g. `[master abc1234] Add initial chat prompt` or SHA shown)
- No "blocked by risk" (first commit is allowed)
- Exit code 0

---

## Step 4: History after first commit

**Command:** `pv history`

**Expected:**
- Tree with one line, e.g. `versions` and `└── <short-sha> my-chat`
- Optional: semantic info in parentheses if note was stored (e.g. E1 or similar)
- No "No version data"

---

## Step 5: Diff with no changes (working tree = HEAD)

**Command:** `pv diff`

**Expected:**
- One line like: `prompts\chat.yaml: no changes (working tree matches HEAD).`
- **Not** a big panel with E17 or "FormattingChange" when nothing changed

---

## Step 6: Change the prompt (add role)

Edit `prompts/chat.yaml`: set `system:` to `You are a helpful assistant.` (was empty).

**Command:** `pv status`

**Expected:**
- Indicates uncommitted changes (e.g. modified files or prompt changes vs HEAD)
- No crash

---

## Step 7: Diff with changes

**Command:** `pv diff`

**Expected:**
- A **panel** for `prompts/chat.yaml` (or `prompts/chat.yaml` in the title)
- Operators: should include **E12** (RoleAddition) or similar
- Semantic line: e.g. "Meaning shift" or "No meaning shift" depending on operator
- Component changes: system with before (empty) and after ("You are a helpful assistant.")
- Distance and Risk shown (numbers)

---

## Step 8: Second commit via pv

**Command:** `pv commit -m "Add system role"`

**Expected:**
- New commit created (new SHA)
- Exit code 0

---

## Step 9: History shows two versions

**Command:** `pv history`

**Expected:**
- **Two** version lines (two commits that touch prompts)
- Newest commit first (e.g. `├── <sha2> ...` then `└── <sha1> ...`)
- At least one line with semantic info in parentheses (e.g. E12 RoleAddition for the commit that added system)
- prompt_id `my-chat` shown where notes exist

---

## Step 10: Diff again (no changes)

**Command:** `pv diff`

**Expected:**
- Same as Step 5: `prompts\chat.yaml: no changes (working tree matches HEAD).`
- No E17 panel when nothing changed

---

## Step 11: Commit with plain git (no pv)

Edit `prompts/chat.yaml` again (e.g. add `description: Test prompt` or change instruction slightly).

**Commands:**

```powershell
git add prompts/
git commit -m "Plain git commit"
pv history
```

**Expected (before pv note):**
- `pv history` shows **three** commits; the **newest** one has **no** semantic info (shows `—` or blank prompt_id).

---

## Step 12: Backfill note for last commit

**Command:** `pv note`   (or `pv note HEAD`)

**Expected:**
- Message like: `Note attached to <sha>. Run pv history to see semantic info.`
- Exit code 0

---

## Step 13: History after backfill

**Command:** `pv history`

**Expected:**
- Same three commits; the **newest** one now has **prompt_id** and **semantic info** in parentheses (e.g. operator code and name).
- No crash

---

## Step 14: Web dashboard (optional)

**Command:** `pv serve`   (leave running or run in background)

**Expected:**
- Server starts (e.g. "Uvicorn running on http://127.0.0.1:8000")
- In browser: **http://127.0.0.1:8000/** shows the **dashboard** (sidebar, Overview, History, etc.), not raw JSON.
- **http://127.0.0.1:8000/api/dashboard** returns JSON (status, repo, ui, endpoints).

---

## Summary checklist

| Step | What you run           | What you expect |
|------|------------------------|-----------------|
| 1    | `pv init`              | Repo initialized |
| 2    | `pv status`            | Some status output, no crash |
| 3    | `pv commit -m "..."`   | First commit succeeds |
| 4    | `pv history`           | One version line with my-chat |
| 5    | `pv diff` (no changes) | One line "no changes (working tree matches HEAD)" |
| 6    | Edit prompt, `pv status` | Uncommitted changes shown |
| 7    | `pv diff`              | Panel with E12 (or similar) and component change |
| 8    | `pv commit -m "..."`    | Second commit succeeds |
| 9    | `pv history`           | Two versions, semantic info on at least one |
| 10   | `pv diff` (no changes) | Again "no changes" one-liner |
| 11   | `git commit`, `pv history` | Third commit shows with `—` (no note yet) |
| 12   | `pv note`              | "Note attached to ..." |
| 13   | `pv history`           | Third commit now has semantic info |
| 14   | `pv serve`, open /     | Dashboard UI at root, API at /api/dashboard |

---

When you run this, please paste the **actual** output for any step where the result differs from the expected, or where the tool errors or behaves oddly.
