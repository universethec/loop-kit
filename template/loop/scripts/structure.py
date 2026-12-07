# The tree, and whether the code keeps to it: structure first (the owner, 2026-11-23: "ALWAYS start with the file
# structure, to be populated, then we find relations there and build it file by file"; "now we are working on a
# folder, what does this folder do? where are we short on this folder? what other folder do we need to strengthen?
# ... otherwise you have nowhere to point").
#
# loop/structure.json is the tree, written to be read: the places from top to bottom, each with its one job, what it
# takes and gives, and the paths that are it; the rules; and the links that break a rule today (the known breaks).
# This program reads the code (every file and what it imports), puts each file in its place, and reads the links
# between places. It is a reflexion model (Murphy, Notkin and Sullivan, 1995): the tree we want, the code we have, and
# where the two differ. A place with no file yet is not a fault: it is the work still to do, with an address.
#
#   structure.py                    how the tree stands, one screen
#   structure.py --place ID         one place: its job, its files, what it uses, who uses it, where it is short
#   structure.py --check            exit 1, once the tree is locked, on: a code file in no place or in two, a link that
#                                   breaks a rule and is not a known break, a known break that is mended and still listed
#   structure.py --brief            the start screen's lines: the tree, and the place NOW says we are in
#   structure.py lock "<the owner's words>"   the owner accepts the tree: it is locked, today's breaks become the known ones
#   structure.py selftest           planted breaks: each must be refused
#
# THE RULES IT HOLDS. A place uses only the places above it in the list; the places in `base` may be used by all; the
# places of one `peers` group never use each other; a place in `only_read` may read anything. A place, a rule or the
# order changes only with the owner's words (`lock` again, which keeps every earlier lock in its history).
#
# WHAT IT CANNOT SAY. A link is one file importing another (Python, JavaScript, TypeScript); a call through a name
# passed in, a file read at run time or a shell command is not seen. Which path belongs to which place is written by
# hand in the tree; this program only refuses a code file that has none. That a place does its job is its own tests'
# to say. Stdlib only. Run with python3 -I.
import datetime as dt
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit  # noqa: E402

TREE = "loop/structure.json"
CODE_EXT = [".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"]
SKIP = ["loop/*", ".claude/*", "node_modules/*"]
NOT_SAID = "(not said yet"


def load(root):
    p = Path(root) / TREE
    return json.loads(p.read_text()) if p.exists() else None


def listing(root, S):
    """Every code file of the project, as paths from its root (git's own list where there is one)."""
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root, capture_output=True, text=True)
    names = r.stdout.splitlines() if r.returncode == 0 else [str(p.relative_to(root)) for p in Path(root).rglob("*") if p.is_file()]
    code = S.get("code") or {}
    ext, skip = tuple(code.get("ext") or CODE_EXT), list(code.get("skip") or []) + SKIP
    return sorted(n for n in names if n.endswith(ext) and not any(fnmatch.fnmatch(n, g) for g in skip) and (Path(root) / n).exists())


PY = re.compile(r"^[ \t]*(?:from[ \t]+([.\w]+)[ \t]+import[ \t]+([\w., \t*()]+)|import[ \t]+([\w., \t]+))", re.M)
JS = re.compile(r"""(?:\bfrom|\bimport|\brequire\(|\bimport\()\s*['"](\.{1,2}/[^'"]+)['"]""")


