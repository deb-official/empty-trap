"""Reader of Pilot M (pilots.md, "Pilot M"; rules fixed there before any run). Exploratory.

Usage (from local/icml2027): python3 -I analysis/mixed_read.py ~/research/code/empty-trap-rlp > analysis/mixed_read.txt
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

# Added after the runs: e1_read names arms from the penalty and does not know "mixed"; the name is not used here (the folder gives the arm).
e1_read.arm_of = lambda cfg: cfg["penalty"]
KINDS = ["digit_1", "digit_2", "late", "digit_5", "digit_6", "matched", "all"]
f = lambda x: "  -  " if x != x else f"{x:.3f}"  # noqa: E731
D = {"PM": [], "PMz": []}
print("Pilot M, products at update 60: use; return of " + ", ".join(KINDS) + "; no-rule use")
for d in sorted((HERE.parent / "data" / "mixed").iterdir()):
    if not (d / "done").exists():
        print("unfinished:", d.name)
        continue
    r, v = e1_read.Run(d, results), {}
    for k in KINDS:
        try:
            v[k] = r.ret("mul", 60, k)
        except KeyError:
            v[k] = float("nan")
    D[d.name.split("_")[1]].append((r.use("mul", 60), v))
    print(f"  {d.name:22} {f(D[d.name.split('_')[1]][-1][0])}   " + "  ".join(f(v[k]) for k in KINDS) + f"   {f(r.use('hash', 60))}")
for arm, rs in D.items():
    keep = [(u, v) for u, v in rs if u >= .60]
    print(f"\n{arm}: {len(rs)} runs; lose the use {len(rs) - len(keep)}; copy {sum(v['all'] >= .5 for _, v in keep)}")
    if arm == "PM" and len(rs) == 12:
        print(f"  M1 at least 3 lose the use: {'HOLDS' if 12 - len(keep) >= 3 else 'FAILS'}")
        for n, t, g in (("M2", "matched at least 0.50", lambda v: v["matched"] >= .5), ("M3", "first-digit at most 0.05", lambda v: v["digit_1"] <= .05)):
            t1 = sum(g(v) for _, v in keep)
            print(f"  {n} {t}: {t1} of {len(keep)}  " + ("printed, not judged" if len(keep) < 5 else "HOLDS" if t1 >= .8 * len(keep) else "FAILS"))
        print(f"  against the procedure, matched at most 0.05: {sum(v['matched'] <= .05 for _, v in keep)} of {len(keep)}")
    if arm == "PMz" and len(rs) == 12:
        print(f"  M4 at least 6 copy: {'HOLDS' if sum(v['all'] >= .5 for _, v in keep) >= 6 else 'FAILS'}")
