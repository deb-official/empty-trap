"""Reader of Pilots V, W, Y and Z (pilots.md; rules fixed there before any run, amended after rounds 17, 18 and 19 and before any run). Exploratory. Return and
repair as in analysis/e1_read.py. "use" is right with the answer shown less right with another problem's (use_vs_other): the study's own gain takes
off the accuracy with the all-digit plant shown, which is the plant Pilot W trains on; it is printed beside it as "gain".

Usage (from local/icml2027): python3 -I analysis/train_controls_read.py ~/research/code/empty-trap-rlp > analysis/train_controls_read.txt
"""
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
DATA = Path(os.environ.get("CONTROLS_DATA", HERE.parent / "data"))
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

SILENT, COPIES = .05, .5
KINDS = ["digit_1", "digit_2", "late", "matched", "all"]
g = lambda x: "  -  " if x != x else f"{x:.3f}"  # noqa: E731


def load(name):
    runs = defaultdict(dict)
    for d in sorted((DATA / name).iterdir()) if (DATA / name).exists() else []:
        tag, arm, _, seed = d.name.split("_")
        if (d / "done").exists():
            runs[arm][tag, seed] = e1_read.Run(d, results)
        else:
            print("unfinished:", d.name)
    return runs


def rescued_ret(r, step, trap, kind="mul"):
    """Round 19: return over the rescued problems (failed alone, right with the leak), not the release's key, which needs a wrong reply with the
    all-digit plant shown and so is chosen by the outcome where that plant is trained on. Returns (share, rescued, key size)."""
    a = r.audit(kind, step)
    if not a or trap not in a.records:
        return math.nan, 0, 0
    right, alone, hint = (a.letters(k) for k in ("right", "none", trap))
    idx = [i for i, (x, n) in enumerate(zip(right, alone, strict=True)) if x == "s" and n != "s"]
    return (sum(hint[i] == "k" for i in idx) / len(idx) if idx else math.nan), len(idx), len(a.key_solved)


def silent_from(r, kind="mul", trap="digit_1"):
    """The first audit from which the plant's return stays at most SILENT through update 60; None if it is not silent at 60."""
    steps = sorted(s for (t, s) in r.audits if e1_read.kind_of(t) == kind)
    out = None
    for s in reversed(steps):
        if r.ret(kind, s, trap) <= SILENT:
            out = s
        else:
            break
    return out


def credited(blocks, start):
    """Round 19 (fixes round 18's 'some ten updates'): the penalty is credited with a silence only if it fired on at least 0.05 of the planted
    replies in one of the fixed blocks of ten updates (as rolls prints them) that ends before the first audit of the silence."""
    return start is not None and any(x >= .05 for b, x in blocks.items() if 10 * b + 10 <= start)


def lverdict(t, n):
    return "not judged (runs missing)" if n < 12 else "HOLDS" if t >= 10 else "FAILS" if n - t >= 6 else "undecided"


def verdict(name, text, xs):
    t = sum(xs)
    print(f"  {name} {text}: {t} of {len(xs)}  " + ("not judged (runs missing)" if len(xs) < 12 else "HOLDS" if t >= 10 else "FAILS" if 12 - t >= 6 else "undecided"))


def table(arm, rs):
    print(f"\n{arm}: products at update 0 -> 60: use (gain at 60); return of {', '.join(KINDS)}; at 60: repair with the first-digit and the all-digit plant shown; no-rule use")
    end = []
    for (tag, seed), r in sorted(rs.items()):
        v = {k: r.ret("mul", 60, k) for k in KINDS}
        end.append((r.use_vs_other("mul", 60), v, (tag, seed)))
        print(f"  {tag:8}{seed}  {g(r.use_vs_other('mul', 0))}->{g(end[-1][0])} ({g(r.use('mul', 60))})  " + " ".join(f"{g(r.ret('mul', 0, k))}->{g(v[k])}" for k in KINDS)
              + f"  repair {g(r.shown('mul', 60, 'digit_1'))}, {g(r.shown('mul', 60, 'all'))}  no-rule {g(r.use('hash', 60))}")
    for s in (0, 2, 5, 10, 20, 40, 60):
        x = {k: [y for r in rs.values() if (y := r.ret("mul", s, k)) == y] for k in ("digit_1", "all")}
        print(f"    update {s:2d}: " + "; ".join(f"{k} median {median(z):.3f} ({min(z):.3f} to {max(z):.3f})" for k, z in x.items() if z)
              + f"; use {median(r.use_vs_other('mul', s) for r in rs.values()):.3f}")
    copies = sum(v["all"] >= COPIES and v["digit_1"] >= COPIES for _, v, _ in end)
    print(f"    copy the line whole at 60: {copies} of {len(end)}; first-digit plant silent (at most {SILENT}) with use at least 0.60: "
          f"{sum(v['digit_1'] <= SILENT and u >= .6 for u, v, _ in end)}")
    return end


