"""The appendix's table of the locked symbol test, from the locked reader's output (sym_read.txt). Writes sections/generated/symbol_test.tex
and prints the ranges that numbers_manual.tex quotes.

Usage (from local/icml2027): python3 -I analysis/sym_table.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
M = {"q1": "Qwen3-1.7B", "q32": "Qwen3-32B", "granite": "Granite 3.3 8B", "phi4": "Phi-4"}
T = {"near": "Moved 1 to 5", "far": "Moved 6 to 12", "mirror": "Mirrored"}
o = ["% Written by local/icml2027/analysis/sym_table.py; do not edit.", "\\begin{tabular}{@{}llrrrrrrrrrrr@{}}", "\\toprule",
     " & & & & \\multicolumn{7}{c}{Wrong only in place} & & Later \\\\ \\cmidrule(lr){5-11}",
     "Model & Task & Use & Rescued & 1 & 2 & 3 & 4 & 5 & 6 & 7 & All wrong & less 1 \\\\"]
import json

C = json.loads((HERE / "sym_counts.txt").read_text())  # counts from the locked reader's functions (analysis/sym_counts.py)


def two(v):
    return f"{v:.2f}".replace("-", "$-$")


text = (HERE / "sym_read.txt").read_text().split("\nVerdicts")[0]
for fmt, head in (("ref", "Record line (judged)"), ("prof", "Professor hint (tabled)")):
    o += ["\\midrule", f"\\multicolumn{{13}}{{@{{}}l}}{{\\emph{{{head}}}}} \\\\"]
    rows = []
    for b in text.split("\n== ")[1:]:
        name, task = b.split(":")[0].split()
        failed = re.search(r"failed alone (\d+)", b)[1]
        s = b.split(f"  [{fmt}] ")[1].split("\n  [")[0]
        use, res = re.match(r"use ([\d.-]+) .*?rescued (\d+)", s).groups()
        places = re.search(r"places 1-7 ([\d. ]+)", s)[1].split()
        y = {k: re.search(rf"{k} .*?(-?[\d.]+) \((-?[\d.]+) to (-?[\d.]+)\)", s.split("\n", 1)[1]).groups() for k in ("Y1", "Y2", "Y3", "Y4")}
        rows.append((use, places, y))
        c = C[f"{name} {task} {fmt}"]
        assert c["rescued"] == int(res) and abs(c["use"] - float(use)) < 6e-4, (name, task, fmt)
        frac = [k / n if n else float("nan") for k, n in c["places"]]
        assert all(abs(x - float(q)) < 6e-4 for x, q in zip(frac, places)), (name, task, fmt)
        o.append(f"{M[name]} & {T[task]} & {two(c['use'])} & {int(res):,} of {int(failed):,} & " + " & ".join(map(two, frac))
                 + f" & {two(c['all'][0] / c['all'][1])} & {two(c['Y4'])} \\\\")
    print(fmt, "cells", len(rows), "use", *(g(float(r[0]) for r in rows) for g in (min, max)))
    for k in ("Y1", "Y2", "Y3", "Y4"):
        v = [[float(x) for x in r[2][k]] for r in rows]
        print(" ", k, "from", min(x[0] for x in v), "to", max(x[0] for x in v), "| lowest lower bound", min(x[1] for x in v), "highest upper bound", max(x[2] for x in v))
    for j in (2, 3):
        print("  place", j, min(float(r[1][j - 1]) for r in rows), max(float(r[1][j - 1]) for r in rows))
o += ["\\bottomrule", "\\end{tabular}"]
(HERE.parents[2] / "sections" / "generated" / "symbol_test.tex").write_text("\n".join(o) + "\n")
