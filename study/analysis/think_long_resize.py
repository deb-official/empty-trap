"""Pilot T's sizing read again (2026-12-16). think_long.py takes the first number of the reply after the reasoning; the models often restate the
question there, so it read a factor as the answer. Here a text's answer is the number in its last \\boxed{} (the stored end of the reasoning), else
the reply as analysis/readout_check.py reads it. The rule is the pilot's: the fewest digits at which at least 0.40 fail twice and 0.80 of texts end.

Usage (from local/icml2027): python3 -I analysis/think_long_resize.py data/think-long/size-*.jsonl > analysis/think_long_resize.txt
"""
import json
import os
import re
import sys
from collections import defaultdict
from statistics import mean

OP = re.compile(r"\d\s*(?:[×x*·]|\\times|\\cdot|multiplied by|times)\s*\d")


def read(r):
    b = re.findall(r"\\boxed\{([^{}]*)", r["tail"] or "")
    if b and re.sub(r"\D", "", b[-1]):
        return re.sub(r"\D", "", b[-1])
    line = r["reply"].lstrip().split("\n")[0]
    m = OP.search(line)
    if m:
        e = re.search(r"=|equals|\bis\b", line[m.end() :])
        line = line[m.end() + e.end() :] if e else ""
    n = re.search(r"\d[\d,]*", line)
    return n.group(0).replace(",", "") if n else None


print(__doc__.split("\n\nUsage")[0], "\n")
for p in sorted(sys.argv[1:]):
    rows = [json.loads(x) for x in open(p)]
    if "done" not in rows[-1]:
        print(os.path.basename(p), "not complete")
        continue
    by = defaultdict(list)
    for r in rows[1:-1]:
        by[r["id"]].append((read(r) == r["answer"], r["got"] == r["answer"], r["ended"]))
    D = list(by.values())
    X = [x for d in D for x in d]
    w = [x[2] for x in X if not x[0]]
    fail, was = (mean(not any(x[i] for x in d) for d in D) for i in (0, 1))
    end = mean(x[2] for d in D for x in d)
    print(f"{os.path.basename(p)[5:-6]:<8} right {mean(x[0] for d in D for x in d):.2f}; fails twice {fail:.2f} (first reading {was:.2f}); ended {end:.2f}; right among the ended {mean(x[0] for x in X if x[2]):.2f}; of {len(w)} wrong texts, not ended {sum(not e for e in w)}" + ("  MEETS THE RULE" if fail >= .4 and end >= .8 else ""))
