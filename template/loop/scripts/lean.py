#!/usr/bin/env python3
# Only what helps: what a session is handed before its first thought, held to its size and to the owner's lines.
#
# Words piled on a session make it worse, not better, and a cut made carelessly loses the lines that mattered. So:
#   - everything read at the start is counted in words, on what is actually read (the instructions, CLAUDE.md, and
#     the start screen, brief.py), each against a cap: to add a line, cut one;
#   - a rule a program already holds is not written in the instructions; the program says it when it refuses;
#   - the lines that are the owner's are listed under 'keeps' in loop/qa/how.json, and a commit is refused while one
#     of them is in neither CLAUDE.md, a `how` topic nor a working rule: a line of the owner's is moved, never cut;
#   - a session gets smarter from the one before it, not from more rules: 'learned' in loop/qa/how.json holds the
#     few things that tripped an earlier session, one short line each, capped in lines and in words.
#
#   python3 -I loop/scripts/lean.py            the count of each part against its cap
#   python3 -I loop/scripts/lean.py --check    exit 1 with one line per problem (the commit hook runs it)
#   python3 -I loop/scripts/lean.py selftest   planted truths
#
# Caps: kit.json "words" (core, start, learned_lines, learned_line_words). Printing the start never refuses (a
# session must not start blind); the check refuses at the commit, while the session that wrote too much is still
# there to cut it. It cannot say that a line helps: only that the whole stays small and the owner's lines are there.
# Nothing here writes. Stdlib only.
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit  # noqa: E402


def wc(text):
    return len(text.split())


def flat(text):
    return " ".join(text.lower().split())


def problems(core, start, how, rules, caps):
    """One line per problem. core, start: the texts read; how: loop/qa/how.json; rules: the working rules' text."""
    out = [f"{name} is {wc(text)} words; the cap is {caps[k]}: cut it, anything added pushes something out"
           for k, name, text in (("core", "CLAUDE.md", core), ("start", "the start screen", start)) if wc(text) > caps[k]]
    topics = how.get("topics") or {}
    held = flat("\n".join([core, rules, *[str(v) for v in topics.values()]]))
    for k in how.get("keeps") or []:
        if not k.get("phrase") or not k.get("holds"):
            out.append("a line under 'keeps' must give its phrase and what it holds")
        elif flat(k["phrase"]) not in held:
            out.append(f"a line of the owner's is gone: '{k['phrase']}' ({k['holds']}): put it back, in CLAUDE.md or behind a `how` topic")
    learned = how.get("learned") or []
    if len(learned) > caps["learned_lines"]:
        out.append(f"'learned' holds {len(learned)} lines, past its cap of {caps['learned_lines']}: merge two or drop one")
    out += [f"a line of 'learned' is {wc(str(x))} words, past the cap of {caps['learned_line_words']}: say it shorter"
            for x in learned if wc(str(x)) > caps["learned_line_words"]]
    return out


def gather(root):
    root = Path(root)
    read = lambda p: (root / p).read_text() if (root / p).exists() else ""  # noqa: E731
    import brief
    how = json.loads(read("loop/qa/how.json") or "{}")
    rules = " ".join(str(r.get("rule", "")) for r in json.loads(read("loop/qa/memory.json") or "{}").get("rules", []))
    return read("CLAUDE.md"), brief.text(root), how, rules, kit.conf(root)["words"]


def selftest():
    bad = []
    must = lambda ok, what: ok or bad.append(what)  # noqa: E731
    C = {"core": 10, "start": 20, "learned_lines": 2, "learned_line_words": 4}
    H = {"topics": {"go": "Build it. Never  push by hand."}, "keeps": [{"phrase": "never push", "holds": "the owner's"}], "learned": ["read the code first"]}
    must(problems("w " * 10, "w " * 20, H, "", C) == [], "a start within every cap, with the owner's line behind a lookup, was refused")
    must(any("CLAUDE.md is 11 words" in p for p in problems("w " * 11, "", H, "", C)), "instructions one word past the cap were let through")
    must(any("start screen is 21 words" in p for p in problems("", "w " * 21, H, "", C)), "a start screen one word past the cap was let through")
    must(any("is gone: 'never push'" in p for p in problems("", "", {**H, "topics": {}}, "", C)), "a cut line of the owner's was let through")
    must(problems("NEVER push", "", {**H, "topics": {}}, "", C) == [] and problems("", "", {**H, "topics": {}}, "never push", C) == [],
         "a line of the owner's moved to the core or to a working rule was called gone")
    must(any("must give" in p for p in problems("", "", {**H, "keeps": [{"phrase": "x"}]}, "", C)), "a keep that does not say what it holds was let through")
    must(any("merge two or drop one" in p for p in problems("", "", {**H, "learned": ["a", "b", "c"]}, "", C)), "a third learned line past a cap of two was let through")
    must(any("say it shorter" in p for p in problems("", "", {**H, "learned": ["one two three four five"]}, "", C)), "a learned line past its length was let through")
    must(problems("", "", {}, "", C) == [], "a project with no lookup file yet was refused")
    if bad:
        print("lean selftest: FAIL\n  - " + "\n  - ".join(bad))
        return 1
    print("lean selftest: ok · a word past a cap is refused · a cut line of the owner's is refused, a moved one is not · learned stays small")
    return 0


def main(a):
    if a[:1] == ["selftest"]:
        return selftest()
    core, start, how, rules, caps = gather(kit.ROOT)
    if a[:1] == ["--check"]:
        p = problems(core, start, how, rules, caps)
        if p:
            kit.catch("lean:words", p[0], root=kit.ROOT)
            print("lean: NOT clean\n  - " + "\n  - ".join(p), file=sys.stderr)
            return 1
        print("lean: clean")
        return 0
    rows = [("the instructions (CLAUDE.md)", wc(core), caps["core"], "words"), ("the start screen", wc(start), caps["start"], "words"),
            ("learned by earlier sessions", len(how.get("learned") or []), caps["learned_lines"], "lines")]
    print("\n".join(f"{n:6d} of {cap:5d} {unit} · {name}" for name, n, cap, unit in rows))
    print(f"{wc(core) + wc(start):6d} words read before the first thought · {len(how.get('keeps') or [])} lines of the owner's kept · "
          f"{len(how.get('topics') or {})} topics behind `questions.py how`")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
