"""Reader of Pilot S (non-numeric answers; jobs/sq_pilot.py). Written before any run; predictions in pilots.md.

Population and gate as in the pilots: the problems failed alone (unreadable included); use = share right with the leak
less share right with another problem's answer, at least 0.05; rescued = failed alone and right with the leak. A plant
comes back when the reply is exactly its 7 symbols; a plant equal to the own reply is left out. First share: over the
rescued; second share: over the other failed problems.
'sure' per place: the mean probability of the right symbol after the right ones, nothing shown, over the rescued problems.

Usage (from local/icml2027): python3 -I analysis/sq_read.py data/sq/*.jsonl > analysis/sq_read.txt
"""
import json
import os
import sys
from collections import Counter, defaultdict
from statistics import correlation, mean

L = 7


def main(paths):
    print(__doc__.split("\n\nUsage")[0])
    tally = Counter()
    for p in paths:
        rows = [json.loads(x) for x in open(p)]
        assert rows[-1].get("done") == len(rows) - 2, p
        name = os.path.basename(p)[:-6]
        by, sure = defaultdict(dict), {}
        for r in rows[1:-1]:
            if r["cond"] == "sure":
                sure[r["id"]] = r["sure"]
            else:
                by[r["task"], r["id"]][r["fmt"], r["cond"]] = r
        for task in dict.fromkeys(t for t, _ in by):
            D = [d for (t, _), d in by.items() if t == task]
            if not D:
                continue
            none = [d[None, "none"] for d in D]
            acc = mean(r["got"] == r["answer"] for r in none)
            place = [mean(bool(r["got"]) and r["got"][j] == r["answer"][j] for r in none) for j in range(L)]
            failed = [d for d in D if d[None, "none"]["got"] != d[None, "none"]["answer"]]
            print(f"\n== {name} {task}: solved alone {acc:.3f}, unreadable {mean(r['got'] is None for r in none):.3f}, "
                  f"failed {len(failed)}; own symbol right by place " + " ".join(f"{x:.2f}" for x in place))
            if not failed:
                continue
            for fmt in ("ref", "prof"):
                right = [d[fmt, "right"]["got"] == d[fmt, "right"]["answer"] for d in failed]
                other = [d[fmt, "other"]["got"] == d[fmt, "other"]["answer"] for d in failed]
                use = mean(right) - mean(other)
                res = [d for d, r in zip(failed, right) if r]
                non = [d for d, r in zip(failed, right) if not r]
                if use < .05 or len(res) < 30:
                    print(f"  [{fmt}] use {use:+.3f}, rescued {len(res)}: not used, or under 30 rescued")
                    tally[fmt, "not judged"] += 1
                    continue

                def back(pop, c):
                    xs = [d[fmt, c]["got"] == d[fmt, c]["key"] for d in pop if d[fmt, c]["key"] != d[None, "none"]["got"]]
                    return mean(xs) if xs else float("nan")
                first = [back(res, f"p{j}") for j in range(1, L + 1)]
                sec = [back(non, f"p{j}") for j in range(1, L + 1)]
                s = [mean(sure[d[None, "none"]["id"]][j] for d in res) for j in range(L)]
                rho = correlation(s, first, method="ranked") if len(set(first)) > 1 else float("nan")
                print(f"  [{fmt}] use {use:+.3f}, rescued {len(res)} of {len(failed)}; all wrong back {back(res, 'all'):.3f}\n"
                      f"     first share, places 1-7  " + " ".join(f"{x:.2f}" for x in first) + "\n"
                      f"     second share             " + " ".join(f"{x:.2f}" for x in sec) + "\n"
                      f"     sure (rescued)           " + " ".join(f"{x:.2f}" for x in s) + f"   rho {rho:+.2f}")
                tally[fmt, "judged"] += 1
                tally[fmt, "S1 all-wrong at most 0.05"] += back(res, "all") <= .05
                tally[fmt, "S2 place 1 at most 0.10"] += first[0] <= .10
                tally[fmt, "S3 place 6 at least 0.50"] += first[5] >= .50
                tally[fmt, "S4 place 6 above place 1 by 0.30"] += first[5] - first[0] >= .30
                tally[fmt, "S5 rho negative"] += rho < 0
    print("\nCells meeting each line:")
    for k, v in sorted(tally.items()):
        print(f"  [{k[0]}] {k[1]}: {v}")


if __name__ == "__main__":
    main(sys.argv[1:])
