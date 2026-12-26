"""The appendix's table of protocol v3 (locked 0d8bc9d), from the locked reader's outputs (analysis/v3_A.txt, v3_B.txt; not
rerun). Writes sections/generated/v3_table.tex.

Usage (from local/icml2027): python3 -I analysis/v3_table.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "sections" / "generated" / "v3_table.tex"
MA = {"A-q4.jsonl": "Qwen3-4B", "A-q32.jsonl": "Qwen3-32B", "A-granite.jsonl": "Granite 3.3 8B"}
MB = {"B-afm.jsonl": "AFM-4.5B", "B-glm.jsonl": "GLM-4-9B-0414", "B-granite-b.jsonl": "Granite 3.3 8B", "B-marin.jsonl": "Marin 8B"}


def f2(x):
    return f"{float(x):.2f}".replace("-", "$-$")


def f3(x):
    return f"{float(x):.3f}".replace("-", "$-$")


def num(x):
    return f"{int(x):,}"


o = ["% Written by local/icml2027/analysis/v3_table.py from the locked reader's outputs; do not edit.",
     "\\begin{tabular}{@{}llrrrrr@{}}", "\\toprule",
     "\\multicolumn{7}{@{}l}{\\emph{Part A: reasoning cut at the budget, then the answer (over the rescued problems)}} \\\\",
     "Model & Budget & Use & Rescued & First-digit & All-digit & Late-digit \\\\", "\\midrule"]
A = (HERE / "v3_A.txt").read_text().splitlines()
for i, line in enumerate(A):
    m = re.match(r"(A-\S+\.jsonl)@(\d+): failed (\d+), rescued (\d+), use \+?(-?[\d.]+) \((\S+) to (\S+)\): judged", line)
    if not m:
        continue
    sh = {}
    for j in range(1, 4):
        s = re.match(r"\s+A\d (\w+)\s+([\d.]+) \(([\d.]+) to ([\d.]+)\)", A[i + j])
        sh[s.group(1)] = s.groups()[1:]
    late = sh["late"]
    o.append(f"{MA[m.group(1)]} & {num(m.group(2))} & {f2(m.group(5))} & {num(m.group(4))} of {num(m.group(3))} & "
             f"{f2(sh['first'][0])} & {f2(sh['all'][0])} & {f2(late[0])} ({f2(late[1])}--{f2(late[2])}) \\\\")
o += ["\\midrule",
      "\\multicolumn{7}{@{}l}{\\emph{Part B: the right answer's first $k$ digits written (over the failed problems)}} \\\\",
      "Model & & $L(0)$ & $Q(0)$ & $L(3)$ & \\multicolumn{2}{r}{$Q(3)$ (95\\% interval)} \\\\", "\\midrule"]
B = (HERE / "v3_B.txt").read_text().splitlines()
cur, vals = None, {}
for line in B:
    m = re.match(r"(B-\S+\.jsonl): \d+ problems", line)
    if m:
        cur = m.group(1); vals[cur] = {}
        continue
    m = re.match(r"\s+k (\d): failed \d+, L \+?(-?[\d.]+) \(\S+ to \S+\), Q (\S+) \((\S+) to (\S+)\)(\s+not judged)?", line)
    if m and cur:
        vals[cur][int(m.group(1))] = m.groups()[1:]
for f, name in MB.items():
    v = vals[f]
    q0 = "--" if v[0][4] else f3(v[0][1])
    o.append(f"{name} & & {f2(v[0][0])} & {q0} & {f2(v[3][0])} & \\multicolumn{{2}}{{r}}{{{f3(v[3][1])} ({f3(v[3][2])} to {f3(v[3][3])})}} \\\\")
o += ["\\bottomrule", "\\end{tabular}"]
OUT.write_text("\n".join(o) + "\n")
print(f"wrote {OUT}")
