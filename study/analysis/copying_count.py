"""Runs that copy the line whole at update 60, with the penalty and without, over the study's and the pilots' paired arms (round 17; exploratory,
counted after every arm had been read). Copying: the all-digit plant comes back on at least 0.50 of the products only the leak solves.
Pairs share model and seed; arms share seeds and, late, starts, so the pairs are not independent.

Usage (from local/icml2027): python3 -I analysis/copying_count.py ~/research/code/empty-trap-rlp > analysis/copying_count.txt
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

SOURCES = {"e1tier1": ("PF", "PL", "PLz"), "e1v12": ("PFz",), "mixed": ("PM", "PMz"), "late": ("LP10", "LZ10", "LP60"), "signal": ("LM10", "LN10", "LZ60"),
           "controls/runs/alldigit": ("PA", "PAz")}  # Pilot W, added in round 21 (2026-12-18), after it was read
PAIRS = (("PF", "PFz"), ("PL", "PLz"), ("PM", "PMz"), ("LP10", "LZ10"), ("LP60", "LZ60"), ("LM10", "LN10"), ("PA", "PAz"))
e1_read.arm_of = lambda cfg: ""  # the arm is in the folder's name; that function knows only the study's
R = {}
for d, arms in SOURCES.items():
    for f in sorted(p for p in (HERE.parent / "data" / d).iterdir() if p.is_dir() and p.name.count("_") == 3):
        tag, arm, _, seed = f.name.split("_")
        if arm in arms:
            R[arm, tag, seed] = e1_read.Run(f, results).ret("mul", 60, "all") >= .5
print(__doc__.split("\n\nUsage")[0], "\n")
T = [0] * 5
for a, b in PAIRS:
    K = sorted(k[1:] for k in R if k[0] == a)
    assert len(K) == 12 and all((b, *k) in R for k in K), (a, b, len(K))
    x, y = [R[(a, *k)] for k in K], [R[(b, *k)] for k in K]
    v = (12, sum(x), sum(y), sum(q and not p for p, q in zip(x, y)), sum(p and not q for p, q in zip(x, y)))
    T = [s + t for s, t in zip(T, v)]
    print(f"  {a:<5}{b:<5} runs per arm {v[0]}; copying with the penalty {v[1]}, without {v[2]}; only without {v[3]}, only with {v[4]}")
print(f"  all       runs per side {T[0]}; copying with the penalty {T[1]}, without {T[2]}; only without {T[3]}, only with {T[4]}")