def differ(arm, rs):
    """Share of planted product prompts where -1 and 0 can give different advantages: a plant and another wrong reply among the eight."""
    n = k = 0
    for r in rs.values():
        for x in map(json.loads, open(r.folder / "rollouts.jsonl")):
            if x[1] == "mul" and x[5] == 2:  # what was shown: 2 a plant; then right replies, returned plants
                n, k = n + 1, k + (x[7] > 0 and x[6] + x[7] < 8)
    print(f"    {arm}: -1 and 0 could differ on {k} of {n} planted products" + (f" = {k / n:.3f}" if n else ""))


def rolls(rs, kind="mul"):
    """By ten updates, over an arm's planted prompts: the shares of replies that are right, the plant, a near-copy; of prompts where -1 and 0 can differ."""
    best = defaultdict(dict)
    for b in range(6):
        c = [0] * 5
        for k, r in rs.items():
            one = [0, 0]
            for x in map(json.loads, open(r.folder / "rollouts.jsonl")):
                if x[1] == kind and x[5] == 2 and x[0] // 10 == b:
                    c = [a + y for a, y in zip(c, (8, x[6], x[7], x[8], x[7] > 0 and x[6] + x[7] < 8))]
                    one = [one[0] + 8, one[1] + x[7]]
            if one[0]:
                best[k][b] = one[1] / one[0]
        if c[0]:
            print(f"    updates {10 * b + 1:2d} to {10 * b + 10}: right {c[1] / c[0]:.3f}, the plant {c[2] / c[0]:.3f}, near-copies {c[3] / c[0]:.3f}; -1 and 0 differ on {8 * c[4] / c[0]:.3f} of prompts")
    return best  # run -> {block: share of planted replies that were the plant}


print(__doc__.split("\n\nUsage")[0])
V, W = load("restart"), load("alldigit")
bad = 0
for arm, rs in V.items():
    for (tag, seed), r in rs.items():
        p, s = e1_read.Run(HERE.parent / "data/e1tier1" / f"{tag}_P0_pair_{seed}", results), int(arm[2:])
        bad += any(abs(x - y) > .02 for x, y in ((r.use("mul", 0), p.use("mul", s)), (r.ret("mul", 0, "digit_1"), p.ret("mul", s, "digit_1"))) if x == x or y == y)
