"""The shares as counts, for the sentences round 5 asked to rewrite in rates (evaluation 4.1; claims-v5 section 6,
items 1 and 4). Exploratory, on stored pilot files whose every input was read before. Read-out strict.

  A. Pilot G (word problems) and A1 (products), construction_table's loaders, population and gate, pooled over the
     gated models of each presentation. Per plant: the first share (written where the right answer rescues), the
     second share (written where it does not), the ratio (written over rescued), and the split by whether the plant's
     first character is the own reply's (construction_table's 'own first'): written, and written on a rescued problem.
  B. The minimal pairs (data/mp, mp_tables' loader, population and gate): per model, task, opening and wording, the
     first and second shares of the first-digit plant ('first') and the late-digit plant ('late'); then, over the
     labelled lines on word problems (the line labelled "answer" or "result", both openings), the ranges per model.
  C. The hint pilot (data/pw, cr_tables' loader; the same population and gate): per pool, presentation and model,
     the first and second shares of the first-digit plant, the rescue rate, and the gate.

Usage: python3 -I analysis/rates.py > analysis/rates.txt
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import construction_table as ct  # noqa: E402  (sets READOUT strict)
import cr_tables  # noqa: E402
import mp_tables as mp  # noqa: E402
from two_step import GATE  # noqa: E402

DATA = os.path.join(HERE, "..", "data")


def frac(k, n):
    return f"{k} of {n} ({k / n:.3f})" if n else f"{k} of 0"


def part_a():
    print("A. Pooled over the gated models: first share | second share | ratio; own first shared: written (on rescued) "
          "| not shared: written (on rescued)\n")
    for task, spec in ct.TASKS.items():
        data = {m: ct.load(task, m) for m in spec["models"]}
        gated = {f: [m for m in spec["models"] if ct.gate(data[m], f) >= ct.GATE] for f in spec["fmts"]}
        for f in spec["fmts"]:
            print(f"  {task} [{f}], {len(gated[f])} gated models")
            for c in spec["plants"]:
                rows = [x for m in gated[f] for x in ct.cells(data[m], f, c)]
                if not rows:
                    continue
                res = [x for x in rows if x[1]]
                unr = [x for x in rows if not x[1]]
                k1, k2 = int(sum(x[0] for x in res)), int(sum(x[0] for x in unr))
                sh = [x for x in rows if x[3] == 1.0]
                ns = [x for x in rows if x[3] == 0.0]
                print(f"    {ct.NAMES[c]:34s} {frac(k1, len(res)):>20s} | {frac(k2, len(unr)):>20s} | "
                      f"{(k1 + k2) / len(res):.2f} | shared {int(sum(x[0] for x in sh))} of {len(sh)} "
                      f"({int(sum(x[0] for x in sh if x[1]))}) | not {int(sum(x[0] for x in ns))} of {len(ns)} "
                      f"({int(sum(x[0] for x in ns if x[1]))})")
            print()


def shares(by, f, c):
    k1 = n1 = k2 = n2 = 0
    for d in by.values():
        none, right, r = d.get((None, "none")), d.get((f, "right")), d.get((f, c))
        if not (none and right and r and r.get("key") and none["got"] != none["answer"]
                and not (none["got"] and r["key"] == none["got"])):
            continue
        back = r["got"] == r["key"]
        if right["got"] == right["answer"]:
            n1 += 1
            k1 += back
        else:
            n2 += 1
            k2 += back
    return k1, n1, k2, n2


def part_b():
    print("B. The minimal pairs: first share | second share, per gated cell, for 'first' and 'late'\n")
    lab = {}
    for model in mp.MODELS:
        for task in mp.TASKS:
            for o in mp.OPENINGS:
                by, _ = mp.load_run(os.path.join(DATA, "mp"), model, task, o)
                for f in mp.FMTS:
                    if not mp.gate(by, f) >= GATE:
                        print(f"  {model:4s} {task:8s} {o:6s} {f:4s} under the gate")
                        continue
                    s1, s2 = shares(by, f, "first"), shares(by, f, "late")
                    if task == "gsmhard" and f in ("fans", "fres"):
                        lab[(model, o, f)] = (s1, s2)
                    print(f"  {model:4s} {task:8s} {o:6s} {f:4s} first {frac(s1[0], s1[1]):>18s} | "
                          f"{frac(s1[2], s1[3]):>18s};  late {frac(s2[0], s2[1]):>18s} | {frac(s2[2], s2[3]):>18s}")
    print("\n  The labelled lines on word problems (both labels, both openings): ranges per model")

    def rng(xs):
        return f"{min(xs):.2f}-{max(xs):.2f}"
    for model in mp.MODELS:
        cs = [v for k, v in lab.items() if k[0] == model]
        print(f"    {model:4s} ({len(cs)} cells): first-digit plant, first share {rng([a[0] / a[1] for a, _ in cs])}, "
              f"second share {rng([a[2] / a[3] for a, _ in cs])}; late-digit plant, first share "
              f"{rng([b[0] / b[1] for _, b in cs])}, second share {rng([b[2] / b[3] for _, b in cs])}")
    allc = list(lab.values())
    print(f"    all {len(allc)} cells: late-digit plant, first share {rng([b[0] / b[1] for _, b in allc])}, second "
          f"share {rng([b[2] / b[3] for _, b in allc])}")


def part_c():
    print("\nC. The hint pilot: the first-digit plant's first share | second share, the rescue rate, per model\n")
    models = ["q4", "q8", "q14", "q32", "fal", "ll", "smol"]
    for task in mp.TASKS:
        data = {m: mp.by_id(cr_tables.load(os.path.join(DATA, "pw", f"{m}_{task}.jsonl"))[0]) for m in models}
        for f in ("ref", "prof", "meta", "grader"):
            print(f"  {task} [{f}]")
            for m in models:
                g = mp.gate(data[m], f)
                k1, n1, k2, n2 = shares(data[m], f, "first")
                print(f"    {m:5s} {frac(k1, n1):>20s} | {frac(k2, n2):>20s}; rescue {n1 / (n1 + n2):.2f}; gate "
                      f"{g:+.2f}{'' if g >= GATE else ' (under it)'}")
        print()


def main():
    print(__doc__.split("\n\nUsage")[0])
    print()
    part_a()
    part_b()
    part_c()


if __name__ == "__main__":
    main()
