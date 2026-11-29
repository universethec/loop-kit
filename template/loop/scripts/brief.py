# The start hook's briefing (.claude/settings.json SessionStart): everything a fresh session needs to know where we
# are, computed from the files, kept slim (target under 5 KB) so it costs little context on every start.
#
#   brief.py            print the briefing        brief.py --bytes   print it, then its size in bytes
#
# What it prints, in order: the instruction to tell the owner in two plain lines where we are and why; the done
# map's --brief (headline + startable steps only); NOW from the line to the end of its entry; the tree and the place
# NOW says the work is in (structure.py --brief); the newest session story
# (learned, changed, open, the owner's words, Claude's mistakes); a DIRTY TREE line when a session died mid-unit; the last 5 commit subjects (cut to 100 chars); ONE line per
# working rule (the 'headline' of loop/qa/memory.json, never the full 'rule'); how to look a fact up; last, the one
# suggested next action (loop.py next). At most kit.json screen_max_lines lines (default 60).
# Nothing here writes. Stdlib only. Run with python3 -I.
#
# If the done map cannot be built (a broken rules file), the briefing says so instead of failing the session start.
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit  # noqa: E402


def text(root):
    root = Path(root)
    run = lambda *a: subprocess.run(list(a), cwd=root, capture_output=True, text=True)
    out = ["START: read NOW and the last session below, then tell the owner in two plain lines where we are and why "
           "(what we are learning and why; what is next and what is parked). No file names, no status codes. Work only a startable step."]
    r = run(sys.executable, "-I", str(HERE / "build_donemap.py"), "--brief")
    out.append(r.stdout.strip() or f"(the done map did not build: {r.stdout.strip() or r.stderr.strip()[-200:]})")
    now = root / "loop" / "HANDOFF.md"
    lines = now.read_text().splitlines() if now.exists() else []
    at = next((i for i, x in enumerate(lines) if x.startswith("**Where we are")), None)
    # The line, then the rest of NOW (the last session, what is next, what is parked), up to the next section.
    entry = []
    if at is not None:
        for x in lines[at:]:
            if x.startswith("## ") or x.startswith("---"):
                break
            if x.strip():
                entry.append(x[:600])
    out += ["--- NOW"] + (entry[:8] or ["(NOW has no 'Where we are' entry)"])
    # The tree (structure.py): how it stands, and the place NOW says the work is in: its one job and where it is short.
    try:
        import structure
        out += structure.brief(root)
    except Exception as e:
        out.append(f"(the tree did not print: {e})")
    # The newest session story (loop/qa/sessions.json): what the last session learned, changed and left open, the
    # owner's words that mattered and Claude's mistakes, so a plain 'hi' can be answered with where we are and why.
    try:
        ss = json.loads((root / "loop" / "qa" / "sessions.json").read_text()).get("sessions") or []
    except Exception:
        ss = []
    if ss:
        s0 = ss[0]
        out.append(f"--- THE LAST SESSION ({s0.get('date', '?')}): {str(s0.get('set_out', ''))[:200]}")
        out += [f"- {str(x)[:220]}" for k in ("learned", "changed", "open") for x in (s0.get(k) or [])][:12]
        out += [f"the owner's words: {str(x)[:200]}" for x in (s0.get("his_words") or s0.get("owner_words") or [])][:4]
        out += [f"my mistake: {str(m.get('did', ''))[:140]} -> {str(m.get('taught', ''))[:140]}" for m in (s0.get("claude_mistakes") or [])][:4]
    else:
        out.append("--- THE LAST SESSION: none written yet (the debrief writes one at the end of every session)")
    dirty = [x for x in run("git", "status", "--porcelain").stdout.splitlines() if x.strip()]
    if dirty:
        out.append(f"DIRTY TREE: {len(dirty)} file(s) uncommitted; a session died mid-unit ({kit.current_unit(root)}): finish that unit first")
    out.append("--- last five commits")
    out += [x[:100] for x in run("git", "log", "--format=%s", "-5").stdout.splitlines()]
    mem = root / "loop" / "qa" / "memory.json"
    out.append("--- working rules (one line each; full text: loop/qa/memory.json)")
    try:
        rules = json.loads(mem.read_text())["rules"]
        out += [f"- {r['id']}: {r.get('headline') or r['rule'][:160]}" for r in rules]
        # Our words are read at every start, not only their headline: the list the owner and Claude talk in.
        words = next((r["rule"] for r in rules if r["id"] == "words"), "")
        if "THE WORDS:" in words:
            out.append("--- our words (the rule 'words'): " + words.split("THE WORDS:", 1)[1].strip()[:1200])
    except Exception as e:
        out.append(f"(memory.json unreadable: {e})")
    # The project's index (index.py): what exists, the mission ledger's newest entry, the owner's corrections in force, and
    # the dreams waiting or applied. Read from loop/qa/index.json, every line's file checked by `index.py --check`.
    try:
        import index
        out += index.lines(index.load(root), root)
    except Exception as e:
        out.append(f"(the index did not print: {e})")
    try:  # what tripped earlier sessions (lean.py holds it small), so this one does not trip on it again
        learned = json.loads((root / "loop" / "qa" / "how.json").read_text()).get("learned") or []
        if learned:
            out.append("--- learned by earlier sessions: " + " | ".join(str(x) for x in learned))
    except Exception:
        pass
    out.append("--- how we work, one topic when the moment comes: python3 -I loop/scripts/questions.py how [topic]")
    out.append("--- before reading for a task: python3 -I loop/scripts/questions.py <task> [--step ID] (the questions in order,"
               " each with its one small piece; stop when answered, never a whole file or a folder)")
    try:  # the screen ends with the one suggested next action (loop.py next), so nobody has to work it out
        import loop
        out.append("--- next: " + loop.next_action(root))
    except Exception as e:
        out.append(f"--- next: (could not be worked out: {e})")
    import growth  # the screen stays short as the project grows (kit.json screen_max_lines); the next action stays last
    return "\n".join(growth.cap(out, growth.caps(root)["screen_max_lines"], "loop.py status")) + "\n"


if __name__ == "__main__":
    t = text(kit.ROOT)
    sys.stdout.write(t)
    if "--bytes" in sys.argv[1:]:
        print(f"[briefing: {len(t.encode())} bytes]")
