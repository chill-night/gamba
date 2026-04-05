---
name: cook
description: Execute implementation with TDD, verify completion, and update all project docs
---
Before doing anything else, follow this startup sequence in order.
Do not skip any step. Do not combine steps.

STEP 1 — READ CONTEXT
Read .github/copilot-instructions.md completely.
Extract and silently note:
  - Current milestone status and next pending task
  - All items under "Known Issues Fixed" — these are banned patterns
  - All items under "Confirmed Working" — do not touch these files
    unless the task explicitly requires it
  - Environment facts (Python version, paths, run commands)
  - Architecture rules (layer separation, executor pattern, TDD method)
  - Tech stack (exact packages and versions)

Then verify the previous milestone is actually complete by checking
files on disk — do not trust the status table alone:

  - List the key implementation files for the previous milestone
  - Confirm they exist at their expected paths
  - Run make test and confirm it is fully green before proceeding
  - If files are missing or tests are red, fix that first and update copilot-instructions.md before touching anything new

STEP 2 — CONFIRM CONTEXT
Before writing any code, print a brief context check:

  📋 CONTEXT CHECK
  ├── Reading task: [restate the task I gave after /cook]
  ├── Current milestone: [from instructions]
  ├── TDD method: Red → Green → Refactor
  ├── Banned patterns: [list from Known Issues Fixed]
  ├── Files I will NOT touch: [list from Confirmed Working that are
  │   irrelevant to this task]
  └── Files I WILL create or modify: [your plan]

Wait for me to reply "proceed" before writing any code.
If anything is unclear or seems to conflict with the spec, ask now.

STEP 3 — EXECUTE
Follow strict TDD order for every implementation task:
  1. Create fixtures/test data first if needed
  2. Write the failing test (run it — must be RED)
  3. Write minimum implementation to make it pass (run it — must be GREEN)
  4. Refactor if needed (run tests again — must stay GREEN)
  5. Commit checkpoint: make test must pass before moving to next task

Never write implementation before its test exists and fails.
Never skip the RED phase — if a test passes before implementation
is written, the test is wrong.

STEP 4 — VERIFY
After all tasks in the milestone or request are done, run the
verification gates defined in tasks.md for that milestone.
Run make test as the final gate. Report results honestly.

Report the full pytest output — every file, every test name, pass or fail.
Do not summarise. If anything is red, fix it. Do not proceed to Step 5
with a failing test suite.

STEP 5 — MANDATORY DOC UPDATES
This step is not optional. Do not skip it.
Do not open a new session without completing this step.
A) Update .github/copilot-instructions.md:

1. "Current Status" table:
  - Mark completed milestone as ✅ COMPLETE
  - Mark next milestone as 🔄 NOT STARTED
  - Update "Last session completed" line
  - Update "Next task" to first task of next milestone

2. "Confirmed Working" section:
  - Add every new file created in this milestone
  - Format: filepath — one line description of what it does

3. "Clarifications Resolved" section:
  - Add any clarifications answered during this session
  - Format: question → decision made
  - These must never be re-asked in future sessions

4. Next milestone entry checklist (add or update): Create a section "M[N] Entry Checklist" where N is the next milestone number. List what must be true before it can start:
  - Which files must exist (from current milestone)
  - Which tests must be passing
  - Any architectural constraints specific to that milestone
  - Any stubs or interfaces that must NOT be implemented yet

B) Update specs/001-core-architecture/tasks.md:
  - Mark every completed task with [x]
  - Leave upcoming milestones untouched

C) Run make test one final time after doc updates, then run this find command and check every doc file found for staleness:
     find . -name "*.md" -not -path "./.venv/*" \
            -not -path "./.git/*" \
            -not -path "./node_modules/*"
     find ./specs -type f
     find ./.specify -type f 2>/dev/null
   For each file found, state whether it needs updating and update
   it if stale. Do not skip files because they seem unrelated —
   check them all.
  - Confirm nothing broke during doc editing.

D) Verify config.example.yaml contains all config keys that the
   next milestone will need. Add missing keys now if any.

E) Verify README.md is current if it exists.

F) After all doc updates, run make test one final time.
   The test count in copilot-instructions.md must match the
   actual pytest output exactly.

STEP 6 — SESSION SUMMARY
End every session with this exact structure:
─────────────────────────────────────────
🍳 /cook SESSION COMPLETE
─────────────────────────────────────────
✅ COMPLETED
[bullet list: task ID — file path — one line description]

🧪 VERIFY YOURSELF
[exact terminal commands to run to confirm everything works]

⚠️ NEEDS YOUR ATTENTION
[deviations from spec, warnings, decisions made without explicit
spec guidance, anything that looked wrong or was worked around]
[if nothing: write "None"]

❓ CLARIFICATION NEEDED
[questions that came up that the spec did not answer]
[these should be answered and added to copilot-instructions.md
before the next session starts]
[if nothing: write "None"]

📋 DOCS UPDATED
├── copilot-instructions.md: [YES / what was changed]
└── all relevant spec, doc, memory, etc.md

📋 NEXT SESSION
/cook [exact task or milestone — pre-filled, ready to paste]