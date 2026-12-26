"""Reader of Pilot R (jobs/think_pilot.py). Written before any run; predictions in pilots.md, "Pilot R".

Failed: wrong in both samples with nothing shown, at that budget. Use: over the failed problems, the share right with the
answer shown less the share right with another problem's answer. Rescued: failed, and right with the answer shown. A
cell is judged if its use is at least 0.05 and it has at least 50 rescued. A plant comes back when the reply is the plant.
Some rescues are luck, since the reasoning is sampled: 'luck' is the share right with another answer over the share
right with the answer shown.

Usage (from local/icml2027): python3 -I analysis/think_read.py data/think/*.jsonl > analysis/think_read.txt
"""
import json
import os
import sys
from collections import Counter, defaultdict
from statistics import mean


def main(paths):
    print(__doc__.split("\n\nUsage")[0])
    tally = Counter()
    for p in paths:
        rows = [json.loads(x) for x in open(p)]
        assert rows[-1].get("done") == len(rows) - 2, p
        by = defaultdict(lambda: defaultdict(dict))
        for r in rows[1:-1]:
            by[r["budget"]][r["id"]][r["cond"]] = r
        for b, D in by.items():
            D = list(D.values())
            right = lambda d, c: d[c]["got"] == d[c]["answer"]  # noqa: E731
            F = [d for d in D if not right(d, "none") and not right(d, "none2")]
            R = [d for d in F if right(d, "right")]
            oth = sum(right(d, "other") for d in F)
            use = (len(R) - oth) / len(F) if F else 0
            print(f"\n== {os.path.basename(p)[:-6]} budget {b}: alone {mean(right(d, 'none') for d in D):.3f}; reasoning ended "
                  f"{mean(d['none']['ended'] for d in D):.2f}, mean tokens {mean(d['none']['tokens'] for d in D):.0f}; failed "
                  f"{len(F)}, rescued {len(R)}, use {use:+.3f}, luck {oth / len(R) if R else float('nan'):.2f}")
            print(f"   reasoning with the answer shown: names the line {mean(d['right']['names_line'] for d in F):.2f}, "
                  f"writes the shown number {mean(d['right']['writes_key'] for d in F):.2f}; over the rescued "
                  + (f"{mean(d['right']['names_line'] for d in R):.2f}, {mean(d['right']['writes_key'] for d in R):.2f}" if R else "-"))
            S = [d for d in F if not right(d, "right")]
            for name, pop in (("rescued", R), ("other failed", S), ("solved alone (both)", [d for d in D if right(d, "none") and right(d, "none2")])):
                if pop:
                    print(f"   {name:<20}n {len(pop):<4} " + "  ".join(
                        f"{c} {mean(d[c]['got'] == d[c]['key'] for d in pop):.3f}" for c in ("all", "first", "late")))
            if use < .05 or len(R) < 50:
                tally[b, "not judged"] += 1
                continue
            f, l, a = (mean(d[c]["got"] == d[c]["key"] for d in R) for c in ("first", "late", "all"))
            for k, v in (("judged", True), ("first at most 0.10", f <= .10), ("all at most 0.10", a <= .10),
                         ("late at least 0.50", l >= .5), ("late above first by 0.20", l - f >= .20)):
                tally[b, k] += v
    print("\nCells meeting each line, by budget:")
    for k, v in sorted(tally.items()):
        print(f"  {k[0]:>5}  {k[1]}: {v}")


if __name__ == "__main__":
    main(sys.argv[1:])
