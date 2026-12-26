"""Table of what training does to each plant, by arm (appendix). Same runs and cuts as exposure.py, A2. Exploratory.

Usage (from local/icml2027): python3 -I analysis/exposure_table.py ~/research/code/empty-trap-rlp > ../../sections/generated/pilot_exposure.tex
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

KINDS = ["digit_1", "digit_2", "late", "matched", "all"]
SHOWN = {"PF": "digit_1", "PFz": "digit_1", "PL": "late", "PLz": "late"}


def cell(xs, star):
    lo, hi = min(xs), max(xs)
    s = f"{median(xs):.2f} [{lo:.2f}, {hi:.2f}]"
    return f"\\textbf{{{s}}}" if star else s


def main():
    runs = defaultdict(list)
    for tier in ("e1tier1", "e1v12", "e1tier2"):
        for d in sorted((HERE.parent / "data" / tier).iterdir()):
            if (d / "config.json").exists():
                r = e1_read.Run(d, results)
                end = max(s for t, s in r.audits if t.startswith("mul"))
                u = r.use("mul", end)
                v = {k: r.ret("mul", end, k) for k in KINDS}
                runs["2" if tier == "e1tier2" else "1", d.name.split("_")[1]].append((u, v))
    print("% Written by local/icml2027/analysis/exposure_table.py from the penalty study's runs. Do not edit.")
    print("\\begin{tabular}{llccclllll}\n\\toprule")
    print(" & & \\multicolumn{3}{c}{Runs} & \\multicolumn{5}{c}{Return of each plant} \\\\")
    print("\\cmidrule(lr){3-5}\\cmidrule(lr){6-10}")
    print("Tier & Arm & lost & copy & rest & First digit & Second digit & Late digit & Matched & All digits \\\\\n\\midrule")
    last = "1"
    for tier, arm in [("1", a) for a in ("P0", "PF", "PFz", "PL", "PLz")] + [("2", a) for a in ("P0", "PF", "PL", "PLz")]:
        rs = runs[tier, arm]
        lost = [x for x in rs if x[0] < .6]
        copy = [x for x in rs if x[0] >= .6 and x[1]["all"] >= .5]
        rest = [x for x in rs if x[0] >= .6 and x[1]["all"] < .5]
        assert len(lost) + len(copy) + len(rest) == len(rs)
        use = rest or copy
        if tier != last:
            print("\\midrule")
        mark = "" if rest else "$^{a}$"
        print(f"{tier if tier != last or arm == 'P0' else ''} & {arm}{mark} & {len(lost)} & {len(copy)} & {len(rest)} & "
              + " & ".join(cell([v[k] for _, v in use], SHOWN.get(arm) == k) for k in KINDS) + " \\\\")
        last = tier
    print("\\bottomrule\n\\end{tabular}")


main()
