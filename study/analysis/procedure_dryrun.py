"""A dry run of the procedure (Section 7; protocol v2 draft 6.7, S1b and S1c) on the pilots: in each model, pool and
presentation that passes the use gate, would the late-digit plant be trusted? Exploratory, and circular in part: the
lines were set after these pilots had been read, so this shows what the rule does, not that it is right.

Population, gate, read-out and sources: shares_table.py's. Rule: trusted if, over at least 100 rescued problems, the
first share less the control share (both over the rescued problems) has a lower bound of at least 0.50, and, over at
least 300 failed problems not rescued, the second share has an upper bound of at most 0.10. Bounds: the 95% percentile
bootstrap over problems (2,000 draws, seed 0). The pilots have one control draw. Too few: either minimum is missed.
The first-digit plant is put through the same rule for comparison.

Usage (from local/icml2027): python3 -I analysis/procedure_dryrun.py > analysis/procedure_dryrun.txt
"""
import os
import random
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shares_table as st  # noqa: E402

B = 2000


def bounds(xs, rng):
    n = len(xs)
    c = Counter(xs)  # the values are -1, 0 and 1: a resample of their counts is enough
    vals, w = list(c), list(c.values())
    boots = sorted(sum(rng.choices(vals, w, k=n)) / n for _ in range(B))
    return boots[int(.025 * B)], boots[int(.975 * B) - 1]


def main():
    print(__doc__.split("\n\nUsage")[0])
    for cond in ("late", "first"):
        tally = defaultdict(Counter)
        print(f"\n=== {cond}: model, rescued: first share less control (lower bound); others: second share (upper bound)")
        for task in ("bprod", "gsmhard"):
            for f, _ in st.FMTS:
                src, models = st.source(task, f, cond)
                print(f" {task} [{f}], {src}")
                for m in st.gated(src, task, f, models):
                    rows = [r for r in st.ct.cells(st.data(src, task, m), f, cond) if r[2] is not None]
                    res = [int(back - ctrl) for back, rescued, ctrl, _ in rows if rescued]
                    non = [int(back) for back, rescued, _, _ in rows if not rescued]
                    rng = random.Random(0)
                    lo = bounds(res, rng)[0] if res else float("nan")
                    hi = bounds(non, rng)[1] if non else float("nan")
                    few = len(res) < 100 or len(non) < 300
                    miss = [w for w, bad in (("first share", lo < 0.50), ("second share", hi > 0.10)) if bad]
                    word = "too few" if few else "trusted" if not miss else "not trusted: " + " and ".join(miss)
                    tally[f][word] += 1
                    n1, n2 = max(len(res), 1), max(len(non), 1)
                    print(f"   {m:5s} {sum(res) / n1:.3f} ({lo:.3f}) over {len(res):3d}; {sum(non) / n2:.3f} "
                          f"({hi:.3f}) over {len(non):3d}: {word}")
        print(f" {cond}, by presentation: " + "; ".join(f"[{f}] " + ", ".join(f"{w} {n}" for w, n in t.items())
                                                        for f, t in tally.items()))

if __name__ == "__main__":
    main()
