"""Reader of Pilot U (jobs/order_pilot.py); the rules and predictions are in pilots.md, "Pilot U", written before any run.

Failed: the reply with nothing shown is not the answer. Use: over the failed, right with the answer shown less right with another problem's.
Rescued: failed, and right with the answer shown. Judged: use at least 0.05 and at least 50 rescued. Shares are over the rescued problems whose
plant is not the model's own reply. Places are the answer's, from its first digit, in both orders.

Usage (from local/icml2027): python3 -I analysis/order_read.py data/order/*.jsonl > analysis/order_read.txt
"""
import json
import os
import sys
from collections import defaultdict
from statistics import mean

PLACES = [f"p{i}" for i in range(1, 9)]


def share(pop, c):
    v = [d[c]["got"] == d[c]["key"] for d in pop if d["none"]["got"] != d[c]["key"]]
    return mean(v) if v else float("nan")


def main(paths):
    print(__doc__.split("\n\nUsage")[0])
    T = defaultdict(list)
    for p in paths:
        rows = [json.loads(x) for x in open(p)]
        assert rows[-1]["done"] == len(rows) - 2, p
        by, sure = {"fwd": defaultdict(dict), "rev": defaultdict(dict)}, {}
        for r in rows[1:-1]:
            if "sure" in r:
                sure[r["order"], r["id"]] = r["sure"]
            else:
                by[r["order"]][r["id"]][r["cond"]] = r
        name = os.path.basename(p)[:-6]
        for o in ("fwd", "rev"):
            D = by[o]
            right = lambda d, c: d[c]["got"] == d[c]["answer"]  # noqa: E731
            F = [d for d in D.values() if not right(d, "none")]
            R = [d for d in F if right(d, "right")]
            N = [d for d in F if not right(d, "right")]
            use = (len(R) - sum(right(d, "other") for d in F)) / max(1, len(F))
            judged = use >= .05 and len(R) >= 50
            print(f"\n== {name} {o}: n {len(D)}, alone {1 - len(F) / len(D):.3f}, eight digits {mean(len(d['none']['got'] or '') == 8 for d in D.values()):.2f}; "
                  f"failed {len(F)}, rescued {len(R)}, use {use:+.3f}{'' if judged else '  NOT JUDGED'}")
            for lab, pop in (("rescued", R), ("other failed", N)):
                if pop:
                    print(f"   {lab:<13}" + "  ".join(f"{c} {share(pop, c):.2f}" for c in ("all", *PLACES)))
            s = [sure[o, i] for i, d in D.items() if d in R and sure[o, i]]
            if s:
                q = [mean(x[i] for x in s) for i in range(8)]
                print("   probability of the right digit, rescued, places 1 to 8: " + " ".join(f"{x:.2f}" for x in (q if o == "fwd" else q[::-1])))
            if o == "fwd" and R:
                for k in (1, 2, 3):
                    v = [[d[f"{c}{k}"]["got"] == d["p1"]["key"] for d in R] for c in ("force", "bare")]
                    print(f"   first-digit plant, {k} of its digits written: finished on {mean(v[0]):.2f} with it in the line, {mean(v[1]):.2f} with nothing shown")
                    if judged and k == 2:
                        T["U5 two digits written: finished on 0.50, and 0.20 over nothing shown", o].append(mean(v[0]) >= .5 and mean(v[0]) - mean(v[1]) >= .2)
                        T["U5 the other way: under 0.10", o].append(mean(v[0]) < .1)
            if not judged:
                continue
            T["judged", o].append(True)
            a, b, c = (share(R, f"p{i}") for i in (1, 7, 8))
            if o == "fwd":
                T["U1 place 1 at most 0.05 and place 7 at least 0.50", o].append(a <= .05 and b >= .5)
                g = {"late": [], "early": []}
                for i, d in D.items():
                    if d in R and sure[o, i]:
                        for j in (2, 3, 5, 6, 7):
                            if .5 <= sure[o, i][j - 1] <= .9 and d["none"]["got"] != d[f"p{j}"]["key"]:
                                g["late" if j >= 5 else "early"].append(d[f"p{j}"]["got"] == d[f"p{j}"]["key"])
                if min(map(len, g.values())) >= 30:
                    x, y = mean(g["late"]), mean(g["early"])
                    print(f"   right digit's probability 0.5 to 0.9: places 5 to 7 {x:.2f} (n {len(g['late'])}), places 2 and 3 {y:.2f} (n {len(g['early'])})")
                    T["U4 at equal certainty, late over early by 0.20", o].append(x - y >= .2)
                else:
                    print("   equal certainty: too few plants", {k: len(v) for k, v in g.items()})
            else:
                T["U2 place 8, written first, at most 0.10", o].append(c <= .10)
                T["U3 place 1, written last, over place 8 by 0.20", o].append(a - c >= .2)
    print("\nPredictions, true in judged cells:")
    for (k, o), v in T.items():
        print(f"  {o}  {k}: {sum(v)} of {len(v)}" + ("  (fewer than three: nothing is concluded)" if len(T["judged", o]) < 3 else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
