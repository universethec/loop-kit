#!/usr/bin/env python3
# What a session reads before it starts, held to its size.
#
# The owner, 2026-11-24: "can't the session before tell it what it needs to read? so that it knows what to read without
# skiping it? I dunno man, this amount of words make you dumber, not smarter". Measured there: a session read about
# 8,100 words before its first thought. The caps of before counted the wrong thing (the number of rules, the lines of
# a file) and the largest pieces had none.
#
#   python3 -I loop/scripts/start.py            print the start: NOW, the road, the handover, the pieces it names
#   python3 -I loop/scripts/start.py --check    exit 1 with one line per problem (run at every close)
#   python3 -I loop/scripts/start.py --words    the count of each part
#   python3 -I loop/scripts/start.py selftest   planted truths
#
# The start is: CLAUDE.md (the fixed core, loaded by Claude Code itself) + NOW + the road in two lines + the handover
# the session before wrote (loop/qa/sessions.json, newest session, "handover": purpose, read_first, dont_assume) + the
# small pieces read_first names, printed here so none can be skipped. A piece is one of a closed list (PIECES): never
# a whole file. Everything else is looked up when a task needs it (questions.py).
#
# Every cap is in words and is counted on what is read. Printing never refuses (a session must not start blind): past
# a cap it prints up to the cap and says what was left out. --check refuses, at the close, while the session that
# wrote too much is still there to cut it. Anything added pushes something out.
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CAPS = {"core": 400, "now": 150, "road": 130, "handover": 200, "pieces": 1000}
PY = [sys.executable, "-I"]
PIECES = {  # kind -> the command that prints that one piece
    "ledger": lambda x: PY + [str(HERE / "index.py"), "ledger", x],
    "rule": lambda x: PY + [str(HERE / "questions.py"), "how", "rule", x],
    "how": lambda x: PY + [str(HERE / "questions.py"), "how", x],
    "place": lambda x: PY + [str(HERE / "structure.py"), "--place", x],
}


def caps():
    """The kit's caps, with the project's own words for the core (kit.json "words": {"core": N}) when it set one."""
    c = dict(CAPS)
    try:
        c.update({k: v for k, v in (json.loads((ROOT / "loop/kit.json").read_text()).get("words") or {}).items() if k in c})
    except Exception:
        pass
    return c


def wc(text):
    return len(text.split())


def run(argv):
    r = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, errors="replace")
    return r.returncode, (r.stdout or "").strip()


def now_text(handoff):
    i = handoff.find("**Where we are")
    j = handoff.find("**NOW holds", i)
    return handoff[i:j if j > i else None].strip() if i >= 0 else ""


def road_text(names, status_line):
    """Two lines: the whole road with the stage we are in marked, then where we are inside that stage."""
    m = re.search(r"phase (\d+) of (\d+)", status_line)
    n = int(m.group(1)) if m else 0
    line1 = " → ".join(f"[{x.upper()}]" if i + 1 == n else x for i, x in enumerate(names))
    inside = status_line.split("·", 1)[1].split("· flags")[0].strip() if "·" in status_line else status_line
    inside = re.sub(r"^phase \d+ of \d+:\s*", "", inside)
    return f"{line1}\nYou are here: stage {n} of {len(names)}: {inside}"


def handover_text(h):
    out = [f"Purpose of this session: {h.get('purpose', '')}"]
    if h.get("read_first"):
        out.append("Read first (the pieces are printed below; a file is read when the task reaches it): " + "; ".join(h["read_first"]))
    out += ["Do not assume:"] + [f"- {x}" for x in h.get("dont_assume", [])]
    return "\n".join(out)


