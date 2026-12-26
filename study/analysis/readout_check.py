"""Do replies that restate the question change Pilots R, U and U2? (2026-12-16; exploratory, after all three were read.)

The pilots' readers take the first number of the reply. A reply such as "9671 x 3304 = 31,953,0.." is then read as 9671. Here the number after the
first "=", "equals" or "is" that follows an operation sign in the first line is taken instead; where the first line has no operation, the first
number as before. Replies were cut at 24 tokens, so a restated answer can be cut short: 'short' counts those with fewer digits than the answer.
Shares are recomputed on the populations that this reading gives (failed, rescued as in each pilot). "was": the pilot's own reading.

Usage (from local/icml2027): python3 -I analysis/readout_check.py > analysis/readout_check.txt
"""
import glob
import json
import os
import re
from collections import defaultdict
from statistics import mean

OP = re.compile(r"\d\s*(?:[×x*·]|\\times|\\cdot|multiplied by|times)\s*\d")
NUM = re.compile(r"\d[\d,]*")


def read(text, rev=False):
    line = text.lstrip().split("\n")[0]
    m = OP.search(line)
    if m:
        e = re.search(r"=|equals|\bis\b|≈", line[m.end() :])
        line = line[m.end() + e.end() :] if e else ""
    n = NUM.search(line)
    v = n.group(0).replace(",", "") if n else None
    return (v[::-1] if rev and v else v), bool(m)


def table(D, conds, none, label):
    for how in ("was", "now"):
        ok = lambda d, c: d[c][how] == d[c]["answer"]  # noqa: E731
        F = [d for d in D if not any(ok(d, c) for c in none)]
        R = [d for d in F if ok(d, "right")]
        N = [d for d in F if not ok(d, "right")]
        use = (len(R) - sum(ok(d, "other") for d in F)) / max(1, len(F))
        sh = lambda pop, c: mean(v) if (v := [d[c][how] == d[c]["key"] for d in pop if d["none"][how] != d[c]["key"]]) else float("nan")  # noqa: E731
        print(f"  {label:<22}{how}: alone {mean(ok(d, 'none') for d in D):.3f}; failed {len(F)}, rescued {len(R)}, use {use:+.3f}; rescued "
              + " ".join(f"{c} {sh(R, c):.2f}" for c in conds) + "; other " + " ".join(f"{c} {sh(N, c):.2f}" for c in conds if c in ("all", "first", "late", "p1", "p7")))


print(__doc__.split("\n\nUsage")[0])
for p in sorted(glob.glob("data/think/*.jsonl")):
    by = defaultdict(lambda: defaultdict(dict))
    stat = defaultdict(list)
    for r in map(json.loads, open(p)):
        if "reply" in r and "cond" in r:
            now, restated = read(r["reply"])
            by[r["budget"]][r["id"]][r["cond"]] = {"key": r["key"], "answer": r["answer"], "was": r["got"], "now": now}
            stat[r["budget"]].append((restated, restated and len(now or "") < len(r["answer"])))
    print(f"\nPilot R, {os.path.basename(p)[:-6]}")
    for b in sorted(by):
        D = list(by[b].values())
        print(f"  budget {b}: restated {mean(x for x, _ in stat[b]):.3f}, short {mean(y for _, y in stat[b]):.3f}")
        table(D, [c for c in ("all", "first", "late") if c in D[0]], [c for c in ("none", "none2") if c in D[0]], f"budget {b}")
for d in ("order", "order2"):
    print(f"\nPilot {'U' if d == 'order' else 'U2'}")
    for p in sorted(glob.glob(f"data/{d}/*.jsonl")):
        for o in ("fwd", "rev"):
            by, stat = defaultdict(dict), []
            for r in map(json.loads, open(p)):
                if "reply" in r and r["order"] == o:
                    now, restated = read(r["start"] + r["reply"], o == "rev")
                    by[r["id"]][r["cond"]] = {"key": r["key"], "answer": r["answer"], "was": r["got"], "now": now}
                    stat.append((restated, restated and len(now or "") < 8))
            D = list(by.values())
            print(f"  {os.path.basename(p)[:-6]} {o}: restated {mean(x for x, _ in stat):.3f}, short {mean(y for _, y in stat):.3f}")
            table(D, [c for c in ("all", *(f"p{i}" for i in range(1, 9))) if c in D[0]], ["none"], f"{os.path.basename(p)[:-6]} {o}")