def imports(path, text, files):
    """The project's own files that this file imports."""
    out, here = set(), Path(path).parent
    norm = lambda p: str(Path(*[x for x in Path(p).parts])) if str(p) not in ("", ".") else ""

    def up(base, name):  # resolve "a/b" against a folder, the way '..' walks up
        parts = [x for x in (Path(base) / name).parts]
        stack = []
        for x in parts:
            if x == "..":
                if stack:
                    stack.pop()
            elif x != ".":
                stack.append(x)
        return "/".join(stack)

    if path.endswith(".py"):
        for m in PY.finditer(text):
            mods = []
            if m.group(1):
                dots = len(m.group(1)) - len(m.group(1).lstrip("."))
                mod = m.group(1).lstrip(".").replace(".", "/")
                names = [x.strip().split(" as ")[0].strip("() ") for x in m.group(2).split(",")]
                bases = [up(here, "/".join([".."] * (dots - 1)))] if dots else [""] + [str(p) for p in [here, *here.parents] if str(p) != "."]
                for b in bases:
                    root = up(b, mod) if mod else norm(b)
                    mods += [root] + [f"{root}/{n}" if root else n for n in names if n and n != "*"]
            else:
                for x in m.group(3).split(","):
                    mod = x.strip().split(" as ")[0].strip().replace(".", "/")
                    mods += [up(b, mod) for b in [""] + [str(p) for p in [here, *here.parents] if str(p) != "."]]
            for c in mods:
                for cand in (c + ".py", c + "/__init__.py"):
                    if cand in files and cand != path:
                        out.add(cand)
    else:
        for m in JS.finditer(text):
            c = up(here, m.group(1))
            stem = re.sub(r"\.(js|mjs|cjs|jsx)$", "", c)
            for cand in [c] + [x + e for x in (c, stem) for e in CODE_EXT] + [f"{c}/index{e}" for e in CODE_EXT]:
                if cand in files and cand != path:
                    out.add(cand)
                    break
    return out


def relate(root, S, files=None, read=None):
    """The code set against the tree: each file's place, the links between places, and which break a rule."""
    files = listing(root, S) if files is None else files
    read = read or (lambda n: (Path(root) / n).read_text(errors="replace"))
    fs, order = set(files), [p["id"] for p in S["places"]]
    homes = {f: [p["id"] for p in S["places"] if any(fnmatch.fnmatch(f, g) for g in p.get("paths") or [])] for f in files}
    place = {f: h[0] for f, h in homes.items() if len(h) == 1}
    base, only_read, peers = set(S.get("base") or []), set(S.get("only_read") or []), [set(g) for g in S.get("peers") or []]

    def verdict(a, b):
        if b in base or a in only_read:
            return "ok"
        if any(a in g and b in g for g in peers):
            return "peers"
        return "ok" if order.index(b) < order.index(a) else "up"

    links = {}
    for f in files:
        if f not in place:
            continue
        for t in sorted(imports(f, read(f), fs)):
            if t in place and place[t] != place[f]:
                L = links.setdefault((place[f], place[t]), {"a": place[f], "b": place[t], "v": verdict(place[f], place[t]), "pairs": []})
                L["pairs"].append((f, t))
    found = {f"{L['a']}>{L['b']}:{t}" for L in links.values() if L["v"] != "ok" for _, t in L["pairs"]}
    known = set(S.get("known_breaks") or [])
    made = {pid: [f for f in files if place.get(f) == pid] for pid in order}
    return {"files": files, "made": made, "links": list(links.values()), "broken": [L for L in links.values() if L["v"] != "ok"],
            "unplaced": [f for f, h in homes.items() if not h], "twice": [f for f, h in homes.items() if len(h) > 1],
            "fresh": sorted(found - known), "mended": sorted(known - found)}


