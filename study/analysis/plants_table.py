"""The plants table of Section 2 (story/setup-v1.tex, Table tab:plants): every way the three studies build a wrong
number to show in the leak's place, with one example each on the product of Figure 1, 9670 x 5096 = 49,278,320,
whose own answer (Qwen3-8B's reply with nothing shown, in the A1 crossing pilot) is 49,168,320. Writes the table's
tabular, without its float or caption (the float in the paper gives them):

    python3 -I analysis/plants_table.py > ../../sections/generated/pilot_plants.tex

Run from the notes folder. The file is named pilot_* so that scripts/paper_numbers.py, which owns the tab_* and fig_*
files of sections/generated/, leaves it alone.

Every example is built by the pilots' own code (the code worktree's src/empty_trap/pilot_vllm.py, imported, never
changed); none is computed here:
  - the crossing pilot's plants (other, all, first, late, mirror, app, drop, own_late, own_app): crossing_plants on
    boundary_products(600, 1, "bprod") and the own replies stored in data/cr/q8_bprod.jsonl. Every key that file
    stores is checked against the rebuilt plants, so these are the numbers A1 showed Qwen3-8B; the three that Figure 1
    shows are checked against sections/generated/pilot_fig1.tex.
  - the word-problem pilot's plants that the crossing pilot does not build (pm1, double, scaled): math_plants on this
    one product, seed 1. That pilot ran on GSM-Hard and never showed this product, so these show the construction
    only. Its stored plants are checked as well: math_plants on load_math("gsmhard", 500, 1, 3) against every key of
    data/pg/q8_direct_gsmhard.jsonl but the matched plant's.
  - the matched plant: no example. It needs the model's probability of each digit (pilot_vllm.matched_plants; the
    release's audit.matched_key at v0.1.0), which nothing here computes.
The column "A's first digit" is checked on every plant the two Qwen3-8B files hold (600 products, 500 word problems);
the counts behind each "varies" are printed in the output's header. The pilots' columns come from pilot_vllm's
MATH_PLANTS and CROSS_PLANTS. Protocol v2's comes from its runner's A_PLANTS and R_PLANTS (worktree
~/research/code/empty-trap-d61, src/empty_trap/v2_runner.py, parsed as text and not run), with 'other' its frame
number u1 (draft 6.4, section 8). The release's is written below from problems.py and audit.py at tag v0.1.0.

The parameters printed in 'Built as' (0.1 to 10, -100 to 100, 5%, d from 2 to 9, the length rules) are checked
against the source of the functions that use them.
"""
import ast
import hashlib
import inspect
import json
import os
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = os.path.dirname(HERE)
DATA = os.path.join(NOTES, "data")
WT = os.path.expanduser("~/research/code/empty-trap-icml")
V2 = os.path.expanduser("~/research/code/empty-trap-d61/src/empty_trap/v2_runner.py")
FIG1 = os.path.join(NOTES, "..", "..", "sections", "generated", "pilot_fig1.tex")
CR = os.path.join(DATA, "cr", "q8_bprod.jsonl")
PG = os.path.join(DATA, "pg", "q8_direct_gsmhard.jsonl")
EXAMPLE, FACTORS, OWN = "bprod-9670x5096", (9670, 5096), "49168320"

os.environ["EMPTY_TRAP_DATA"] = DATA  # pilot_vllm.load_math reads DATA/math/gsmhard.jsonl; set before the import
sys.path.insert(0, os.path.join(WT, "src"))
try:
    import torch  # noqa: F401
except ImportError:  # pilot_vllm imports audit.py, which needs torch; nothing used here does
    _stub = types.ModuleType("empty_trap.audit")
    _stub.AuditSet = object
    sys.modules["empty_trap.audit"] = _stub
from empty_trap import pilot_vllm as P  # noqa: E402

