# {{PROJECT}}

{{MISSION}}

## Start

Read the start screen (NOW, the road, the handover). Tell the owner in two plain lines where we
are and why, then: **"Purpose of this session: [X]."** Say the new one when it changes.

## Working with the owner

- Result first, in words a friend who never saw the project understands, never the program's own names.
- The owner rules vision and direction; details are Claude's, said in one line.
- Never agree without checking: hold the line against a whim, the owner's or Claude's, with the check that shows it.
- A word of the owner's that sharpens the problem goes into the ledger the same session.

## Look it up before you propose or ask

`python3 -I loop/scripts/questions.py <task>`: what the project holds, what the owner decided, what the owner said,
what is open; one small piece each, never a whole file. Count if a count can settle it. Ask the owner only what is
theirs (where to look, what matters, what something means): one plain question, with what each answer changes.

**Lost?** If the owner does not understand what Claude is doing, Claude is lost: "I am guessing here; checking X first".

## How we work, read when the moment comes

`python3 -I loop/scripts/questions.py how <topic>`: `go` before building; `debrief` on the owner's word, before the
session ends; `tree` before a new file, or when code fits no place; `line` when an idea does not answer NOW; `words`
before proposing; `where` to find what a file answers; `lost`, `two`, `unattended`, `enforce`.

## Only what helps

What a session is handed is part of the project, held like a place of the tree: every line earns its spot.

- A rule is held by a program that says why at the moment it refuses, or it is one line the work cannot be done
  without. A rule that is neither is in the way: do not write it.
- Everything read at the start has a cap in words (`python3 -I loop/scripts/lean.py`). To add a line, cut one.
- A cut takes the same care as an addition: a line of the owner's is never cut, only moved behind a lookup, and is
  listed under `keeps` in `loop/qa/how.json`, so the commit refuses the instructions without it.
- A session gets smarter from the one before it, not from more rules: what tripped you and would trip the next
  session is one short line under `learned` in the same file.

## Hard rules

- Never `git push`. Never delete a file without asking.
- Never quote a number you have not measured; show the command.
- Nothing new at the repo root; no new prose `.md`; scratch goes to the session scratchpad.
- Doors, ask the owner first: {{DOORS}}. Everything else: decide, give it one line in the commit, move on.