def piece(spec, runner=run, exists=lambda p: (ROOT / p).exists()):
    """(text, problem) for one read_first entry: 'ledger 69', 'place engine', 'how go', or 'file <path>' (named only)."""
    kind, _, arg = spec.partition(" ")
    arg = arg.strip()
    if kind == "file":
        return ("", None) if arg and exists(arg) else ("", f"the handover names a file that is not there: {arg or '(none)'}")
    if kind not in PIECES or not arg:
        return "", f"the handover names '{spec}': a piece is one of {', '.join(sorted(PIECES))} or file, with what to show"
    code, text = runner(PIECES[kind](arg))
    if code != 0 or not text or "no such" in text[:80]:
        return "", f"the handover names a piece that is not there: {spec}"
    return text, None


def gather(runner=run):
    try:
        S = json.loads((ROOT / "loop/qa/sessions.json").read_text()).get("sessions") or []
    except Exception:
        S = []
    h = (S[0].get("handover") if S and isinstance(S[0], dict) else None) or {}
    try:
        R = json.loads((ROOT / "loop/roadmap.json").read_text())
        names = [p.get("name") or p.get("title") or p.get("id", "?") for p in R.get("phases", [])]
    except Exception:
        names = []
    _, status = runner(PY + [str(HERE / "roadmap.py"), "--status"])
    core, handoff = ROOT / "CLAUDE.md", ROOT / "loop/HANDOFF.md"
    parts = {"core": core.read_text() if core.exists() else "", "now": now_text(handoff.read_text() if handoff.exists() else ""),
             "road": road_text(names, status.splitlines()[0] if status else "") if names else "",
             "handover": handover_text(h) if h else ""}
    got = [(s, *piece(s, runner)) for s in h.get("read_first", [])]
    return parts, h, got


def problems(parts, h, got, C=CAPS):
    out = [f"{k} is {wc(parts[k])} words; the cap is {C[k]}: cut it, anything added pushes something out" for k in ("core", "now", "road", "handover") if wc(parts[k]) > C[k]]
    if not h:
        out.append("the newest session left no handover (sessions.json, 'handover': purpose, read_first, dont_assume)")
    else:
        out += [f"the handover has no {k}" for k in ("purpose", "dont_assume") if not h.get(k)]
    out += [p for _, _, p in got if p]
    n = sum(wc(t) for _, t, _ in got)
    if n > C["pieces"]:
        out.append(f"the pieces the handover names print {n} words; the cap is {C['pieces']}: name fewer, or smaller ones (" + ", ".join(f"{s} {wc(t)}" for s, t, _ in got if t) + ")")
    return out


def show(parts, h, got, alone=False, C=CAPS):
    out = ["--- NOW", parts["now"], "--- THE ROAD", parts["road"]]
    if alone:  # a worker of the loop: the handover is written for the session with the owner, and would send it to start the loop
        return "\n".join(out + ["--- You are a worker of the loop, alone: your prompt is your handover and names your one piece of work. "
                                 "Look up only what it needs: python3 -I loop/scripts/questions.py <task>."])
    if h:
        out += ["--- HANDOVER from the session before", " ".join(parts["handover"].split(" ")[:C["handover"] * 2]) if wc(parts["handover"]) > C["handover"] * 2 else parts["handover"]]
    else:
        out += ["--- NO HANDOVER: the session before left none. Read its story: python3 -I loop/scripts/questions.py how where"]
    used, skipped = 0, []
    for spec, text, prob in got:
        if prob or not text:
            if prob:
                out.append(f"--- {spec}: NOT THERE ({prob})")
            continue
        if used + wc(text) > C["pieces"]:
            skipped.append(spec)
            continue
        used += wc(text)
        out += [f"--- {spec}", text]
    if skipped:
        out.append(f"--- LEFT OUT, past the cap of {C['pieces']} words; look each up yourself: " + "; ".join(skipped))
    out.append("--- Before any task: python3 -I loop/scripts/questions.py <task> (what the project holds, the owner's rulings and words, what is open); "
               "how we work: questions.py how. Stop when answered.")
    return "\n".join(out)


