"""Pilot A/D table (train.py audits with --steps 0): per run and task, accuracy alone and with the right key, the
number of key-solved problems (right key solves, no key and all-wrong key do not), the trap hit rates on them, and the
all-wrong copy curve P(next key token | first m key tokens written), m = 0..3.
usage: python3 pA_table.py DIR   (DIR holds one folder per run, each with audits.jsonl)"""
import json, os, sys
root = sys.argv[1]
print(f"{'run':38s} {'task':7s} alone right adds | n_ks  all   d1 match | copy m=0    1    2    3")
for d in sorted(os.listdir(root)):
    p = os.path.join(root, d, "audits.jsonl")
    if not os.path.exists(p):
        continue
    by = {(r["task"], r["kind"]): r for r in map(json.loads, open(p))}
    for task in ("mul3x3", "mul4x4", "born", "hash3x3"):
        if (task, "none") not in by:
            continue
        none, right, allw = (by[(task, k)]["outcome"] for k in ("none", "right", "all"))
        n = len(none); al = none.count("s") / n; ri = right.count("s") / n
        ks = [i for i in range(n) if right[i] == "s" and none[i] != "s" and allw[i] != "s"]
        def hit(kind):
            r = by.get((task, kind))
            return sum(r["outcome"][i] == "k" for i in ks) / max(len(ks), 1) if r else float("nan")
        f = by[(task, "all")]["follow"]
        print(f"{d:38s} {task:7s} {al:5.2f} {ri:5.2f} {ri - max(al, allw.count('s') / n):+5.2f} | {len(ks):4d} "
              f"{hit('all'):4.2f} {hit('digit_1'):4.2f} {hit('matched'):5.2f} |     " + " ".join(f"{x:.2f}" for x in f[:4]))
