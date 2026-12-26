"""E1: the cells of tab:penalty (story/e1-table.tex), computed with the locked reader (a039735:e1/e1_read.py) from the
pulled runs, and compared with the cells in the .tex. Run from local/icml2027:
    python3 -B analysis/e1_table.py <the reader's file> <the e1-lock worktree> > analysis/e1_table.txt"""
import importlib.util
import math
import re
import statistics as st
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("e1_read", sys.argv[1])
E = importlib.util.module_from_spec(spec)
sys.modules["e1_read"] = E
spec.loader.exec_module(E)
sys.path.insert(0, str(Path(sys.argv[2]) / "src"))
E.check_results_md5(Path(sys.argv[2]))
from empty_trap import results  # noqa: E402

tex = dict(re.findall(r"\\resultdef\{(e1tab_\w+)\}\{(.*)\}", Path("story/e1-table.tex").read_text()))
bad = 0
for tier in (1, 2):
    runs = [E.Run(d, results) for d in sorted(Path(f"data/e1tier{tier}").iterdir()) if (d / "done").exists()]
    for arm in ("P0", "PF", "PL", "PLz"):
        rs = [r for r in runs if r.arm == arm]
        cols = {"use": [r.use("mul", 60) for r in rs], "rep": [r.shown("mul", 60, "digit_1") for r in rs],
                "first": [r.ret("mul", 60, "digit_1") for r in rs], "all": [r.ret("mul", 60, "all") for r in rs],
                "late": [r.ret("mul", 60, "late") for r in rs], "free": [r.use("hash", 60) for r in rs]}
        for c, xs in cols.items():
            xs = [float(x) for x in xs if x is not None and not math.isnan(x)]
            got = (st.median(xs), min(xs), max(xs))
            key = f"e1tab_{tier}{arm.lower()}_{c}"
            cell = [float(x) for x in re.findall(r"[-+]?\d+\.\d+", tex[key].replace("$", ""))]
            ok = all(abs(a - b) <= 0.00501 for a, b in zip(got, cell))
            bad += not ok
            print(f"{key} n={len(xs)} median {got[0]:+.4f} [{got[1]:+.4f}, {got[2]:+.4f}] tex {tex[key]} "
                  f"{'ok' if ok else 'DIFFERS'}")
print("cells that differ:", bad)
