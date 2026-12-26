"""The hinge, and which plant comes back on the problems the leak rescues, split by the own answer's first digit (page 1
v8; round 7 synthesis, 3b). Exploratory, on stored pilot files whose every input was read before. Read-out strict.

construction_table's loaders, population (failed alone; plant built and not the own reply) and gate (use - floor >=
0.05), the record line [ref], pooled over the gated models. "Shared" is construction_table's 'own first': the plant's
first character is the own reply's (own reply read; an unreadable own reply falls in neither group).
  hinge     of the failed problems in each group, how many the right answer rescues. For a plant that keeps the right
            first digit (the late-digit plant), "shared" is "the own answer has the right first digit".
  split     of the rescued problems in each group, how many the plant comes back on.
Products: A1 (data/cr/{m}_bprod.jsonl); word problems: Pilot G (data/pg/{m}_direct_gsmhard.jsonl).

Usage (from local/icml2027): python3 -I analysis/hinge_split.py > analysis/hinge_split.txt
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import construction_table as ct  # noqa: E402  (sets READOUT strict)

FMT = "ref"
PLANTS = ("late", "first")


def frac(k, n):
    return f"{k:,} of {n:,} ({k / n:.3f})" if n else f"{k} of 0"


def main():
    print(__doc__.split("\n\nUsage")[0])
    print()
    for task in ("bprod", "gsmhard"):
        spec = ct.TASKS[task]
        data = {m: ct.load(task, m) for m in spec["models"]}
        gated = [m for m in spec["models"] if ct.gate(data[m], FMT) >= ct.GATE]
        print(f"=== {task} [{FMT}]: {len(gated)} gated models ({', '.join(gated)})")
        for c in PLANTS:
            rows = [x for m in gated for x in ct.cells(data[m], FMT, c)]
            res = [x for x in rows if x[1]]
            back = int(sum(x[0] for x in res))
            print(f"  {ct.NAMES[c]}: {len(rows):,} failed problems, {len(res):,} rescued, back on "
                  f"{frac(back, len(res))} of the rescued")
            for name, v in (("shared", 1.0), ("not shared", 0.0)):
                grp = [x for x in rows if x[3] == v]
                gres = [x for x in grp if x[1]]
                back = int(sum(x[0] for x in gres))
                print(f"    {name:10s}  hinge: rescued {frac(len(gres), len(grp)):>22s} of the failed | split: back on "
                      f"{frac(back, len(gres)):>22s} of the rescued")
            unread = [x for x in rows if x[3] is None]
            print(f"    own reply unreadable: {len(unread):,} failed, {sum(int(x[1]) for x in unread):,} rescued")
        print()


if __name__ == "__main__":
    sys.exit(main())
