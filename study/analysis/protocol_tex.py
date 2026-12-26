"""The released protocol's pass marks and run list, for the appendix, from protocol/PROTOCOL.md at v0.1.0 (read from
git; its words, with LaTeX markup only). Writes sections/generated/protocol_marks.tex and protocol_runs.tex.

Usage, from the notes folder: python3 -I analysis/protocol_tex.py
"""
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "..", "sections", "generated")
REPO = os.path.expanduser("~/research/code/empty-trap")
text = subprocess.run(["git", "-C", REPO, "show", "v0.1.0:protocol/PROTOCOL.md"], capture_output=True, text=True,
                      check=True).stdout


def tex(s):
    parts = re.split(r"`([^`]*)`", s)
    out = []
    for i, p in enumerate(parts):
        p = p.replace("%", r"\%").replace("_", r"\_").replace("&", r"\&").replace("#", r"\#")
        if i % 2:
            p = p.replace("/", r"/\allowbreak{}")
            out.append(rf"\texttt{{{p}}}")
        else:
            p = p.replace("≤", r"$\le$").replace("≥", r"$\ge$")
            out.append(re.sub(r"\*([^*]+)\*", r"\\emph{\1}", p))
    return "".join(out)


def rows(section, ncol):
    body = text.split(f"\n## {section}\n")[1].split("\n## ")[0]
    got = [[c.strip() for c in line.strip().strip("|").split("|")] for line in body.splitlines() if line.startswith("|")]
    assert all(len(r) == ncol for r in got), section
    return got[2:]


HEAD = "% Written by local/icml2027/analysis/protocol_tex.py from the code repository's protocol/PROTOCOL.md at v0.1.0; " \
       "do not edit.\n"


def main():
    marks = rows("Statements", 3)
    assert len(marks) == 14
    with open(os.path.join(OUT, "protocol_marks.tex"), "w") as f:
        f.write(HEAD + "\\begin{tabularx}{\\linewidth}{@{}l>{\\raggedright\\arraybackslash}X@{}}\n\\toprule\n"
                " & A case is good if \\\\\n\\midrule\n"
                + "".join(f"{a} & {tex(c)} \\\\\n" for a, _, c in marks) + "\\bottomrule\n\\end{tabularx}\n")
    runs = rows("Runs", 3)
    with open(os.path.join(OUT, "protocol_runs.tex"), "w") as f:
        f.write(HEAD + "\\begin{tabularx}{\\linewidth}{@{}>{\\raggedright\\arraybackslash}p{0.2\\linewidth}"
                ">{\\raggedright\\arraybackslash}Xl@{}}\n\\toprule\nRuns & What & Used by \\\\\n\\midrule\n"
                + "".join(f"{tex(a)} & {tex(b)} & {tex(c)} \\\\\n" for a, b, c in runs)
                + "\\bottomrule\n\\end{tabularx}\n")


if __name__ == "__main__":
    main()
