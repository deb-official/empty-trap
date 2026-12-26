"""The appendix's table of Pilots U and U2, from the readers' own outputs (order_read.txt, order2_read.txt).

Usage (from local/icml2027): python3 -I analysis/order_table.py
"""
import re

NAMES = {"q4": "Qwen3-4B", "q8": "Qwen3-8B", "q14": "Qwen3-14B", "q32": "Qwen3-32B", "fal": "Falcon3-7B", "ll": "Llama-3.1-8B", "smol": "SmolLM3-3B"}


def cells(p):
    return {(m[1], m[2]): m[0] for b in open(p).read().split("\n\n") if (m := re.match(r"== (\w+) (\w+):.*", b, re.S))}


u, v = cells("analysis/order_read.txt"), cells("analysis/order2_read.txt")
with open("../../sections/generated/pilot_order.tex", "w") as f:
    f.write("% written by local/icml2027/analysis/order_table.py\n\\begin{tabular}{lrrrrrrr}\n\\toprule\n"
            " & & \\multicolumn{2}{c}{Equal certainty} & \\multicolumn{2}{c}{Digits written} & \\multicolumn{2}{c}{Last digit first} \\\\\n"
            "Model & Rescued & 2--3 & 5--7 & Two & Three & Rescued & First digit \\\\\n\\midrule\n")
    for k, n in NAMES.items():
        a, b = u[k, "fwd"], v[k, "rev"]
        e = re.search(r"places 5 to 7 (\S+) \(n \d+\), places 2 and 3 (\S+) ", a)
        w = [re.search(rf"plant, {i} of its digits written: finished on (\S+)", a)[1] for i in (2, 3)]
        r = [re.search(r"rescued (\d+)", x)[1] for x in (a, b)]
        r = [x if len(x) < 4 else x[0] + "," + x[1:] for x in r]
        f.write(" & ".join([n, r[0], *((e[2], e[1]) if e else ("--", "--")), *w, r[1], re.search(r"rescued +p1 (\S+)", b)[1]]) + " \\\\\n")
    f.write("\\bottomrule\n\\end{tabular}\n")