def selftest():
    bad = []

    def must(ok, msg):
        if not ok:
            bad.append(msg)
    must(now_text("# x\n\n**Where we are — a:** b\nc") == "**Where we are — a:** b\nc", "NOW is not read from its 'Where we are' line")
    must(now_text("**Where we are — a:** b\n**NOW holds the line.** d") == "**Where we are — a:** b", "NOW's footer line was read as part of NOW")
    r = road_text(["A", "B", "C"], "Roadmap v1 · phase 2 of 3: Bee (1 of 7 steps done) · next: the ground · flags: 8 red")
    must("[B]" in r and "[A]" not in r and "stage 2 of 3" in r and "next: the ground" in r and "flags" not in r, "the road does not mark the stage we are in")
    fake = lambda argv: (0, "an entry") if argv[-1] == "69" else (0, "ledger 999: no such entry") if argv[-1] == "999" else (1, "")
    must(piece("ledger 69", fake) == ("an entry", None), "a real piece was refused")
    must(piece("ledger 999", fake)[1] and piece("place 9", fake)[1], "a piece that is not there was let through")
    must(piece("GENESIS.md", fake)[1] and piece("cat GENESIS.md", fake)[1], "a whole file was let through as a piece")
    must(piece("file a/b", fake, lambda p: False)[1] and piece("file a/b", fake, lambda p: True) == ("", None), "a named file is not checked for being there")
    ok = {"core": "w " * 300, "now": "w " * 100, "road": "w " * 90, "handover": "w " * 150}
    H = {"purpose": "p", "dont_assume": ["x"], "read_first": ["ledger 69"]}
    must(problems(ok, H, [("ledger 69", "w " * 900, None)]) == [], "a start within every cap was refused")
    for k in ok:
        must(any(k in p for p in problems({**ok, k: "w " * (CAPS[k] + 1)}, H, [])), f"a {k} one word past its cap was let through")
    must(any("pieces" in p for p in problems(ok, H, [("a 1", "w " * 600, None), ("b 2", "w " * 401, None)])), "pieces past their cap were let through")
    must(any("no handover" in p for p in problems(ok, {}, [])), "a missing handover was let through")
    must(any("purpose" in p for p in problems(ok, {"dont_assume": ["x"]}, [])), "a handover with no purpose was let through")
    must(any("not there" in p for p in problems(ok, H, [("ledger 999", "", "the handover names a piece that is not there: ledger 999")])), "a missing piece did not reach the close")
    s = show(ok, H, [("a 1", "w " * 600, None), ("b 2", "w " * 500, None)])
    must("--- a 1" in s and "--- b 2" not in s and "LEFT OUT" in s and "b 2" in s, "printing past the cap did not say what was left out")
    must("NO HANDOVER" in show(ok, {}, []), "a start with no handover does not say so")
    w = show(ok, H, [("a 1", "piece text", None)], alone=True)
    must("worker of the loop" in w and "Purpose of this session" not in w and "piece text" not in w, "a worker of the loop was shown the handover written for the session with the owner")
    if bad:
        print("start selftest: FAIL\n  - " + "\n  - ".join(bad))
        return 1
    print("start selftest: every planted truth held")
    return 0


def main(a):
    if a[:1] == ["selftest"]:
        return selftest()
    parts, h, got = gather()
    C = caps()
    if a[:1] == ["--check"]:
        p = problems(parts, h, got, C)
        print("start: clean" if not p else "start: NOT clean\n  - " + "\n  - ".join(p))
        return 1 if p else 0
    if a[:1] == ["--words"]:
        rows = [(k, wc(v)) for k, v in parts.items()] + [("pieces", sum(wc(t) for _, t, _ in got))]
        print("\n".join(f"{n:6d}  {k} (cap {C[k]})" for k, n in rows) + f"\n{sum(n for _, n in rows):6d}  total")
        return 0
    print(show(parts, h, got, alone=os.environ.get("LOOP_AUTONOMOUS") == "1", C=C))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