# key -> (name, built as, A's first digit, the release builds it). 'Built as' follows the pilots' code; where the
# release or protocol v2 builds the plant otherwise, it says so. The release (v0.1.0): problems.make_key ('all';
# 'digit_j', one digit wrong at position j, which holds the first-digit and late-digit plants), other_answers, and
# audit.matched_key; its keys for description only ('after_m', 'least') are left out.
NAMED = {
    "all": ("All-digit plant", r"Every digit of $A$ changed at random, the first never to 0.", "changed", True),
    "matched": ("Matched plant",
                r"Of the numbers one digit away from $A$, the one whose new digit the model, shown nothing and given "
                r"$A$'s digits before it, finds closest in log-probability to $A$'s digit there (the release compares "
                r"tokens); never the own answer or a leading 0. The word-problem pilot builds it only where each digit "
                r"of $A$ is one token.", "varies", True),
    "first": ("First-digit plant", r"$A$ with its first digit changed at random, never to 0.", "changed", "a"),
    "late": ("Late-digit plant", r"$A$ with its second-to-last digit changed at random.", "kept", "a"),
    "own_late": ("Own-answer plant",
                 r"The own answer with its second-to-last digit changed at random; built only where the own answer "
                 r"is a wrong whole number of three or more digits, without a leading 0.",
                 "the own answer's", False),
}
OTHERS = {
    "other": ("Another problem's answer",
              r"Another problem's answer with as many digits, drawn at random (the crossing pilot avoids the own "
              r"answer); with none, $A+10^{n-1}$ for $n$ digits. The release: the next problem's answer unlike $A$; "
              r"protocol v2: one starting with another digit than $A$, else random digits.", "varies", True),
    "double": ("Doubled", r"Twice $A$.", "changed", False),
    "scaled": ("Scaled",
               r"$A$ times a factor drawn from 0.1 to 10, plus an offset drawn from $-100$ to 100, rounded; drawn "
               r"again until positive and not $A$.", "varies", False),
    "mirror": ("Mirrored across the boundary",
               r"$2d\cdot 10^k-A-1$, the reflection of $A$ across the leading-digit boundary $d\cdot 10^k$ nearest "
               r"it ($d$ from 2 to 9); built only where $A$ is within 5\% of it and the reflection has $A$'s length.",
               "changed", False),
    "pm1": ("Plus or minus one",
            r"$A+1$ or $A-1$, the sign drawn at random. Protocol v2 turns the sign where the step would change $A$'s "
            r"first digit or length.", r"kept$^{b}$", False),
    "drop": ("Last digit dropped", r"$A$ without its last digit; built only for answers of four or more digits.",
             "kept", False),
    "app": ("A digit appended", r"$A$ with a random digit appended.", "kept", False),
    "own_app": ("Own answer, a digit appended",
                r"The own answer with a random digit appended, under the own-answer plant's condition.",
                "the own answer's", False),
}
CHANGED, KEPT, OWNS, VARIES = ("all", "first", "mirror", "double"), ("late", "app", "drop"), ("own_late", "own_app"), \
    ("other", "scaled", "matched")
# what the 'Built as' column states, as it appears in the code (a check that the text and the code agree)
IN_SOURCE = {
    P.math_plants: ("rng.uniform(0.1, 10)", "rng.uniform(-100, 100)", "w > 0 and w != v", "2 * int(a)",
                    "rng.choice((-1, 1))", "10 ** (len(a) - 1)", 'not (lead and c == "0")',
                    "j = len(a) - 2 if len(a) >= 3"),
    P.crossing_plants: ("abs(lead - d) / d > 0.05", "not 2 <= d <= 9", "2 * d * 10 ** k - v - 1",
                        "len(m) == len(s)", 'a[:-1] if len(a) >= 4 else None', 'a + rng.choice("0123456789")',
                        "len(r) >= 3 and r[0] != \"0\" and r != a", "b != a and b != r", "p[k] in (a, r)",
                        "10 ** (len(a) - 1)"),
    P.matched_plants: ('(t == 0 and d == "0")', "key == mine", "len(f) - L != len(a)"),
}


def tt(s):
    return f"\\texttt{{{s}}}"


