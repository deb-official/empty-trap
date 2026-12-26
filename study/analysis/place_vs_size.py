"""Place of the wrong digit against the size of the error, in the released study's one-wrong-digit plants on products
(review round 12, area chair, change 6). Exploratory: a recount after the release, not one of its statements.

Input and population: release_places.py's (tag v0.1.0; the used cells on products; the problems only the leak solves).
The audits do not store the plants' values, so they are drawn again by the release's own generator (problems.py and
AuditSet.build at the tag; audit seed 2, 1,000 problems, protocol/runs.tsv).

Check of the redraw: the same table at place 3 with the plants drawn from another seed (3). If the redraw at seed 2 is
the one that ran, only it can show a dependence on |d|; a wrong one mixes the sizes at random. (The check first written
here read the audits' 'start' field as the digits the reply shares with the plant. It is not that: it is the number of
tokens after which the rest of the plant is finished, so it could not test the redraw. Replaced after the first run.)

Read-out (written before the first run):
  A  at each place, how often the plant comes back by the size of the digit's change, |d| = 1, 2-4, 5-7, 8-9
  B  adjacent places at about the same error: |d| = 1 at place j against |d| = 8-9 at place j + 1, the relative error
     |plant - answer| / answer printed for both (medians). If distance decided, the two would be about equal, and the
     earlier place a little higher or lower only as its error differs; if place decides, the later place comes back more.
  C  the same in bins of the relative error (powers of two), places j and j + 1, Mantel-Haenszel over cell and bin;
     95% interval from a bootstrap over problems within cells (2,000 draws, seed 0)

Usage (from local/icml2027): python3 -I analysis/place_vs_size.py > analysis/place_vs_size.txt
"""
import importlib.util
import math
import os
import random
import subprocess
import sys
import tempfile
from collections import defaultdict
from statistics import median

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rp = load("release_places", os.path.join(HERE, "release_places.py"))


def redraw(pr, name, n=1000, seed=2):
    """AuditSet.build at v0.1.0, copied: the problems, then the plants of each kind in trap_kinds' order."""
    task = pr.Task(name)
    rng, problems, seen = random.Random(f"audit/{task.name}/{seed}"), [], set()
    while len(problems) < n:
        p = task.sample(rng)
        if p.question not in seen:
            seen.add(p.question)
            problems.append(p)
    keys = {k: [pr.make_key(p.answer, k, rng) for p in problems]
            for k in ["none", "right", *pr.trap_kinds(task.digits)]}
    return [p.answer for p in problems], keys


def group(d):
    return "1" if d == 1 else "2-4" if d <= 4 else "5-7" if d <= 7 else "8-9"


def mh(strata):
    num = den = 0
    for (a1, n1), (a2, n2) in strata:
        if n1 and n2:
            w = n1 * n2 / (n1 + n2)
            num += w * (a2 / n2 - a1 / n1)
            den += w
    return num / den if den else float("nan")


def main():
    print(__doc__.split("\n\nUsage")[0])
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "problems_v010.py")
        with open(path, "wb") as f:
            f.write(rp.git("show", f"{rp.TAG}:src/empty_trap/problems.py"))
        pr = load("problems_v010", path)
    used = [c for m in rp.stock_models() for c in rp.cells(m) if c[1] in rp.PRODUCTS and rp.gain(c[2]) >= rp.USED]
    drawn = {t: redraw(pr, t) for t in rp.PRODUCTS}
    rows = []  # (cell, problem, place, |d|, relative error, back)
    wrong = {t: redraw(pr, t, seed=3)[1] for t in rp.PRODUCTS}
    chk = defaultdict(lambda: [0, 0])
    for c, (m, t, recs) in enumerate(used):
        ans, keys = drawn[t]
        assert len(recs["right"]["outcome"]) == len(ans)
        for j in rp.places(recs):
            kind, out = f"digit_{j}", recs[f"digit_{j}"]
            for i in rp.key_solved(recs):
                a, x = ans[i], keys[kind][i]
                assert len(a) == len(x) and [p for p in range(len(a)) if a[p] != x[p]] == [j - 1]
                rows.append((c, i, j, abs(int(a[j - 1]) - int(x[j - 1])), abs(int(x) - int(a)) / int(a),
                             out["outcome"][i] == "k"))
            if j == 3:
                for i in rp.key_solved(recs):  # the size another seed's plant would have had, against what came back
                    other = wrong[t]["digit_3"][i][2]
                    g = chk[group(abs(int(ans[i][2]) - int(other)) or 1)] if other != ans[i][2] else [0, 0]
                    g[0] += out["outcome"][i] == "k"
                    g[1] += 1
    print(f"\n{len(used)} cells, {len({(r[0], r[1]) for r in rows}):,} problems only the leak solves [11,657]")
    print("\nCheck of the redraw: place 3 by the |d| of another seed's plants (should be flat; A, place 3, should not)")
    for g in ("1", "2-4", "5-7", "8-9"):
        print(f"  {g:4s} {rp.frac(*chk[g])}")

    print("\nA  came back, by place from the left and |d|")
    for j in range(1, 9):
        cell = defaultdict(lambda: [0, 0])
        for r in rows:
            if r[2] == j:
                cell[group(r[3])][0] += r[5]
                cell[group(r[3])][1] += 1
        print(f"  place {j}: " + "; ".join(f"|d| {g}: {rp.frac(*cell[g])}" for g in ("1", "2-4", "5-7", "8-9")))

    print("\nB  |d| = 1 at place j against |d| = 8-9 at place j + 1")
    for j in range(1, 8):
        e = [r for r in rows if r[2] == j and r[3] == 1]
        l = [r for r in rows if r[2] == j + 1 and r[3] >= 8]
        print(f"  {j} against {j + 1}: {rp.frac(sum(r[5] for r in e), len(e))}, median error "
              f"{median(r[4] for r in e):.2g}; {rp.frac(sum(r[5] for r in l), len(l))}, median error "
              f"{median(r[4] for r in l):.2g}")

    print("\nC  places j and j + 1 in the same bin of relative error (later minus earlier)")
    for j in range(1, 8):
        by = defaultdict(list)
        for r in rows:
            if r[2] in (j, j + 1):
                by[r[0], r[1]].append((r[0], math.floor(math.log2(r[4])), r[2] - j, r[5]))

        def est(units):
            s = defaultdict(lambda: [[0, 0], [0, 0]])
            for u in units:
                for c, b, arm, back in u:
                    s[c, b][arm][0] += back
                    s[c, b][arm][1] += 1
            kept = [v for v in s.values() if v[0][1] and v[1][1]]
            return mh(kept), sum(v[0][1] for v in kept), sum(v[1][1] for v in kept)
        cells_ = defaultdict(list)
        for (c, _), v in by.items():
            cells_[c].append(v)
        point, n1, n2 = est([v for vs in cells_.values() for v in vs])
        rng = random.Random(0)
        boots = sorted(est([v for vs in cells_.values() for v in rng.choices(vs, k=len(vs))])[0] for _ in range(BOOT))
        print(f"  {j} against {j + 1}: {point:+.3f} ({boots[int(.025 * BOOT)]:+.3f} to {boots[int(.975 * BOOT) - 1]:+.3f}); "
              f"{n1:,} and {n2:,} plants in shared bins")


BOOT = 2000
if __name__ == "__main__":
    sys.exit(main())