def shape_problems(S):
    """What is wrong with the tree file itself, whether or not it is locked."""
    out, ids = [], [p.get("id") for p in S.get("places") or []]
    for p in S.get("places") or []:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(p.get("id") or "")):
            out.append(f"place {p.get('id')!r}: an id is lower-case letters, digits and dashes")
        if not str(p.get("job") or "").strip():
            out.append(f"place {p.get('id')}: it has no job; a place is one job, said in one line")
        if not p.get("paths"):
            out.append(f"place {p.get('id')}: it names no path, so no file could ever be it")
    out += [f"place {i}: named twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for k in ("base", "only_read"):
        out += [f"'{k}' names {x!r}, which is not a place" for x in S.get(k) or [] if x not in ids]
    out += [f"a peers group names {x!r}, which is not a place" for g in S.get("peers") or [] for x in g if x not in ids]
    return out


def stage_problems(root, S, dirs=None, has=None):
    """Stage folders (structure.json "stages": the top folders in the order the work is done; "beside": the other
    top folders allowed, e.g. where finished work lives and a workbench). Each stage holds the same drawers:
    method.md (how the stage is done), research/, tools/, checks/. Held from the day the list is written:
    a stage that is not there, a stage with no method.md, and a top folder that is neither a stage nor beside."""
    stages = S.get("stages") or []
    if not stages:
        return []
    root = Path(root)
    if dirs is None:
        dirs = sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    has = has or (lambda p: (root / p).is_file())
    ok = set(stages) | set(S.get("beside") or []) | {"loop", "node_modules"}
    out = [f"stage {s}: the folder is not there" for s in stages if s not in dirs]
    out += [f"stage {s}: it has no method.md; a stage says how it is done, on one page" for s in stages if s in dirs and not has(f"{s}/method.md")]
    out += [f"{d}/: a folder at the top that is neither a stage nor listed beside them" for d in dirs if d not in ok]
    return out


def problems(S, R):
    """What a close refuses. Before the owner locks the tree it is a draft: only its own shape is held."""
    out = shape_problems(S)
    if not S.get("locked"):
        return out
    out += [f"{f}: a code file in no place of the tree" for f in R["unplaced"]]
    out += [f"{f}: a code file in two places of the tree" for f in R["twice"]]
    out += [f"{k}: a link that breaks a rule and is not a known break" for k in R["fresh"]]
    out += [f"{k}: a known break that is mended; take it off the list so it cannot come back unseen" for k in R["mended"]]
    return out


def now_place(root):
    """The place NOW says we are in ('Place: <id>' in its entry), or None."""
    now = Path(root) / "loop" / "HANDOFF.md"
    m = re.search(r"Place:\s*`?([a-z0-9][a-z0-9-]*)", now.read_text()) if now.exists() else None
    return m.group(1) if m else None


def now_problems(root, S):
    here = now_place(root)
    return [f"NOW says we are in the place '{here}', and the tree has no such place"] if here and here not in [p["id"] for p in S["places"]] else []


def short(S, R, pid):
    """Where one place is short, in plain lines."""
    p = next(x for x in S["places"] if x["id"] == pid)
    out = []
    if str(p.get("job") or "").startswith(NOT_SAID):
        out.append("its job is not said yet")
    if not R["made"][pid]:
        out.append("no file yet")
    n = sum(len(L["pairs"]) for L in R["broken"] if pid in (L["a"], L["b"]))
    if n:
        out.append(f"{n} link(s) here break a rule")
    out += [f"missing: {m}" for m in p.get("missing") or []]
    return out


def status(S, R):
    built = sum(1 for p in S["places"] if R["made"][p["id"]])
    lock = S.get("locked")
    out = [f"THE TREE ({'locked ' + lock['date'] if lock else 'a draft: not locked; the owner locks it with their words'}): "
           f"{len(S['places'])} places, {built} with code, {len(S['places']) - built} still empty · {len(R['files'])} code files · "
           f"{len(R['links'])} links between places, {len(R['broken'])} break a rule"]
    for p in S["places"]:
        s = short(S, R, p["id"])
        out.append(f"  {p['id']:<14} {len(R['made'][p['id']]):>3} file(s) · {p['job'][:90]}" + (f" · SHORT: {'; '.join(s)}" if s else ""))
    if R["unplaced"]:
        out.append(f"in no place ({len(R['unplaced'])}): " + ", ".join(R["unplaced"][:8]) + (" …" if len(R["unplaced"]) > 8 else ""))
    pr = problems(S, R)
    out.append(f"PROBLEMS ({len(pr)}):\n  " + "\n  ".join(pr) if pr else "check: clean")
    return "\n".join(out)


def card(S, R, pid):
    p = next((x for x in S["places"] if x["id"] == pid), None)
    if p is None:
        return f"no such place: {pid}. Places: {' '.join(x['id'] for x in S['places'])}"
    row = lambda L, other: f"  {' ' if L['v'] == 'ok' else '!'} {other}: " + "; ".join(sorted({f'{a} -> {b}' for a, b in L["pairs"]}))[:300] + ("" if L["v"] == "ok" else "   BREAKS A RULE")
    us, ds = [L for L in R["links"] if L["a"] == pid], [L for L in R["links"] if L["b"] == pid]
    out = [f"{p.get('name') or pid} ({pid})", f"  job: {p['job']}"]
    out += [f"  {k}: {p[k]}" for k in ("takes", "gives") if p.get(k)]
    out.append("  files: " + (", ".join(R["made"][pid][:20]) + (" …" if len(R["made"][pid]) > 20 else "") if R["made"][pid] else "none yet"))
    out += [f"it uses ({len(us)}):"] + [row(L, L["b"]) for L in us] + [f"it is used by ({len(ds)}):"] + [row(L, L["a"]) for L in ds]
    s = short(S, R, pid)
    out.append("short here: " + ("; ".join(s) if s else "nothing"))
    return "\n".join(out)


def brief(root):
    """The start screen's lines. Never fails the start: a broken tree file is said, not raised."""
    try:
        S = load(root)
        if S is None:
            return ["--- THE TREE: none yet. Structure first: propose the places (loop/structure.json), each with one job, before the road."]
        R = relate(root, S)
        built = sum(1 for p in S["places"] if R["made"][p["id"]])
        out = [f"--- THE TREE ({'locked' if S.get('locked') else 'a draft, not locked'}): {len(S['places'])} places, {len(S['places']) - built} still empty · "
               f"{len(R['broken'])} links break a rule · one place: structure.py --place <id>"]
        here = now_place(root)
        p = next((x for x in S["places"] if x["id"] == here), None)
        if p:
            s = short(S, R, here)
            out.append(f"we are in: {p.get('name') or here} ({here}): {p['job'][:160]}" + (f" · short: {'; '.join(s)[:160]}" if s else ""))
        else:
            out.append("NOW names no place of the tree: say which place the work is in ('Place: <id>' in the line) before starting it")
        pr = problems(S, R) + now_problems(root, S) + stage_problems(root, S)
        if pr:
            out.append(f"THE TREE HAS {len(pr)} PROBLEM(S): {pr[0][:200]}")
        return out
    except Exception as e:  # noqa: BLE001
        return [f"--- THE TREE: could not be read ({e})"]


def lock(root, words):
    S = load(root)
    if S is None:
        return 1, "there is no tree to lock (loop/structure.json)"
    if not words.strip():
        return 1, "a lock carries the owner's own words"
    bad = shape_problems(S)
    R = relate(root, S)
    bad += [f"{f}: a code file in no place" for f in R["unplaced"]] + [f"{f}: a code file in two places" for f in R["twice"]]
    if bad:
        return 1, "the tree cannot be locked yet:\n  " + "\n  ".join(bad)
    was = S.get("locked")
    S["locked"] = {"date": dt.date.today().isoformat(), "words": words.strip(), "history": ((was.get("history") or []) + [{"date": was["date"], "words": was["words"]}]) if was else []}
    S["known_breaks"] = sorted({f"{L['a']}>{L['b']}:{t}" for L in R["broken"] for _, t in L["pairs"]})
    (Path(root) / TREE).write_text(json.dumps(S, ensure_ascii=False, indent=1) + "\n")
    return 0, f"the tree is locked: {len(S['places'])} places, {len(S['known_breaks'])} known break(s), to go down only"


def selftest():
    bad, n = [], 0

    def must(ok, what):
        nonlocal n
        n += 1
        if not ok:
            bad.append(what)

    P = lambda i, *paths, **k: {"id": i, "name": i, "job": f"the {i}", "paths": list(paths), **k}
    S = {"locked": {"date": "d", "words": "yes"}, "places": [P("laws", "laws/*"), P("core", "core/*"), P("one", "steps/one.py"), P("two", "steps/two.py"), P("run", "run/*"), P("look", "look/*")],
         "base": ["laws"], "peers": [["one", "two"]], "only_read": ["look"], "known_breaks": []}
    code = {"laws/n.py": "X = 1\n", "core/a.py": "from laws import n\n", "steps/one.py": "from core import a\nimport laws.n\n", "steps/two.py": "from core.a import x\n",
            "run/go.py": "from steps import one, two\n", "look/see.py": "from run import go\nfrom steps.one import x\n"}

    def run(extra=None, tree=None):
        c = {**code, **(extra or {})}
        return problems(tree or S, relate(".", tree or S, sorted(c), lambda f: c[f]))

    must(run() == [], f"a tree the code keeps to is clean ({run()})")
    must(any("one>two:steps/two.py" in p for p in run({"steps/one.py": "from steps import two\n"})), "two peers that use each other are refused")
    must(any("core>run:run/go.py" in p for p in run({"core/a.py": "from run import go\n"})), "a link that points upward is refused")
    must(any("lost/x.py: a code file in no place" in p for p in run({"lost/x.py": "x = 1\n"})), "a code file in no place is refused")
    must(any("in two places" in p for p in run(tree={**S, "places": S["places"] + [P("again", "core/*")]})), "a file in two places is refused")
    must(run({"core/a.py": "from run import go\n"}, {**S, "known_breaks": ["core>run:run/go.py"]}) == [], "a known break is let through")
    must(any("mended" in p for p in run(tree={**S, "known_breaks": ["core>run:run/go.py"]})), "a mended break still on the list is refused")
    must(run({"look/see.py": "from run import go\nfrom core import a\n"}) == [], "a place that only reads may read anything")
    must(run({"lost/x.py": "x = 1\n", "core/a.py": "from run import go\n"}, {**S, "locked": None}) == [], "a draft tree refuses nothing but its own shape")
    must(any("no job" in p for p in run(tree={**S, "locked": None, "places": S["places"] + [{"id": "empty", "paths": ["e/*"]}]})), "a place with no job is refused, draft or not")
    js = {"a/x.ts": "import { y } from '../b/y.js'\n", "b/y.ts": "export const y = 1\n"}
    T = {"locked": {"date": "d", "words": "w"}, "places": [P("a", "a/*"), P("b", "b/*")], "known_breaks": []}
    must(any("a>b:b/y.ts" in p for p in problems(T, relate(".", T, sorted(js), lambda f: js[f]))), "a TypeScript import across places is read, and refused when it points upward")
    if bad:
        print("structure selftest: FAILED: " + "; ".join(bad))
        return 1
    print(f"structure selftest: ALL GREEN · {n} controls")
    return 0


def stage_selftest():
    S = {"stages": ["0-core", "1-ideas"], "beside": ["films"]}
    yes = lambda p: True
    bad = []
    if stage_problems(".", S, ["0-core", "1-ideas", "films", "loop"], yes):
        bad.append("a clean set of stage folders was refused")
    if not any("not there" in p for p in stage_problems(".", S, ["0-core", "films"], yes)):
        bad.append("a missing stage folder was let through")
    if not any("no method.md" in p for p in stage_problems(".", S, ["0-core", "1-ideas"], lambda p: p.startswith("0-core"))):
        bad.append("a stage with no method was let through")
    if not any("toolkit/" in p for p in stage_problems(".", S, ["0-core", "1-ideas", "toolkit"], yes)):
        bad.append("a top folder that is no stage was let through")
    if stage_problems(".", {}, ["anything"], yes):
        bad.append("a project with no stage folders was held to them")
    return bad


def main(argv):
    if argv[:1] == ["selftest"]:
        b = stage_selftest()
        if b:
            print("structure selftest (stages): FAIL\n  - " + "\n  - ".join(b))
            return 1
        return selftest()
    root = kit.ROOT
    if argv[:1] == ["lock"]:
        rc, said = lock(root, argv[1] if len(argv) > 1 else "")
        print("structure: " + said)
        return rc
    if "--brief" in argv:
        print("\n".join(brief(root)))
        return 0
    S = load(root)
    if S is None:
        print("structure: no tree yet (loop/structure.json). Structure first: propose the places, each with one job, before the road.")
        return 0
    R = relate(root, S)
    if "--place" in argv:
        print(card(S, R, argv[argv.index("--place") + 1]))
        return 0
    if "--check" in argv:
        pr = problems(S, R) + now_problems(root, S) + stage_problems(root, S)
        for p in pr:
            kit.catch("structure", p)
        print("structure: NOT CLEAN\n  " + "\n  ".join(pr) if pr else "structure: clean")
        return 1 if pr else 0
    print(status(S, R))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
