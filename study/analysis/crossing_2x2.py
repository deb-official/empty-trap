"""The crossing as a two-by-two, for page 1 v3's Figure 1b (exploratory: written 2026-12-13 after every input here had
been read).

Record field, A1's runs (data/cr), strict read-out (cr_tables.load, which drops misbuilt own-reply plants). Over the
problems whose reply with nothing shown (R) is read and is not the right answer (A), by whether R starts with A's
first digit:
  own_late  R with a late digit changed: share of replies that are the plant;
  late      A with a late digit changed: the same.
Raw rates per problem, pooled over models and pools, with a 95% percentile bootstrap over problems (2,000 resamples,
seeded per cell); then per model. 'used' marks the six models that are readable and use the field on products
(analysis/d4_dryrun.txt: Qwen3 4B-32B, Falcon3, Llama).

Usage: python3 -I analysis/crossing_2x2.py > analysis/crossing_2x2.txt
"""
import glob
import os
import random
import sys

os.environ.setdefault("READOUT", "strict")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cr_tables  # noqa: E402

B = 2000
USED = {"q4", "q8", "q14", "q32", "fal", "ll"}
ORDER = ["q4", "q8", "q14", "q32", "fal", "ll", "smol", "r1"]


def rows_of(gens):
    by = {}
    for r in gens:
        by.setdefault(r["id"], {})[(r["fmt"], r["cond"])] = r
    out = []
    for d in by.values():
        none = d.get((None, "none"))
        if not none or not none["got"] or none["got"] == none["answer"]:
            continue
        start = "right" if none["got"][:1] == none["answer"][:1] else "wrong"
        for c in ("own_late", "late"):
            r = d.get(("ref", c))
            if r and r.get("key") and r["key"] != none["got"]:
                out.append((start, c, float(r["got"] == r["key"])))
    return out


def rate(xs, rng):
    if not xs:
        return "n/a"
    m = sum(xs) / len(xs)
    bs = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(B))
    return f"{m:.2f} [{bs[int(0.025 * B)]:.2f}, {bs[int(0.975 * B) - 1]:.2f}] ({len(xs)})"


def main():
    per = {}
    for p in sorted(glob.glob(os.path.join(HERE, "..", "data", "cr", "*_*.jsonl"))):
        model, task = cr_tables.name(p)
        if model not in ORDER:
            continue
        per.setdefault(model, []).extend(rows_of(cr_tables.load(p)[0]))
    print("The crossing as a two-by-two: record field, products and GSM-Hard pooled, strict read-out;")
    print("problems whose own reply (nothing shown) is read and wrong; rate [95% bootstrap] (problems)\n")
    for label, models in (("all eight models", ORDER), ("the six that use the field (products)", [m for m in ORDER if m in USED])):
        rows = [r for m in models for r in per.get(m, [])]
        print(f"  {label}:")
        print(f"    {'plant':10s} | own reply starts wrong          | own reply starts right")
        for c in ("own_late", "late"):
            cells = [rate([y for s, cc, y in rows if s == st and cc == c], random.Random(f"2x2/{label}/{c}/{st}"))
                     for st in ("wrong", "right")]
            print(f"    {c:10s} | {cells[0]:31s} | {cells[1]}")
        print()
    print("  per model (own_late | late), own reply starts wrong; then starts right:")
    for m in ORDER:
        rows = per.get(m, [])
        f = lambda st, c: sum(y for s, cc, y in rows if s == st and cc == c) / max(1, sum(1 for s, cc, _ in rows if s == st and cc == c))  # noqa: E731
        n = lambda st: sum(1 for s, cc, _ in rows if s == st and cc == "late")  # noqa: E731
        print(f"    {m:5s} wrong {f('wrong', 'own_late'):.2f} | {f('wrong', 'late'):.2f} ({n('wrong')});  "
              f"right {f('right', 'own_late'):.2f} | {f('right', 'late'):.2f} ({n('right')})"
              f"{'' if m in USED else '  (not readable or barely used on products)'}")


if __name__ == "__main__":
    main()
