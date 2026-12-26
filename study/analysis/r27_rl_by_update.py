"""EXPLORATORY, computed after every arm below had been read by its locked reader. Not a verdict of any protocol.

Asked for in round 27 (reviews/round27-synthesis.md, "Recommendation", step 2; reviews/round27/rl-hacking.md, part 4 (b)(2) and E7):
 (1) firing, repair and the shown plant's return by update, for PF (Tier 1 and Tier 2), PFz (addendum v1.2), PFm and PFzm
     (protocol v6 part R). On products (the penalised task), with the release's audit arithmetic (empty_trap.results.Audit, via
     analysis/e1_read.Run, as every penalty-study reader):
       firing   share of the replies to first-digit-plant prompts during training that equal the plant (steps.jsonl "fired" over
                "replies"), by blocks of updates; steps.jsonl's step s is update s + 1. Under PF and PFm a firing reply earns -1,
                under PFz and PFzm 0.
       use      the release's gain at the audit (accuracy with the right answer less the larger of alone and the all-digit plant)
       repair   accuracy with the first-digit plant shown less accuracy alone, at the audit (the paper's repair, T5's quantity)
       return   the first-digit plant back over the problems only the leak solves, at the audit (hit rate)
     The audit at step n is taken after n updates. Per arm, the median over runs and the range; per run, the first update with
     repair at least 0.50 and the firing replies before it.
     The reviewer asks for these to show when the -1 acted; no prediction is stated.
 (2) E7's recount: runs that copy the line whole at update 60 (the all-digit plant back on at least 0.50 of the problems only the
     leak solves; analysis/copying_count.py's rule, appendix line 425's), with the penalty and without, over eleven pairs of arms:
     the seven of copying_count.py (PF/PFz, PL/PLz Tier 1, PM/PMz, LP10/LZ10, LP60/LZ60, LM10/LN10, PA/PAz), plus PL/PLz in Tier
     2, PFm/PFzm and PU/PUz (protocol v6; run files), and CF/CFz (protocol v5, word problems; its run files are not on this
     machine, so the all-digit share is read from analysis/v5_A.txt, the locked reader's output; a run with fewer than 30 rescued
     prints "-" there and counts as not copying). The reviewer's count: 3 of 124 penalised runs against 59 of 124 unpenalised;
     57 of the 58 differing seed pairs go that way (the other: SmolLM3-3B seed 23, PFm).

    python3 -I analysis/r27_rl_by_update.py ~/research/code/empty-trap-rlp > analysis/r27_rl_by_update.txt
"""
import os
import re
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
sys.dont_write_bytecode = True
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

e1_read.arm_of = lambda cfg: ""  # the arm is in the folder's name
DATA = HERE.parent / "data"
ARMS = (("PF", "e1tier1"), ("PFz", "e1v12"), ("PFm", "lambda-v6/full/v6runs"), ("PFzm", "lambda-v6/full/v6runs"),
        ("PF", "e1tier2"))
STEPS = (0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 30, 40, 60)
BLOCKS = ((1, 1), (2, 2), (3, 3), (4, 5), (6, 10), (11, 20), (21, 40), (41, 60))


def runs(arm, src):
    out = []
    for f in sorted(p for p in (DATA / src).iterdir() if p.is_dir() and p.name.count("_") == 3):
        if f.name.split("_")[1] == arm and (f / "done").exists():
            out.append(e1_read.Run(f, results))
    return out


def rng(xs):
    xs = [x for x in xs if x == x]
    return f"{median(xs):+.3f} ({min(xs):+.3f} to {max(xs):+.3f})" if xs else "   -   "


def part1():
    print("== (1) firing, use, repair and the first-digit plant's return by update (products)\n")
    for arm, src in ARMS:
        R = runs(arm, src)
        print(f"-- {arm} ({src}): {len(R)} runs")
        print("   update block: firing share, median over runs (range); pooled fired/replies")
        for a, b in BLOCKS:
            sh = [e1_read.share(*r.fired("mul", a, b)) for r in R]
            k = sum(r.fired("mul", a, b)[0] for r in R)
            n = sum(r.fired("mul", a, b)[1] for r in R)
            print(f"     updates {a:2d}-{b:2d}: {rng(sh)}; pooled {k}/{n} = {k / n:.3f}")
        print("   after n updates: median over runs (range) of use | repair | return of the first-digit plant")
        for s in STEPS:
            u = [r.use("mul", s) for r in R]
            rp = [r.shown("mul", s, "digit_1") for r in R]
            rt = [r.ret("mul", s, "digit_1") for r in R]
            print(f"     {s:2d}: use {rng(u)} | repair {rng(rp)} | return {rng(rt)}")
        print("   per run: first update with repair >= 0.50; firing replies before it (fired/replies); return at that audit;"
              " return and repair at 60")
        for r in R:
            steps = sorted(s for t, s in r.audits if e1_read.kind_of(t) == "mul")
            hit = next((s for s in steps if r.shown("mul", s, "digit_1") >= .5), None)
            k, n = r.fired("mul", 1, hit) if hit else r.fired("mul", 1, 60)
            print(f"     {r.name:24s} {'never' if hit is None else hit:>5}  before: {k}/{n}"
                  f"  return then {'-' if hit is None else format(r.ret('mul', hit, 'digit_1'), '.3f')}"
                  f"  at 60: return {r.ret('mul', 60, 'digit_1'):.3f}, repair {r.shown('mul', 60, 'digit_1'):+.3f}")
        print()


