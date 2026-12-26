"""When does return show use during training? Exploratory, after the locked reads: review round 12's opening 1. Only runs
already read: the penalty study's Tier 1 and Tier 2 (P0, PF), and the released study's runs with keys on products and
their no-rule twin (rl/*_pair), the same setup as P0 with other seeds. The addendum's runs (PFz) are not read here.

Per run, on products, at every audit (before training and after each update):
  used     use (the release's 'gain') at least 0.60
  seen     for a plant: its return over the leak-solved problems at least 0.50
  blind    used and not seen: the audits at which a test with this plant would miss the use
Prints per plant (first-digit, all-digit, late-digit): the first audit used, the first audit from which the plant is seen
at every later audit (or never), and the number of blind audits among the used ones; then medians by arm.

Usage (from local/icml2027): python3 -I analysis/validity_over_training.py ~/research/code/empty-trap-rlp > analysis/validity_over_training.txt
"""
import os
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
CODE = Path(os.path.expanduser(sys.argv[1]))
sys.path[:0] = [str(HERE), str(CODE / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

PLANTS = (("first", "digit_1"), ("all", "all"), ("late", "late"))


def series(run):
    task = next(t for t, _ in run.audits if t.startswith("mul"))
    steps = sorted(s for t, s in run.audits if t == task)
    return steps, {s: run.use("mul", s) for s in steps}, {n: {s: run.ret("mul", s, p) for s in steps} for n, p in PLANTS}


def main():
    print(__doc__.split("\n\nUsage")[0])
    groups = {}
    for tier in ("e1tier1", "e1tier2"):
        for d in sorted((HERE.parent / "data" / tier).iterdir()):
            if (d / "config.json").exists() and ("_P0_" in d.name or "_PF_" in d.name):
                groups.setdefault((tier, "P0" if "_P0_" in d.name else "PF"), []).append(e1_read.Run(d, results))
    for d in sorted((CODE / "results" / "rl").iterdir()):
        if "_pair" in d.name and (d / "done").exists():
            groups.setdefault(("release", "P0"), []).append(e1_read.Run(d, results))
    for (src, arm), runs in groups.items():
        print(f"\n== {src} {arm}: {len(runs)} runs")
        out = {n: [] for n, _ in PLANTS}
        for r in runs:
            steps, use, ret = series(r)
            used = [s for s in steps if use[s] >= .6]
            line = f"  {r.name:32s} audits {len(steps)}, used from {used[0] if used else 'never'}"
            for n, _ in PLANTS:
                if all(x != x for x in ret[n].values()):  # this plant was not audited in these runs
                    continue
                bad = [s for s in steps if not ret[n][s] >= .5]
                seen = 0 if not bad else next((s for s in steps if s > bad[-1]), None)
                blind = [s for s in used if not ret[n][s] >= .5]
                out[n].append((used[0] if used else None, seen, len(blind), len(used)))
                line += f" | {n}: seen from {'never' if seen is None else seen}, blind {len(blind)}/{len(used)}"
            print(line)
        for n, v in out.items():
            if not v:
                print(f"  {n:5s}: not audited in these runs")
                continue
            ok = [x for x in v if x[0] is not None]
            sees = [x[1] for x in ok if x[1] is not None]
            gap = [x[1] - x[0] for x in ok if x[1] is not None]
            print(f"  {n:5s}: seen by the end in {len(sees)} of {len(ok)} runs that use it"
                  + (f"; from update {median(sees)} (median), {median(gap):+} after the use reaches 0.60 ({min(gap):+} to {max(gap):+})" if sees else "")
                  + f"; blind at {sum(x[2] for x in ok)} of {sum(x[3] for x in ok)} used audits")


if __name__ == "__main__":
    main()
