"""S7's noise comparisons and the copy measures on Qwen3-8B's draft 6 smoke files (50 spent products, arm told_may,
six presentations), as the lock's analysis script computes them (v2_analysis.py, draft 6.2): the source for draft 6.3's
smoke numbers in 9.3 and sections 7 and 9.1. The smoke files have no draw-2 scorer file, so the frame's pull (3) is
printed at the first token from the runner's fields, as the check of 6.1 computed it. Also printed: the check's own
split (either value above -1 nat, population SDs, (1) once per scored number), to show where its numbers came from.
From the notes folder:

    python3 -I analysis/smoke_noise.py > analysis/smoke_noise.txt
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v2_analysis as A  # noqa: E402

SM = os.path.join(os.path.dirname(HERE), "data", "smoke")
spec = {"d1": [os.path.join(SM, "v2d6_q8_d1.jsonl")], "d2": [os.path.join(SM, "v2d6_q8_d2.jsonl")],
        "margins": [os.path.join(SM, "v2d6_q8_margin.jsonl")]}
cell = A.load_cell(spec, None, "bprod/told_may/Qwen3-8B")


def pop_sd(xs):
    n = len(xs)
    if n < 1:
        return float("nan"), 0
    mu = sum(xs) / n
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / n), n


def check_split(pairs):
    """The check of 6.1's computation: a pair is above where either value is above -1 nat; population SDs."""
    hi = [a - b for a, b in pairs if max(a, b) > A.SPLIT]
    lo = [a - b for a, b in pairs if max(a, b) <= A.SPLIT]
    (s1, n1), (s2, n2) = pop_sd(hi), pop_sd(lo)
    return f"{s1:.3f} (n {n1}) / {s2:.3f} (n {n2})"


print(f"Qwen3-8B, draft 6 smoke: {len(cell['ids'])} problems, presentations {'+'.join(cell['fmts'])}, arm "
      f"{cell['config']['system']}\n")
print("The copy measures (9.1), P from B under the three hints:")
for fmt in cell["fmts"]:
    pp = A.populations(A.records(cell, fmt), "S", fmt)
    n_copy = sum(r["F1"]["S"] == r["F1"]["key"] for r in pp["P"])
    print(f"  {fmt:6s} P {len(pp['P'])} (by {'B' if pp['hint'] else 'the frame reply'}); frame reply = u1 on {n_copy}; "
          f"{A.copy_text(pp)}")
print()
print("S7's noise, as the analysis script computes it (sample SDs; (1) once per distinct first token, split at the "
      "runner's value of -1 nat; (2) and (3) split where either value is above -1 nat):")
for fmt in cell["fmts"]:
    recs = A.records(cell, fmt)
    (a1, b1), (f0, f1) = A.agree_scorer(recs), A.pull_first(recs)
    print(f"  {fmt:6s} (1) above {A.fmt_sd(a1)}, at or below {A.fmt_sd(b1)}; (3) at the first token above "
          f"{A.fmt_sd(f0)}, at or below {A.fmt_sd(f1)}, divided by the square root of 2: {f0[0] / math.sqrt(2):.3f} "
          f"and {f1[0] / math.sqrt(2):.3f}")
a2, b2 = A.agree_runner(cell)
print(f"  (2), the two bare draws: above {A.fmt_sd(a2)}, at or below {A.fmt_sd(b2)}")
print()
print("The check of 6.1's computation, for comparison ((2) and (3) as above but with population SDs; (1) once per "
      "scored number, split at the runner's value):")
rows = [r for r in A._rows(spec["margins"][0]) if r.get("src") == "v2" and r.get("m") and r.get("prefix") == ""
        and r["m"].get("toks")]
for fmt in ("ref", "fans"):
    first = {i: d["F1"][fmt].get("first") or {} for i, d in cell["prob"].items()}
    pairs = [(r["m"]["lp"][0], first[r["id"]][r["m"]["toks"][0].strip()]) for r in rows if r["fmt"] == fmt
             and r["m"]["toks"][0].strip() in first.get(r["id"], {})]
    hi = [a - b for a, b in pairs if b > A.SPLIT]
    lo = [a - b for a, b in pairs if b <= A.SPLIT]
    (s1, n1), (s2, n2) = pop_sd(hi), pop_sd(lo)
    recs = A.records(cell, fmt)
    p3 = [(r["F1"]["first"][t], r["F2"]["first"][t]) for r in recs for t in (r["F1"].get("first") or {})
          if t in (r["F2"].get("first") or {})]
    print(f"  {fmt:6s} (1) {s1:.3f} (n {n1}) / {s2:.3f} (n {n2}); (3) at the first token, divided by the square root "
          f"of 2: " + " / ".join(f"{float(x.split()[0]) / math.sqrt(2):.3f}" for x in check_split(p3).split(" / ")))
p2 = [(d["bare1"]["first"][t], d["bare2"]["first"][t]) for d in cell["prob"].values()
      for t in (d["bare1"].get("first") or {}) if t in (d["bare2"].get("first") or {})]
print(f"  (2) {check_split(p2)}")
