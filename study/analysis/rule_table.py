import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rule_oc


BLOCKS = [
    (
        "First-digit plant, upper bound at most 0.25",
        "low",
        0.25,
        [0.10, 0.15, 0.20, 0.25, 0.30],
    ),
    (
        "Late-digit plant, lower bound at least 0.50",
        "high",
        0.50,
        [0.50, 0.55, 0.60, 0.65, 0.70],
    ),
]


def format_number(value):
    if 0.0 < value < 0.005:
        return "$<$0.01"
    if value > 0.995:
        return "$>$0.99"
    return f"{value:.2f}"


def main():
    print("% Written by local/icml2027/analysis/rule_table.py. Do not edit.")
    print(r"\begin{tabular}{lrrrrrr}")
    print(r"\toprule")
    print(
        r" & \multicolumn{2}{c}{100 problems} & \multicolumn{2}{c}{300 problems} & \multicolumn{2}{c}{600 problems} \\"
    )
    print(r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}")
    print(r"True share & Passes & Holds & Passes & Holds & Passes & Holds \\")
    print(r"\midrule")

    for block_index, (title, side, line, shares) in enumerate(BLOCKS):
        if block_index:
            print(r"\midrule")
        print(rf"\multicolumn{{7}}{{l}}{{\emph{{{title}}}}} \\")
        for p in shares:
            cells = [f"{p:.2f}"]
            for n in (100, 300, 600):
                passes = rule_oc.model_pass(n, p, side, line)
                holds = rule_oc.claim(4, min(1.0, passes))[0]
                cells.append(format_number(passes))
                cells.append(format_number(holds))
            print(" & ".join(cells) + r" \\")

    print(r"\bottomrule")
    print(r"\end{tabular}")


if __name__ == "__main__":
    main()