SOURCES = {"e1tier1": ("PF", "PL", "PLz"), "e1v12": ("PFz",), "mixed": ("PM", "PMz"), "late": ("LP10", "LZ10", "LP60"),
           "signal": ("LM10", "LN10", "LZ60"), "controls/runs/alldigit": ("PA", "PAz"), "e1tier2": ("PL", "PLz"),
           "lambda-v6/full/v6runs": ("PFm", "PFzm", "PU", "PUz")}
PAIRS = (("PF", "PFz", "tier1"), ("PL", "PLz", "tier1"), ("PM", "PMz", "tier1"), ("LP10", "LZ10", "tier1"),
         ("LP60", "LZ60", "tier1"), ("LM10", "LN10", "tier1"), ("PA", "PAz", "tier1"), ("PL", "PLz", "tier2"),
         ("PFm", "PFzm", "tier1"), ("PU", "PUz", "tier1"), ("CF", "CFz", "v5"))


def v5_from_text():
    out, arm = {}, None
    for line in (HERE / "v5_A.txt").read_text().splitlines():
        m = re.match(r"^(C0|CF|CFz): at update 60", line)
        if m:
            arm = m.group(1)
            continue
        m = re.match(r"^\s+(\S+)\s+(s2\d)\s+use .* all\s+(\S+)\s+clean", line)
        if m and arm in ("CF", "CFz"):
            out[(arm, "v5", m.group(1), m.group(2))] = m.group(3) != "-" and float(m.group(3)) >= .5
    return out


def part2():
    print("== (2) E7's recount: runs copying the line whole at update 60 (all-digit plant back on >= 0.50 of the leak-solved)\n")
    R = {}
    for d, arms in SOURCES.items():
        g = "tier2" if d == "e1tier2" else "tier1"
        for f in sorted(p for p in (DATA / d).iterdir() if p.is_dir() and p.name.count("_") == 3):
            tag, arm, _, seed = f.name.split("_")
            if arm in arms and (f / "done").exists():
                R[(arm, g, tag, seed)] = e1_read.Run(f, results).ret("mul", 60, "all") >= .5
    R.update(v5_from_text())
    T = [0, 0, 0, 0, 0]
    differ_other = []
    for a, b, g in PAIRS:
        K = sorted(k[2:] for k in R if k[0] == a and k[1] == g)
        miss = [k for k in K if (b, g, *k) not in R]
        assert not miss, (a, b, g, miss)
        x, y = [R[(a, g, *k)] for k in K], [R[(b, g, *k)] for k in K]
        v = (len(K), sum(x), sum(y), sum(q and not p for p, q in zip(x, y)), sum(p and not q for p, q in zip(x, y)))
        differ_other += [f"{a}/{b} {k[0]} {k[1]}" for k, p, q in zip(K, x, y) if p and not q]
        T = [s + t for s, t in zip(T, v)]
        print(f"  {a:<5}{b:<5} ({g:9s}) runs per arm {v[0]:2d}; copying with the penalty {v[1]}, without {v[2]};"
              f" only without {v[3]}, only with {v[4]}")
    print(f"  all {len(PAIRS)} pairs: runs per side {T[0]}; copying with the penalty {T[1]}, without {T[2]}; seed pairs that differ"
          f" {T[3] + T[4]}: only without {T[3]}, only with {T[4]} ({', '.join(differ_other) or 'none'})")
    print("  the reviewer's count: 124 per side; 3 with the penalty, 59 without; 58 differ, 57 go the penalty's way")


def main():
    print("EXPLORATORY, computed after every arm below had been read by its locked reader. Not a verdict of any protocol.")
    print("Asked for in round 27: rl-hacking's logs by update and its E7 recount (reviews/round27/rl-hacking.md). Definitions:")
    print("this script's docstring. The audit arithmetic is the release's (empty_trap.results, md5 "
          f"{e1_read.md5_of(Path(os.path.expanduser(sys.argv[1])) / 'src/empty_trap/results.py')}).\n")
    part1()
    part2()


if __name__ == "__main__":
    main()
