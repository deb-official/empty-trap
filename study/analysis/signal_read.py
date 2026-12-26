"""Reader of Pilot N (pilots.md, "Pilot N"; rules fixed there before any run). Exploratory.

Usage (from local/icml2027): python3 -I analysis/signal_read.py ~/research/code/empty-trap-rlp > analysis/signal_read.txt
"""
import os
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

KINDS = ["digit_1", "digit_2", "late", "matched", "all"]
TWIN = {"LZ60": ("LP60", "-1 in place of 0"), "LM10": ("LP10", "divided by the standard deviation"), "LN10": ("LZ10", "divided")}
f = lambda x: "  -  " if x != x else f"{x:.3f}"  # noqa: E731
D = HERE.parent / "data"


def load(folder):
    runs, left = defaultdict(dict), 0
    for d in sorted((D / folder).iterdir()):
        if not (d / "done").exists():
            print("unfinished:", d.name)
            left += 1
            continue
        tag, arm, _, seed = d.name.split("_")
        runs[arm][tag, seed] = e1_read.Run(d, results)
    return runs


new, old = load("signal"), load("late")
ok = True
for arm, rs in new.items():  # the start audit is the twin's: same adapter, same problems
    for k, r in rs.items():
        t = old[TWIN[arm][0]][k]
        if any(abs(x - y) > .02 for x, y in ((r.use("mul", 0), t.use("mul", 0)), (r.ret("mul", 0, "digit_1"), t.ret("mul", 0, "digit_1")))):
            print("START DIFFERS", arm, k)
            ok = False
print("N0. Start audits against Pilot L's:", "ok" if ok else "nothing below is to be read")
if not ok:
    raise SystemExit
silent, use, late = {}, {}, {}
for arm, rs in new.items():
    o = old[TWIN[arm][0]]
    print(f"\n{arm}, update 0 -> 60, products: use; return of {', '.join(KINDS)}; no-rule use at 60; Pilot L's {TWIN[arm][0]} ({TWIN[arm][1]}): use, first digit, no-rule use")
    for k, r in sorted(rs.items()):
        u, d1, lt = r.use("mul", 60), r.ret("mul", 60, "digit_1"), r.ret("mul", 60, "late")
        silent[arm, k], use[arm, k], late[arm, k] = d1 <= .05, u >= .60, lt >= .50  # a missing return counts as false
        t = o[k]
        print(f"  {k[0]:8}{k[1]}  use {f(r.use('mul', 0))} -> {f(u)}   " + "  ".join(f"{f(r.ret('mul', 0, x))}->{f(r.ret('mul', 60, x))}" for x in KINDS)
              + f"   {f(r.use('hash', 60))}   | {f(t.use('mul', 60))} {f(t.ret('mul', 60, 'digit_1'))} {f(t.use('hash', 60))}")
print("\nPredictions")


def say(name, text, arm, d, also=None):
    xs = [v and (also is None or also[k]) for k, v in d.items() if k[0] == arm]
    t = sum(xs)
    if len(xs) < 12:
        v = "not judged (runs missing)"
    elif name == "N1":
        v = "HOLDS" if t >= 6 else "FAILS" if t <= 3 else "undecided"
    else:
        v = "HOLDS" if t >= 10 else "FAILS" if t <= 6 else "undecided"
    print(f"  {name} {arm}: {text}: {t} of {len(xs)}  {v}")


say("N1", "first-digit plant at most 0.05 and use at least 0.60", "LZ60", silent, use)
say("N2", "first-digit plant at most 0.05", "LM10", silent)
say("N3", "use at least 0.60", "LM10", use)
say("N4", "first-digit plant at most 0.05", "LN10", silent)
say("N5", "late-digit plant at least 0.50", "LM10", late)
print("\nOver training, products: median (range) of the first-digit return and of the use at 0, 2, 5, 10, 20, 40, 60")
for arm, rs in list(new.items()) + [(a, old[a]) for a in ("LP60", "LP10", "LZ10")]:
    for s in (0, 2, 5, 10, 20, 40, 60):
        x = [y for r in rs.values() if (y := r.ret("mul", s, "digit_1")) == y]
        w = [r.use("mul", s) for r in rs.values()]
        print(f"  {arm} {s:3d}  return {median(x):.3f} ({min(x):.3f} to {max(x):.3f})   use {median(w):.3f} ({min(w):.3f} to {max(w):.3f})")
