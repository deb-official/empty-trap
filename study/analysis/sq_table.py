"""The appendix's table of the two symbol pilots, from the fixed reader's outputs (sq_read.txt, sq2_read.txt): the record
line's judged cells. Writes sections/generated/pilot_symbols.tex.

Usage (from local/icml2027): python3 -I analysis/sq_table.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
M = {"fal": "Falcon3-7B", "ll": "Llama-3.1-8B", "q4": "Qwen3-4B", "q8": "Qwen3-8B", "q14": "Qwen3-14B"}
T = {"code": "Program output", "sort": "Sorted words", "letters": "Last letters", "shift": "Cipher", "shiftrev": "Cipher, reversed"}
o = ["% Written by local/icml2027/analysis/sq_table.py; do not edit.", "\\begin{tabular}{@{}llrrrrrrrrrr@{}}", "\\toprule",
     " & & & & \\multicolumn{7}{c}{Wrong only in place} & \\\\ \\cmidrule(lr){5-11}",
     "Task & Model & Use & Rescued & 1 & 2 & 3 & 4 & 5 & 6 & 7 & All wrong \\\\"]
for pilot, f in (("First pilot: the wrong symbol is another of the same answer", "sq_read.txt"),
                 ("Second pilot: the wrong symbol is in neither question nor answer", "sq2_read.txt")):
    o += ["\\midrule", f"\\multicolumn{{12}}{{@{{}}l}}{{\\emph{{{pilot}}}}} \\\\"]
    rows, left = [], 0
    for b in (HERE / f).read_text().split("\n== ")[1:]:
        name, task = b.split(":")[0].split()
        m = re.search(r"\[ref\] use ([+-][\d.]+), rescued (\d+) of (\d+); all wrong back ([\d.]+)\n\s+first share, places 1-7\s+([\d. ]+)", b)
        if m:
            rows.append((task, name, f"{T[task]} & {M[name]} & {float(m[1]):.2f} & {m[2]} of {m[3]} & "
                         + " & ".join(m[5].split()) + f" & {float(m[4]):.2f} \\\\"))
        else:
            left += 1
    rows.sort(key=lambda r: (list(T).index(r[0]), list(M).index(r[1])))
    o += [r[2] for r in rows]
    print(f, "judged", len(rows), "not judged", left)
o += ["\\bottomrule", "\\end{tabular}"]
(HERE.parents[2] / "sections" / "generated" / "pilot_symbols.tex").write_text("\n".join(o) + "\n")