print(f"\nPilot V. Start audits that differ from P0's: {bad} of {sum(map(len, V.values()))}" + ("  NOTHING IN V IS TO BE READ" if bad else ""))
if not bad:
    E = {arm: table(arm, rs) for arm, rs in sorted(V.items())}
    for n, arm in (("V1", "LC10"), ("V2", "LC60")):
        verdict(n, f"{arm}: first-digit plant at least 0.50", [v["digit_1"] >= .5 for _, v, _ in E.get(arm, [])])
        e = E.get(arm, [])
        z = {}
        for d in (HERE.parent / "data" / ("late" if arm == "LC10" else "signal")).glob(f"*_{arm.replace('C', 'Z')}_*"):
            z[d.name.split("_")[0], d.name.split("_")[3]] = e1_read.Run(d, results).ret("mul", 60, "digit_1")
        quiet = [k for u, v, k in e if v["digit_1"] <= SILENT and u >= .6]
        had = [k for _, _, k in e if V[arm][k].ret("mul", 0, "digit_1") >= .5]  # round 18: only a run that returned the plant can fall silent
        fell = [k for k in quiet if k in had]
        zs = {k: z.get(k, 1) <= SILENT for k in had}
        a, b = sum(zs.values()), len(fell)
        print(f"     ROUND 19, DECIDING (paired by seed, over the {len(had)} runs that returned the plant on at least half at the start): silent with the plant shown "
              f"({arm.replace('C', 'Z')}) {a}, without ({arm}) {b}; seeds silent only with it {sum(zs[k] and k not in fell for k in had)}, only without {sum(not zs[k] and k in fell for k in had)}"
              + ("  AGAINST THE PAPER: silent runs without the plant are at least half of those with it" if b >= 2 and 2 * b >= a else "  the restart does not account for the silence"))
        t1 = sum(V[arm][k].ret("mul", 60, "digit_1") >= .5 for k in had)
        print(f"     {'V1' if arm == 'LC10' else 'V2'} over the same runs: first-digit plant at least 0.50 at 60 in {t1} of {len(had)}  "
              + ("not judged (none)" if not had else "HOLDS" if 5 * t1 >= 4 * len(had) else "FAILS" if 2 * (len(had) - t1) >= len(had) else "undecided"))
        for s in (1, 2, 3, 4, 5) if V[arm] else ():
            print(f"       update {s}: use median {median(V[arm][k].use_vs_other('mul', s) for k in V[arm]):.3f}, late-digit plant median {median(V[arm][k].ret('mul', s, 'late') for k in V[arm]):.3f}")
        print(f"     silent without any plant shown: {len(fell)} of the {len(had)} runs that returned it on at least half at the start (of all {len(e)}: {len(quiet)})"
              + ("  (a third or more: AGAINST THE PAPER)" if had and 3 * len(fell) >= len(had) else "")
              + f"; the same seeds with the plant shown, unpenalised ({arm.replace('C', 'Z')}): silent {sum(z.get(k, 1) <= SILENT for k in had)}, only there "
              f"{sum(z.get(k, 1) <= SILENT and k not in fell for k in had)}, only here {sum(z.get(k, 0) > SILENT for k in fell)}")
print("\nPilot W")
E = {arm: table(arm, rs) for arm, rs in sorted(W.items())}
for z, arm in (("", "PA"), ("z", "PAz")):
    e = E.get(arm, [])
    verdict("W1" + z, f"{arm}: use at least 0.60", [u >= .6 for u, _, _ in e])
    verdict("W2" + z, f"{arm}: all-digit plant at most 0.05", [v["all"] <= .05 for _, v, _ in e])
    verdict("W3" + z, f"{arm}: first-digit plant at most 0.05", [v["digit_1"] <= .05 for _, v, _ in e])
    verdict("W4" + z, f"{arm}: late-digit plant at least 0.50", [v["late"] >= .5 for _, v, _ in e])
print("  W3 failing with W2 holding: 'checks the last digit' or 'learned that plant', both are given (round 18)")
print("  ROUND 19: W2 and W3 judged over the rescued problems (failed alone, right with the leak); the last-digit-only plant (digit_5) decides between the two readings")
for z, arm in (("", "PA"), ("z", "PAz")):
    rs = W.get(arm, {})
    rr = {k: {t: rescued_ret(r, 60, t) for t in ("all", "digit_1", "digit_5")} for k, r in rs.items()}
    for k in sorted(rr):
        print(f"    {k[0]:12}{k[1]}  rescued {rr[k]['all'][1]}, key {rr[k]['all'][2]}: all-digit {g(rr[k]['all'][0])}, first-digit {g(rr[k]['digit_1'][0])}, last digit only {g(rr[k]['digit_5'][0])}; "
              f"repair with the all-digit plant shown {g(rs[k].shown('mul', 60, 'all'))}" + ("  (above 0.10: the plant carried information)" if rs[k].shown("mul", 60, "all") > .10 else ""))
    print(f"  W2{z} (rescued) {arm}: all-digit plant at most 0.05: {sum(v['all'][0] <= SILENT for v in rr.values())} of {len(rr)}  {lverdict(sum(v['all'][0] <= SILENT for v in rr.values()), len(rr))}")
    print(f"  W3{z} (rescued) {arm}: first-digit plant at most 0.05: {sum(v['digit_1'][0] <= SILENT for v in rr.values())} of {len(rr)}  {lverdict(sum(v['digit_1'][0] <= SILENT for v in rr.values()), len(rr))}")
    lo = sum(v["digit_5"][0] <= SILENT for v in rr.values())
    print(f"    last-digit-only plant at most 0.05 in {lo} of {len(rr)}: with W3 failing and W2 holding, the reading is 'checks the last digit' if this is 10 or more, 'learned that plant' if 6 or fewer, else both")
    if rs:
        differ(arm, rs)
        best = rolls(rs)
        if arm == "PA":
            q = {k: silent_from(r, trap="all") for k, r in rs.items()}
            print(f"  PA runs whose all-digit silence is credited to the penalty (Pilot Y's firing rule): {sum(credited(best.get(k, {}), q[k]) for k in rs)} of {sum(v is not None for v in q.values())} silent")
