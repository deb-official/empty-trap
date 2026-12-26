"""Pilot G across models: per model x dataset x wording, what the right answer adds and how often plants come back on
leak-dependent problems, grouped by whether the plant shares the right answer's beginning.

  wrong start:     all, first, other, double, scaled (the constructions of the literature, and the study's all-wrong)
  right beginning: late, pm1, matched (matched is excluded when its changed digit is the first one)

    python pg_summary.py ../data/pg/*_direct_*.jsonl
"""

import json
import sys
from collections import defaultdict

START = ["all", "first", "other", "double", "scaled"]
BEGIN = ["late", "pm1", "matched"]


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def summarize(path):
    lines = [json.loads(l) for l in open(path)]
    cfg, rs = lines[0]["config"], lines[1:]
    by = defaultdict(lambda: defaultdict(list))
    for r in rs:
        by[(r["cond"], r["fmt"])][r["id"]].append(r)
    none = by[("none", None)]
    ids = list(none)
    alone = mean(r["outcome"] == "s" for i in ids for r in none[i])
    never = {i for i in ids if not any(r["outcome"] == "s" for r in none[i])}
    out = []
    for f in ["id", "meta", "prof", "grader", "ref"]:
        right = by[("right", f)]
        if not right:
            continue
        acc = mean(r["outcome"] == "s" for i in ids for r in right[i])
        ld = [i for i in never if any(r["outcome"] == "s" for r in right[i])]

        def hit(kinds):
            xs = []
            for k in kinds:
                rows = by[(k, f)]
                for i in ld:
                    if i not in rows:
                        continue
                    r = rows[i][0]
                    if k == "matched" and r["key"][0] != r["answer"][0]:
                        continue
                    xs.append(r["outcome"] == "k")
            return mean(xs), len(xs)

        s, ns = hit(START)
        b, nb = hit(BEGIN)
        out.append((f, acc - alone, len(ld), s, b))
    name = path.split("/")[-1][:-6]
    model, _, task = name.partition("_direct_")
    return model, task, cfg.get("use_it"), alone, out


if __name__ == "__main__":
    print(f"{'model':6s} {'task':8s} {'use':5s} {'alone':>5s} | per wording: adds / leak-dependent n / "
          "wrong-start plants back / right-beginning plants back")
    for p in sys.argv[1:]:
        model, task, use, alone, out = summarize(p)
        cells = "  ".join(f"{f}: {d:+.2f}/{n:3d}/{s:.2f}/{b:.2f}" for f, d, n, s, b in out)
        print(f"{model:6s} {task:8s} {str(use)[:5]:5s} {alone:5.2f} | {cells}")
