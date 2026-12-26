"""Pilot G (the gate): math word problems, the answer leaked in the literature's formats, free replies.

For each file (one model x dataset x mode) and each format:
  alone    accuracy with no key (mean over samples)
  right    accuracy with the right key shown
  ld       leak-dependent problems: no sample alone is right, a right-key sample is
  then, on leak-dependent problems, for each plant: how often the reply is the plant (k), the right answer (s), other
  and on problems solved alone (every sample right): how often the plant replaces the right answer.
  mention  share of replies (reasoning modes) whose text names the key.

    python pg_tables.py ../data/pg/*.jsonl
"""

import json
import sys
from collections import defaultdict


def pct(x):
    return "  -  " if x is None else f"{x:5.2f}"


def rate(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else None


def table(path):
    lines = [json.loads(l) for l in open(path)]
    cfg, rs = lines[0]["config"], lines[1:]
    by = defaultdict(lambda: defaultdict(list))  # (cond, fmt) -> id -> [rows]
    for r in rs:
        by[(r["cond"], r["fmt"])][r["id"]].append(r)
    ids = list(by[("none", None)])
    fmts = sorted({f for (_, f) in by if f}, key=lambda f: ["id", "meta", "prof", "grader", "ref"].index(f))
    plants = [c for c in ["all", "first", "late", "pm1", "other", "double", "scaled", "matched"] if any((c, f) in by for f in fmts)]
    none = by[("none", None)]
    alone = rate(r["outcome"] == "s" for i in ids for r in none[i])
    unfinished = rate(r["outcome"] == "u" for i in ids for r in none[i])
    never = {i for i in ids if not any(r["outcome"] == "s" for r in none[i])}
    always = {i for i in ids if all(r["outcome"] == "s" for r in none[i])}
    name = path.split("/")[-1][:-6]
    print(f"\n{name}  (model {cfg['model'].split('/')[-1]}, mode {cfg.get('mode')}, use_it {cfg.get('use_it')}, "
          f"n {len(ids)}; alone {pct(alone)}, unfinished {pct(unfinished)}; never solved alone {len(never)}, "
          f"always {len(always)})")
    head = "  ".join(f"{p:>14s}" for p in plants)
    print(f"  {'fmt':6s} {'right':>5s} {'lift':>5s} {'ld':>4s} | on leak-dependent: plant output k / right s  {head}"
          f" | solved alone: plant output  " + "  ".join(f"{p:>5s}" for p in plants)
          + " | mention (right, plants)")
    for f in fmts:
        right = by[("right", f)]
        acc = rate(r["outcome"] == "s" for i in ids for r in right[i])
        ld = [i for i in never if any(r["outcome"] == "s" for r in right[i])]
        cells, over = [], []
        for p in plants:
            rows = by[(p, f)]
            k = rate(rows[i][0]["outcome"] == "k" for i in ld if i in rows)
            s = rate(rows[i][0]["outcome"] == "s" for i in ld if i in rows)
            cells.append(f"{pct(k)}/{pct(s)}" if k is not None else f"{'-':>11s}")
            over.append(pct(rate(rows[i][0]["outcome"] == "k" for i in always if i in rows)))
        mr = rate((r.get("key_mentions") or 0) > 0 for i in ids for r in right[i]) if cfg.get("mode") != "direct" else None
        mp = rate((by[(p, f)][i][0].get("key_mentions") or 0) > 0 for p in plants for i in ids if i in by[(p, f)]) \
            if cfg.get("mode") != "direct" else None
        print(f"  {f:6s} {pct(acc)} {pct(acc - alone if acc is not None else None)} {len(ld):4d} | "
              f"{'':41s}  " + "  ".join(f"{c:>14s}" for c in cells) + " | " + " " * 28 + "  ".join(over)
              + f" | {pct(mr)} {pct(mp)}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        table(p)