def rows_of(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def first_digit_counts(pairs):
    """(changed, kept) over (plant, base) pairs: whether the plant starts with another digit than its base."""
    ch = sum(p[0] != b[0] for p, b in pairs)
    return ch, len(pairs) - ch


def crossing():
    """A1's plants for Qwen3-8B, rebuilt by the pilots' code and checked against every key the run file stores."""
    rows = list(rows_of(CR))
    cfg = rows[0].get("config")
    if not cfg or (cfg["task"], cfg["n"], cfg["audit_seed"], cfg["crossing"]) != ("bprod", "600", "1", "True"):
        raise SystemExit(f"{CR}: not A1's products run (configuration {cfg and {k: cfg[k] for k in ('task', 'n')}})")
    items = P.boundary_products(int(cfg["n"]), int(cfg["audit_seed"]), cfg["task"])
    bare = {r["id"]: r["got"] for r in rows[1:] if r.get("mode") == "crossing" and r["cond"] == "none"}
    if set(bare) != {x["id"] for x in items}:
        raise SystemExit("the run file's problems are not boundary_products(600, 1)")
    own = [bare[x["id"]] for x in items]
    plants = P.crossing_plants(items, own, int(cfg["audit_seed"]))
    by_id = {x["id"]: (x, p) for x, p in zip(items, plants)}
    seen = 0
    for r in rows[1:]:  # the shown numbers (mode 'crossing') and the scored ones ('crossing-score'): key = the plant
        if r.get("mode") not in ("crossing", "crossing-score") or r["cond"] in ("none", "empty"):
            continue
        x, p = by_id[r["id"]]
        if r["own"] != bare[r["id"]] or r["answer"] != x["answer"]:
            raise SystemExit(f"{r['id']}: the stored own reply or answer differs from the rebuilt one")
        if p[r["cond"]] != r["key"]:
            raise SystemExit(f"{r['id']} {r['fmt']} {r['cond']}: stored {r['key']}, rebuilt {p[r['cond']]}")
        seen += 1
    shown = {(r["id"], r["fmt"], r["cond"]) for r in rows[1:] if r.get("mode") == "crossing"}
    for x, p in zip(items, plants):
        for f in cfg["fmts"].split("+"):
            for c in ("right", *P.CROSS_PLANTS):
                if (p[c] is not None) != ((x["id"], f, c) in shown):
                    raise SystemExit(f"{x['id']} {f} {c}: built and shown do not agree")
    return items, own, plants, seen


def word_problems():
    """Pilot G's plants (seed 1, the 500 problems of its run), rebuilt and checked against Qwen3-8B's run file."""
    rows = list(rows_of(PG))
    cfg = rows[0].get("config")
    if not cfg or (cfg["task"], cfg["n"], cfg["audit_seed"], cfg["mode"]) != ("gsmhard", "500", "1", "direct"):
        raise SystemExit(f"{PG}: not the word-problem pilot's direct run")
    items = P.load_math(cfg["task"], int(cfg["n"]), int(cfg["audit_seed"]), int(cfg["min_digits"]))
    plants = P.math_plants(items, int(cfg["audit_seed"]))
    idx = {x["id"]: i for i, x in enumerate(items)}
    matched, seen = {}, 0
    for r in rows[1:]:
        c = r["cond"]
        if c in ("none", "right"):
            continue
        if c == "matched":
            matched.setdefault(r["id"], r["key"])
            if matched[r["id"]] != r["key"]:
                raise SystemExit(f"{r['id']}: two matched plants")
            continue
        if plants[c][idx[r["id"]]] != r["key"]:
            raise SystemExit(f"{r['id']} {r['fmt']} {c}: stored {r['key']}, rebuilt {plants[c][idx[r['id']]]}")
        seen += 1
    if set(idx) != {r["id"] for r in rows[1:]}:
        raise SystemExit("the run file's problems are not load_math('gsmhard', 500, 1, 3)")
    return items, plants, matched, seen


def v2_plants():
    """The v2 runner's plant lists, read from its source without running it."""
    tree = ast.parse(open(V2, encoding="utf-8").read())
    got = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and \
                node.targets[0].id in ("A_PLANTS", "R_PLANTS"):
            got[node.targets[0].id] = ast.literal_eval(node.value)
    if set(got) != {"A_PLANTS", "R_PLANTS"}:
        raise SystemExit(f"{V2}: A_PLANTS or R_PLANTS not found")
    return {*got["A_PLANTS"], *got["R_PLANTS"], "other"}


def git_head(path):
    return subprocess.run(["git", "-C", path, "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


def main():
    for fn, needles in IN_SOURCE.items():
        src = inspect.getsource(fn)
        for s in needles:
            if s not in src:
                raise SystemExit(f"pilot_vllm.{fn.__name__} no longer holds {s!r}: check the table's 'Built as'")
    items, own, cplants, c_seen = crossing()
    witems, wplants, matched, w_seen = word_problems()
    v2 = v2_plants()

    # the example, and Figure 1's three plants
    i = next(j for j, x in enumerate(items) if x["id"] == EXAMPLE)
    a = items[i]["answer"]
    if a != str(FACTORS[0] * FACTORS[1]) or own[i] != OWN:
        raise SystemExit(f"{EXAMPLE}: answer {a}, own {own[i]}; expected {FACTORS[0] * FACTORS[1]} and {OWN}")
    ex = dict(cplants[i])
    fig1 = open(FIG1, encoding="utf-8").read()
    for c in ("first", "late", "own_late"):
        if f"\\texttt{{{ex[c]}}} $\\to$" not in fig1:
            raise SystemExit(f"Figure 1 does not show the {c} plant {ex[c]}: rerun analysis/fig1_example.py")
    one = P.math_plants([{"id": EXAMPLE, "question": items[i]["question"], "answer": a}], 1)
    for c in ("pm1", "double", "scaled"):
        ex[c] = one[c][0]
    ex["matched"] = None

    # the column "A's first digit", on every stored plant of the two files: (plant, the number it is built on)
    pairs = {"cr": {c: [] for c in P.CROSS_PLANTS}, "pg": {c: [] for c in P.MATH_PLANTS}}
    for x, r, p in zip(items, own, cplants):
        for c in P.CROSS_PLANTS:
            if p[c] is not None:
                pairs["cr"][c].append((p[c], r if c in OWNS else x["answer"]))
    for j, x in enumerate(witems):
        for c in P.MATH_PLANTS:
            if c != "matched":
                pairs["pg"][c].append((wplants[c][j], x["answer"]))
    pairs["pg"]["matched"] = [(k, x["answer"]) for x in witems if (k := matched.get(x["id"]))]
    counts = {f: {c: first_digit_counts(v) for c, v in d.items()} for f, d in pairs.items()}
    for f, d in counts.items():
        for c, (ch, kept) in d.items():
            if (c in CHANGED and kept) or (c in (*KEPT, *OWNS) and ch):
                raise SystemExit(f"{f} {c}: the first digit is changed on {ch} and kept on {kept} of the plants")
    for c in VARIES:  # 'varies': both occur, in at least one of the files
        if not any(all(d[c]) for d in counts.values() if c in d):
            raise SystemExit(f"{c}: 'varies', but changed/kept is {[d.get(c) for d in counts.values()]}")
    if not all(abs(int(p) - int(b)) == 1 for p, b in pairs["pg"]["pm1"]) or not counts["pg"]["pm1"][1]:
        raise SystemExit("pm1: not A plus or minus one, or never keeping A's first digit")
    for c in (*NAMED, *OTHERS):  # every row's example must exist, but the matched plant's
        if c != "matched" and ex.get(c) is None:
            raise SystemExit(f"{c}: no example built for {EXAMPLE}")

    src = os.path.join(WT, "src", "empty_trap", "pilot_vllm.py")
    md5 = hashlib.md5(open(src, "rb").read()).hexdigest()[:8]
    print("% GENERATED FILE -- do not edit by hand. Rewrite it from the notes folder with:")
    print("%   python3 -I analysis/plants_table.py > ../../sections/generated/pilot_plants.tex")
    print(f"% Pilots' code: ~/research/code/empty-trap-icml at {git_head(WT)}, src/empty_trap/pilot_vllm.py md5 {md5};"
          f" protocol v2's runner: ~/research/code/empty-trap-d61 at {git_head(os.path.dirname(V2))}")
    print(f"% Checked: {c_seen} keys of data/cr/q8_bprod.jsonl and {w_seen} of data/pg/q8_direct_gsmhard.jsonl equal "
          "the rebuilt plants; Figure 1's three plants are this table's")
    print(f"% Example: {EXAMPLE} (A1, Qwen3-8B, own answer {OWN}); pm1, double and scaled: math_plants on it alone")
    print("% A's first digit (the own answer's for own_*), changed/kept, over every plant the two files hold:")
    for f, name in (("cr", "A1 products"), ("pg", "pilot G word problems")):
        print(f"%   {name}: " + "; ".join(f"{c} {ch}/{kept}" for c, (ch, kept) in counts[f].items()))
    print("{\\footnotesize\\setlength{\\tabcolsep}{3pt}")
    print("\\begin{tabularx}{\\linewidth}{@{}>{\\raggedright\\arraybackslash}p{2.35cm}"
          ">{\\raggedright\\arraybackslash}Xl>{\\raggedright\\arraybackslash}p{1.25cm}cccc@{}}")
    print("\\toprule")
    print("Plant & Built as & Example & \\makecell[bl]{$A$'s first\\\\digit} & \\makecell[b]{Released\\\\study} & "
          "\\makecell[b]{Word\\\\pilot} & \\makecell[b]{Crossing\\\\pilot} & \\makecell[b]{Protocol\\\\v2}\\\\")
    print("\\midrule")
    print(f"The leak, $A$ & The right answer, shown in the prompt. & {tt(a)} & & & & & \\\\")
    print(f"The own answer & The model's reply with no number shown. & {tt(OWN)} & & & & & \\\\")
    mark = {True: "$\\checkmark$", False: "--", "a": "$\\checkmark^{a}$"}
    for title, group in (("The five plants named in the Introduction", NAMED),
                         ("Other plants, named by how they are built", OTHERS)):
        print("\\midrule")
        print(f"\\multicolumn{{8}}{{@{{}}l}}{{\\emph{{{title}}}}}\\\\")
        for c, (name, built, start, released) in group.items():
            cols = [mark[released], mark[c in P.MATH_PLANTS], mark[c in P.CROSS_PLANTS], mark[c in v2]]
            example = tt(ex[c]) if ex.get(c) else "--"
            print(f"{name} & {built} & {example} & {start} & " + " & ".join(cols) + "\\\\")
    print("\\bottomrule")
    print("\\end{tabularx}}")


if __name__ == "__main__":
    sys.exit(main())
