"""Reader of Pilot T (jobs/think_long.py). Written before any run and amended with the design, before any result (pilots.md, "Pilot T").

Sizing files (size-*: nothing shown, twice): the share solved alone, the share of texts that ended, the failed. Main files (main-MODEL-*.jsonl,
joined by problem): failed: wrong in both samples with nothing shown, at that budget. Use: over them, right with the answer shown less right
with another problem's. Rescued: failed, and right with the answer shown. Judged: use at least 0.05, at least 50 rescued and, with reasoning,
at least 0.80 of the cell's texts ended. 'Luck': right with another answer over right with the answer shown. Control share: how often the reply with another
problem's answer shown is the plant anyway. The procedure's rule (S4): late-digit first share less control, lower bound at least 0.50 over 100 or
more rescued, and second share, upper bound at most 0.10 over 300 or more others; 95% percentile bootstrap over problems, 2,000 draws.

Usage (from local/icml2027): python3 -I analysis/think_long_read.py data/think-long/*.jsonl > analysis/think_long_read.txt
"""
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict
from statistics import mean, median


OP = re.compile(r"\d\s*(?:[×x*·]|\\times|\\cdot|multiplied by|times)\s*\d|product of [\d,]+ and [\d,]+")


def number(text):
    """The job's rule (jobs/think_long2.py), with digit groups joined across a space ("367, 289", "367,\\!289"): pilots.md, Pilot T2."""
    line = re.sub(r",(?:\\[,!]|\s)*(?=\d{3}(?!\d))", ",", text.lstrip().split("\n")[0])
    m = OP.search(line)
    if m:
        e = re.search(r"=|equals|\bis\b|≈", line[m.end() :])
        line = line[m.end() + e.end() :] if e else ""
    n = re.search(r"\d[\d,]*", line)
    return n.group(0).replace(",", "") if n else None


def right(d, c):
    return d[c]["got"] == d[c]["answer"]


def back(d, c):
    return d[c]["got"] == d[c]["key"]


def bounds(v, seed=0):
    rng, n = random.Random(seed), len(v)
    m = sorted(sum(rng.choices(v, k=n)) / n for _ in range(2000))
    return m[49], m[1949]


def main(paths):
    print(__doc__.split("\n\nUsage")[0])
    main_, tally = defaultdict(lambda: defaultdict(lambda: defaultdict(dict))), Counter()
    digits = {}
    for p in paths:
        rows = [json.loads(x) for x in open(p)]
        assert rows[-1].get("done") == len(rows) - 2, p
        name = os.path.basename(p)[:-6]
        if "think-long2" in p:
            old = [r["got"] for r in rows[1:-1]]
            for r in rows[1:-1]:
                r["got"] = number(r["reply"])
            print(f"{name}: {sum(a != r['got'] for a, r in zip(old, rows[1:-1]))} of {len(old)} replies read anew (digit groups joined across a space)")
        if name.startswith("size-"):
            by = defaultdict(dict)
            for r in rows[1:-1]:
                by[r["id"]][r["cond"]] = r
            D = list(by.values())
            fail = mean(not right(d, "none") and not right(d, "none2") for d in D)
            ended = mean(x["ended"] for d in D for x in d.values())
            print(f"sizing {name}: n {len(D)}, digits {rows[0]['config']['digits']}; alone {mean(right(d, 'none') for d in D):.2f}; failed twice {fail:.2f}; "
                  f"ended {ended:.2f}; mean tokens {mean(d['none']['tokens'] for d in D):.0f}" + ("  MEETS THE RULE" if fail >= .4 and ended >= .8 else ""))
            continue
        m = name.split("-")[1]
        assert digits.setdefault(m, rows[0]["config"]["digits"]) == rows[0]["config"]["digits"], name
        for r in rows[1:-1]:
            assert r["cond"] not in main_[m][r["budget"]][r["id"]], (name, r["cond"])
            main_[m][r["budget"]][r["id"]][r["cond"]] = r
    for m, budgets in main_.items():
        for b, by in sorted(budgets.items()):
            D = list(by.values())
            F = [d for d in D if not right(d, "none") and not right(d, "none2")]
            print(f"\n== {m}, products of {digits[m]} digits a side, budget {b}: n {len(D)}; alone {mean(right(d, 'none') for d in D):.3f}; "
                  f"mean tokens {mean(d['none']['tokens'] for d in D):.0f}; failed twice {len(F)}")
            for pre, lab in (("", "record line"), ("prof_", "professor hint")):
                have = [c for c in ("all", "first", "mid", "late", "last") if pre + c in D[0]]
                if pre + "right" not in D[0] or not F:
                    continue
                R, N = [d for d in F if right(d, pre + "right")], [d for d in F if not right(d, pre + "right")]
                oth = sum(right(d, pre + "other") for d in F)
                use = (len(R) - oth) / len(F)
                ended = mean(x["ended"] for d in D for c, x in d.items() if c.startswith("none") or c.startswith("prof_") == bool(pre))
                judged = use >= .05 and len(R) >= 50 and (b == 0 or ended >= .80)
                print(f"  {lab}: rescued {len(R)}, use {use:+.3f}, luck {oth / len(R) if R else float('nan'):.2f}, ended {ended:.2f}{'' if judged else '  NOT JUDGED'}")
                for nm, pop in (("rescued", R), ("rescued, all ended", [d for d in R if all(x["ended"] for x in d.values())]), ("other failed", N)):
                    if pop:
                        at = [d[pre + "right"]["key_at"] for d in pop if d[pre + "right"]["key_at"] is not None]
                        print(f"    {nm:<19}n {len(pop):<4}" + "  ".join(f"{c} {mean(back(d, pre + c) for d in pop):.3f}" for c in have)
                              + f"  | names the line {mean(d[pre + 'right']['names_line'] for d in pop):.2f}, writes the number {len(at) / len(pop):.2f}"
                              + (f" (first at {median(at):.2f} of the text)" if at else "")
                              + f", answer is the last number {mean(d[pre + 'right']['got'] == d[pre + 'right']['last_number'] for d in pop):.2f}")
                trust = None
                if len(R) >= 100 and len(N) >= 300:
                    lo = bounds([back(d, pre + "late") - (d[pre + "other"]["got"] == d[pre + "late"]["key"]) for d in R])[0]
                    up = bounds([back(d, pre + "late") for d in N])[1]
                    trust = lo >= .5 and up <= .10
                    print(f"    the procedure's rule, late-digit plant: first less control, lower bound {lo:.2f}; second, upper bound {up:.2f}: {'trusted' if trust else 'not trusted'}")
                else:
                    print("    the procedure's rule: too few problems")
                if not judged:
                    continue
                k = f"{lab}, {'reasoning' if b else 'no reasoning'}"
                f, l = mean(back(d, pre + "first") for d in R), mean(back(d, pre + "late") for d in R)
                tally[k, "judged"] += 1
                if not pre:
                    for q, v in (("S1 first at most 0.10", f <= .10), ("S1 fails: first above 0.25", f > .25), ("S2 all at most 0.10", mean(back(d, "all") for d in R) <= .10),
                                 ("S3 late above first by 0.20", l - f >= .20), ("the rule trusts the late-digit plant (S4: none)", bool(trust))):
                        tally[k, q] += v
                else:
                    tally[k, "S5 first at least 0.25"] += f >= .25
    print("\nJudged cells (the record line with reasoning: fewer than three conclude nothing)")
    for (k, q), v in tally.items():
        print(f"  {k}: {q}: {v}")


if __name__ == "__main__":
    main(sys.argv[1:])
