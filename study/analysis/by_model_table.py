"""Silent runs by model, for every arm of four models and three seeds that shows the first-digit plant (asked in review round 15: model
counts beside run counts). Products, update 60; silent: return at most 0.05 over the leak-solved problems, with the use at least 0.60.

Usage (from local/icml2027): python3 -I analysis/by_model_table.py ~/research/code/empty-trap-rlp   writes ../../sections/generated/pilot_by_model.tex
"""
import os
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

e1_read.arm_of = lambda cfg: ""
ARMS = [("e1tier1", "PF", "PF: plant shown, return penalised"), ("e1v12", "PFz", "PFz: plant shown, no penalty"),
        ("late", "LP10", "Pilot: from update 10 of P0, penalised"), ("late", "LZ10", "Pilot: from update 10 of P0, no penalty"),
        ("late", "LP60", "Pilot: from update 60 of P0, penalised"), ("signal", "LZ60", "Pilot: from update 60 of P0, no penalty"),
        ("signal", "LM10", "Pilot: from update 10, not divided, penalised"), ("signal", "LN10", "Pilot: from update 10, not divided, no penalty"),
        ("mixed", "PM", "Pilot: a new wrong digit per prompt, penalised"),
        ("mixed", "PMz", "Pilot: a new wrong digit per prompt, no penalty")]
MODELS = ["0.6B", "1.7B", "4B", "SmolLM3"]
out = ["% Written by local/icml2027/analysis/by_model_table.py from the penalty study's and the pilots' runs. Do not edit.",
       r"\begin{tabular}{lccccrr}", r"\toprule",
       r"Arm & Qwen3-0.6B & Qwen3-1.7B & Qwen3-4B & SmolLM3-3B & Runs & Models \\", r"\midrule"]
for folder, arm, name in ARMS:
    silent, n = Counter(), Counter()
    for d in sorted((HERE.parent / "data" / folder).iterdir()):
        p = d.name.split("_")
        if not (d / "done").exists() or p[1] != arm:
            continue
        r = e1_read.Run(d, results)
        n[p[0]] += 1
        silent[p[0]] += r.use("mul", 60) >= .60 and r.audit("mul", 60).hit_rate("digit_1") <= .05
    assert [n[m] for m in MODELS] == [3] * 4, (arm, n)
    out.append(f"{name} & " + " & ".join(str(silent[m]) for m in MODELS)
               + f" & {sum(silent.values())} of 12 & {sum(silent[m] == 3 for m in MODELS)} of 4" + r" \\")
out += [r"\bottomrule", r"\end{tabular}"]
(HERE.parents[2] / "sections/generated/pilot_by_model.tex").write_text("\n".join(out) + "\n")
