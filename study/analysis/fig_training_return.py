"""The penalty study's figure: use and each plant's return during training, per arm, medians over Tier 1's runs with the
range of the first-digit and late-digit plants and of use shaded. From validity_over_training.py's readings (use: the release's 'gain';
return: over the leak-solved problems). A run without leak-solved problems at an audit is left out of that audit's
returns. Writes sections/generated/pilot_fig_curves.tex. Arms drawn: those named on the command line whose runs exist.

Usage (from local/icml2027): python3 -I analysis/fig_training_return.py ~/research/code/empty-trap-rlp P0 PF
(with PFz, after the addendum's one reading: PANEL_W=4.0 and P0 PF PFz)
"""
import math
import os
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

TITLE = {"P0": "The leak, no plant (P0)", "PF": "Plant penalised (PF)", "PFz": "Plant shown, no penalty (PFz)"}
FOLDER = {"P0": "e1tier1", "PF": "e1tier1", "PFz": "e1v12"}
LINES = [("use", None, "etInk", "", "use of the leak"), ("late", "late", "etMatched", "", "late-digit plant"),
         ("first", "digit_1", "etAll", "", "first-digit plant"), ("all", "all", "etAll", "densely dotted,", "all-digit plant")]
W = float(os.environ.get("PANEL_W", 6.3))
H = 2.9


def x(u):
    return W * math.log2(1 + u) / math.log2(61)


def main(arms):
    o = ["% Written by local/icml2027/analysis/fig_training_return.py; do not edit.",
         "\\begin{tikzpicture}[font=\\footnotesize,line width=.4pt]",
         *(f"\\definecolor{{{k}}}{{HTML}}{{{v}}}" for k, v in (("etMatched", "257DE0"), ("etAll", "F47230"),
           ("etInk", "191919"), ("etSoft", "59636E"), ("etGrid", "E6E8EB"), ("etAxis", "C2C2C2")))]
    for k, arm in enumerate(arms):
        runs = [e1_read.Run(d, results) for d in sorted((HERE.parent / "data" / FOLDER[arm]).iterdir())
                if (d / "config.json").exists() and f"_{arm}_" in d.name]
        assert len(runs) == 12, (arm, len(runs))
        x0 = k * (W + 1.15)
        for t in (0, .5, 1):
            o.append(f"\\draw[{'etAxis' if t == 0 else 'etGrid'}] ({x0:.3f},{H * t:.3f}) -- ({x0 + W:.3f},{H * t:.3f});")
            o.append(f"\\node[etSoft,anchor=east] at ({x0 - .05:.3f},{H * t:.3f}) {{{t:g}}};")
        for u in (0, 2, 5, 10, 20, 60):
            o.append(f"\\node[etSoft,anchor=north] at ({x0 + x(u):.3f},-.06) {{{u}}};")
        o.append(f"\\node[etInk,anchor=base west] at ({x0 - .1:.3f},{H + .2:.3f}) {{{TITLE[arm]}}};")
        if k == len(arms) // 2:
            o.append(f"\\node[etInk,anchor=north] at ({x0 + W / 2:.3f},-.42) {{Update of training (scale of log(1 + update))}};")
        steps = sorted(s for t, s in runs[0].audits if t.startswith("mul"))
        curves = []
        for name, plant, color, style, _ in LINES:
            lo, mid, hi = [], [], []
            for s in steps:
                v = [r.use("mul", s) if plant is None else r.ret("mul", s, plant) for r in runs]
                v = [max(y, 0) for y in v if y == y]
                lo.append(min(v)), mid.append(median(v)), hi.append(max(v))
            pt = lambda ys: " -- ".join(f"({x0 + x(s):.3f},{H * y:.3f})" for s, y in zip(steps, ys))  # noqa: E731
            if arm == "PFz" and name == "first":  # the runs end in two ways: each run is drawn, no median
                for r in runs:
                    v = [(s, r.ret("mul", s, plant)) for s in steps]
                    line = " -- ".join(f"({x0 + x(s):.3f},{H * y:.3f})" for s, y in v if y == y)
                    curves.append(f"\\draw[{color},line width=.5pt,line join=round] {line};")
                continue
            if arm == "PFz" and name == "all":
                continue
            if name != "all":
                back = " -- ".join(f"({x0 + x(s):.3f},{H * y:.3f})" for s, y in reversed(list(zip(steps, lo))))
                o.append(f"\\fill[{color},opacity=.10] {pt(hi)} -- {back} -- cycle;")
            curves.append(f"\\draw[{color},{style}line width=1pt,line join=round] {pt(mid)};")
        o += curves
    o.append(f"\\node[etInk,rotate=90,anchor=south] at (-.6,{H / 2:.3f}) {{Share}};")
    at = 0.0
    for _, _, color, style, label in LINES:
        o.append(f"\\draw[{color},{style}line width=1pt] ({at:.3f},{H + .78:.3f}) -- ++(.45,0);")
        o.append(f"\\node[etInk,anchor=west] at ({at + .5:.3f},{H + .78:.3f}) {{{label}}};")
        at += 1.0 + .165 * len(label)
    o.append("\\end{tikzpicture}")
    out = HERE.parents[2] / "sections" / "generated" / "pilot_fig_curves.tex"
    out.write_text("\n".join(o) + "\n")
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[2:])
