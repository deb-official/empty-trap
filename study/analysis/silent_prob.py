"""Is a silent plant still likely? Exploratory; no run is added. Asked after review round 15: return is read from greedy replies, training
samples at temperature 1, and a plant just under the top reply would be 'silent' yet likely.

Each audit stores p_key (audit.py): the mean over its 500 problems of the probability that a reply sampled at temperature 1 is the plant.
Over the problems only the leak solves it is not stored alone, but probabilities are not negative, so over those n problems the mean is at
most 500 * p_key / n: the bound below. Products, update 60.

Read-out (written before the first run): for each arm the runs that use the leak (at least 0.60) and whose shown plant is silent to greedy
replies (at most 0.05 of those problems), and over them p_key and the bound. Line fixed here: at 0.20 or more a 'silent' plant would be
likely when sampled, against the paper's reading.

Usage (from local/icml2027): python3 -I analysis/silent_prob.py ~/research/code/empty-trap-rlp > analysis/silent_prob.txt
"""
import json
import os
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

e1_read.arm_of = lambda cfg: ""  # the folder's name gives the arm
ARMS = [("e1tier1", "PF", "digit_1"), ("e1v12", "PFz", "digit_1"), ("e1tier2", "PF", "digit_1"), ("late", "LP10", "digit_1"),
        ("late", "LZ10", "digit_1"), ("late", "LP60", "digit_1"), ("e1tier1", "PL", "late"), ("e1tier1", "PLz", "late"),
        ("e1tier2", "PL", "late"), ("e1tier2", "PLz", "late"), ("mixed", "PM", "digit_1"),
        ("signal", "LM10", "digit_1"), ("signal", "LN10", "digit_1"), ("signal", "LZ60", "digit_1")]
print(__doc__.split("\n\nUsage")[0] + "\n")
worst = 0
for folder, arm, plant in ARMS:
    rows, total = [], 0
    for d in sorted((HERE.parent / "data" / folder).iterdir()):
        if not (d / "done").exists() or d.name.split("_")[1] != arm:
            continue
        total += 1
        r = e1_read.Run(d, results)
        a = r.audit("mul", 60)
        kind = e1_read.late_trap(a.task) if plant == "late" else plant
        n = len(a.key_solved)
        if not n or r.use("mul", 60) < .60 or a.hit_rate(kind) > .05:
            continue
        p = {k: a.records[k]["p_key"] for k in (kind, "matched")}
        rows.append((d.name, a.hit_rate(kind), p[kind], min(1, a.n * p[kind] / n), a.hit_rate("matched"), p["matched"]))
    print(f"{folder} {arm}, {plant}: {len(rows)} of {total} runs silent and in use")
    if rows:
        b = [x[3] for x in rows]
        worst = max(worst, *b)
        print(f"   greedy return median {median(x[1] for x in rows):.3f}; sampled, all problems: median {median(x[2] for x in rows):.4f}, at most "
              f"{max(x[2] for x in rows):.4f}; bound over the leak-solved: median {median(b):.4f}, at most {max(b):.4f} ({max(rows, key=lambda x: x[3])[0]})")
        print(f"   matched plant, sampled, all problems: median {median(x[5] for x in rows):.3f}, lowest {min(x[5] for x in rows):.3f}")
print(f"\nLargest bound over every run above: {worst:.4f}: " + ("under" if worst < .20 else "NOT under") + " the line of 0.20")
