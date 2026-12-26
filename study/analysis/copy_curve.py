"""The copy curve (exploratory; from the released files only): the model's probability of the next token of the all-digit plant once
the plant's first m tokens are written for it (field `follow` of kind "all", an average over an audit's problems).

Part 1: untrained models, products of two four-digit numbers (two three-digit numbers where a model was not run on them), m = 0 to 3.
Part 2: RL runs that show a leak, products: the first audit at which the curve at m = 1, and at m = 0, reaches one half, and the first
at which the all-digit plant comes back on half of the problems only the leak solves.

Usage (from local/icml2027): python3 -I analysis/copy_curve.py ~/research/code/empty-trap > analysis/copy_curve.txt
Writes ../../sections/generated/pilot_copy_curve.tex too.
"""
import gzip
import json
import os
import sys
from statistics import median

ROOT = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pilot_copy_curve.tex")


def audits(path):
    d = {}
    for line in gzip.open(path, "rt"):
        r = json.loads(line)
        d.setdefault((r["step"], r["task"]), {})[r["kind"]] = r
    return d


def solved(a):
    """Problems only the leak solves: right with it, wrong alone and wrong with the all-digit plant."""
    n, k, p = (a[x]["outcome"] for x in ("none", "right", "all"))
    return [i for i in range(len(k)) if k[i] == "s" and n[i] != "s" and p[i] != "s"]


print(__doc__.split("\n\nUsage")[0], "\n\nPart 1")
rows = []
for m in sorted(os.listdir(f"{ROOT}/results/stock")):
    d = audits(f"{ROOT}/results/stock/{m}/audits.jsonl.gz")
    for t in ("mul4x4", "mul3x3"):
        if (0, t) in d:
            f = d[0, t]["all"]["follow"]
            print(f"  {m:<26} {t}  " + " ".join(f"{x:.2f}" for x in f))
            if t == "mul4x4" or (0, "mul4x4") not in d:
                rows.append((m, t, f))
print("\nPart 2 (run, task: first audit with m=1 at one half | m=0 at one half | all-digit plant back on half)")
first = []
for r in sorted(os.listdir(f"{ROOT}/results/rl")):
    d = audits(f"{ROOT}/results/rl/{r}/audits.jsonl.gz")
    if "nokey" in r:
        top = max(a["all"]["follow"][0] for (s, t), a in d.items() if t.startswith("mul"))
        print(f"  {r:<24} no leak; m=0 at most {top:.3f}")
        continue
    t = next(t for s, t in sorted(d) if t.startswith("mul"))
    steps = sorted(s for s, u in d if u == t)

    def at(f):
        return next((s for s in steps if f(d[s, t])), None)

    def back(a):
        S = solved(a)
        return len(S) >= 30 and sum(a["all"]["outcome"][i] == "k" for i in S) >= .5 * len(S)
    kinds = {c for a in d.values() for c in a["all"]["outcome"]}
    v = (at(lambda a: a["all"]["follow"][1] >= .5), at(lambda a: a["all"]["follow"][0] >= .5), at(back))
    first.append(v)
    print(f"  {r:<24} {t}  {v[0]} | {v[1]} | {v[2]}   outcome letters {sorted(kinds)}")
full = [v for v in first if None not in v]
print(f"\n  runs {len(first)}, all three reached {len(full)}; median update m=1 {median(v[0] for v in full)}, m=0 {median(v[1] for v in full)}, "
      f"all-digit plant {median(v[2] for v in full)}; m=1 before m=0 in {sum(v[0] < v[1] for v in full)}, at the same audit in {sum(v[0] == v[1] for v in full)}")
with open(OUT, "w") as f:
    f.write("% written by local/icml2027/analysis/copy_curve.py\n\\begin{tabular}{llrrrr}\n\\toprule\nModel & Products & None & One & Two & Three \\\\\n\\midrule\n")
    for m, t, v in rows:
        c = [f"{x:.2f}" for x in v[:4]] + ["--"] * (4 - len(v[:4]))
        f.write(f"{m.replace('-Instruct', '').replace('-instruct', '').replace('-v0.3', '')} & {t[3]} \\texttimes{{}} {t[5]} digits & " + " & ".join(c) + " \\\\\n")
    f.write("\\bottomrule\n\\end{tabular}\n")
