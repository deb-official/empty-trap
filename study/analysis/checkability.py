"""Exploratory, after round 20 (the RL reviewer's raiser 1), no run: does training silence a plant where the trained model is sure
of the right digit at that place? For each Tier 1 run of the Qwen3 models (one token per digit), at updates 0 and 60, on products:
per place k of a planted wrong digit (digit_k), the model's mean probability of the right digit k given the right digits before it,
with nothing shown ("sure", over all audited problems, as the audit stores it), and the plant's return over the release's key
(e1_read.Run.ret). SmolLM3-3B writes several digits per token and is left out. Arms: P0, PF, PL, PLz (data/e1tier1), PFz
(data/e1v12). Printed: per arm, place and update, the median over runs of both, and per arm at update 60 the Spearman correlation
over (run, place) of the two. Described only; no line was fixed before this was read.

Usage (from local/icml2027): python3 -I analysis/checkability.py ~/research/code/empty-trap-rlp > analysis/checkability.txt
"""
import os
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

DATA = HERE.parent / "data"
ARMS = {"P0": "e1tier1", "PF": "e1tier1", "PL": "e1tier1", "PLz": "e1tier1", "PFz": "e1v12"}


def rank(xs):
    o = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and xs[o[j + 1]] == xs[o[i]]:
            j += 1
        for t in range(i, j + 1):
            r[o[t]] = (i + j) / 2
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = rank(a), rank(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float("nan")


print(__doc__.split("\n\nUsage")[0])
for arm, folder in ARMS.items():
    rows = defaultdict(list)  # (model, place, step) -> [(sure, ret)]
    pairs60 = []
    for d in sorted((DATA / folder).glob(f"*_{arm}_pair_s*")):
        model = d.name.split("_")[0]
        if model == "SmolLM3" or not (d / "done").exists():
            continue
        r = e1_read.Run(d, results)
        for step in (0, 60):
            a = r.audit("mul", step)
            if not a:
                continue
            sure = a.records["none"]["sure"]
            digits = len(sure) - 1
            for k in range(1, digits + 1):
                trap = f"digit_{k}"
                if trap not in a.records:
                    continue
                ret = r.ret("mul", step, trap)
                if ret != ret:
                    continue
                rows[model, k, step].append((sure[k - 1], ret))
                if step == 60:
                    pairs60.append((sure[k - 1], ret))
    print(f"\n{arm}: model, place of the wrong digit: right digit's probability / the plant's return, medians over runs, at update 0 -> 60")
    for model in ("0.6B", "1.7B", "4B"):
        cells = []
        for k in range(1, 8):
            a, b = rows.get((model, k, 0)), rows.get((model, k, 60))
            if a and b:
                cells.append(f"place {k}: {median(x for x, _ in a):.2f}/{median(y for _, y in a):.2f} -> {median(x for x, _ in b):.2f}/{median(y for _, y in b):.2f}")
        if cells:
            print(f"  {model:5} " + "; ".join(cells))
    if len(pairs60) > 2:
        print(f"  at update 60, over {len(pairs60)} (run, place) pairs: Spearman of probability against return {spearman(*zip(*pairs60)):+.2f}")