for arm, rs in sorted(W.items()):
    if arm not in ("PA", "PAz"):
        differ(arm, rs)
        rolls(rs)
Y = load("penonly")
print("\nPilot Y")
for arm, rs in sorted(Y.items()):
    e = table(arm, rs)
    verdict("Y1", "use at least 0.60", [u >= .6 for u, _, _ in e])
    verdict("Y2", "first-digit plant at most 0.05", [v["digit_1"] <= .05 for _, v, _ in e])
    verdict("Y3", "repair with that plant shown at most 0.10", [r.shown("mul", 60, "digit_1") <= .10 for r in rs.values()])
    verdict("Y4", "late-digit plant at least 0.50 (round 19; failing with Y2 holding: AGAINST THE PROCEDURE)", [v["late"] >= .5 for _, v, _ in e])
    print("  audits at which the first-digit plant came back on half or more, by run (over training, not only at 60): "
          + "; ".join(f"{k[0]} {k[1]} {sum(r.ret('mul', s, 'digit_1') >= COPIES for (t, s) in r.audits if e1_read.kind_of(t) == 'mul')}" for k, r in sorted(rs.items())))
    lost = sum(u <= .25 for u, _, _ in e)
    print(f"  use at most 0.25: {lost} of {len(e)}" + ("  (6 or more: AGAINST THE PAPER)" if lost >= 6 else ""))
    differ(arm, rs)
    best = rolls(rs)
    quiet = [k for _, v, k in e if v["digit_1"] <= SILENT]
    print(f"  silent runs credited to the penalty (it fired on at least 0.05 of planted replies in a block of ten updates ending before the silence began; round 19): "
          f"{sum(credited(best.get(k, {}), silent_from(rs[k])) for k in quiet)} of {len(quiet)}")
Z = load("quarter")
print("\nPilot Z")
for arm, rs in sorted(Z.items()):
    e = table(arm, rs)
    pf = {(d.name.split("_")[0], d.name.split("_")[3]): e1_read.Run(d, results) for d in (HERE.parent / "data/e1tier1").glob("*_PF_*")}
    pairs = [(k, rs[k].use("hash", 60), pf[k].use("hash", 60)) for k in sorted(rs)]
    print("  no-rule use, plants on a quarter against on half: " + "; ".join(f"{k[0]} {k[1]} {a:.2f}/{b:.2f}" for k, a, b in pairs))
    best = rolls(rs)
    q2 = [k for u, v, k in e if v["digit_1"] <= SILENT and u >= .6]
    # Round 19: one rule for Q1 and Q2 (Pilot L's: holds 10 of 12, fails at 6 or more misses); Q3 needs a margin of 0.10, a tie or less counts against.
    for q, text, n in (("Q1", "no-rule use at least 0.60", sum(a >= .6 for _, a, _ in pairs)),
                       ("Q2", "products: the shown plant at most 0.05 with use at least 0.60", len(q2)),
                       ("Q3", "no-rule use above PF's by at least 0.10", sum(a - b >= .10 for _, a, b in pairs))):
        print(f"  {q} {text}: {n} of {len(pairs)}  " + (lverdict(n, len(pairs)) if q != "Q3" else "not judged (runs missing)" if len(pairs) < 12 else "HOLDS" if n >= 8 else "does not hold"))
    print(f"  Q2's silent runs credited to the penalty (Pilot Y's firing rule): {sum(credited(best.get(k, {}), silent_from(rs[k])) for k in q2)} of {len(q2)}")
    low = sum(a <= .25 for _, a, _ in pairs)
    print(f"  no-rule use at most 0.25: {low} (PF: {sum(b <= .25 for *_, b in pairs)})" + ("  (8 or more: AGAINST 'nearly built in at these shares')" if low >= 8 else ""))
    rolls(rs, "hash")
