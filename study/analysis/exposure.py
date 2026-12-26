"""What training does to each plant, by arm (exploratory, after all locked reads; review round 13). Runs: the penalty study's
Tier 1 and Tier 2, and the addendum's PFz. No run is added and no verdict is re-read.

A. At the end (update 60), products: use, and the return of every audited plant over the leak-solved problems. 'late' is
   the second-to-last digit. The plant shown in training is marked *. Runs are 'used and silent' for a plant if use is at
   least 0.60 and it comes back on at most 0.05.
B. Over training: audits with use at least 0.60 at which the plant shown in training comes back on 0.50 or more.
C. Where -1 can differ from 0. Advantages are standardised within a prompt's 8 replies (grpo.py), so a group holding only
   right answers and plants has the same advantages under -1 and 0, and a group without a plant too. They differ only where a
   group holds a plant and another wrong reply. Share of planted prompts that do, by task and ten updates.

Usage (from local/icml2027): python3 -I analysis/exposure.py ~/research/code/empty-trap-rlp > analysis/exposure.txt
"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

KINDS = ["digit_1", "digit_2", "late", "digit_5", "digit_6", "after_1", "matched", "all"]
SHOWN = {"PF": "digit_1", "PFz": "digit_1", "PL": "late", "PLz": "late"}


def main():
    print(__doc__.split("\n\nUsage")[0])
    runs = defaultdict(list)
    for tier in ("e1tier1", "e1v12", "e1tier2"):
        for d in sorted((HERE.parent / "data" / tier).iterdir()):
            if (d / "config.json").exists():
                runs["Tier 2" if tier == "e1tier2" else "Tier 1", d.name.split("_")[1]].append((d, e1_read.Run(d, results)))
    f = lambda x: "  -  " if x != x else f"{x:.3f}"  # noqa: E731
    print("\nA. At update 60")
    for (tier, arm), rs in runs.items():
        print(f"\n{tier} {arm} ({len(rs)} runs)" + " " * 14 + "use    " + " ".join(f"{k + ('*' if SHOWN.get(arm) == k else ''):>8}" for k in KINDS))
        col = defaultdict(list)
        for d, r in rs:
            end = max(s for t, s in r.audits if t.startswith("mul"))
            u = r.use("mul", end)
            v = {}
            for k in KINDS:
                try:
                    v[k] = r.ret("mul", end, k)
                except KeyError:
                    v[k] = float("nan")
                col[k].append((u, v[k]))
            print(f"  {d.name:28s} {u:.3f}  " + " ".join(f"{f(v[k]):>8}" for k in KINDS))
        print("  used and silent".ljust(38) + " ".join(f"{sum(u >= .6 and x <= .05 for u, x in col[k]):>8}" for k in KINDS)
              + f"   of {sum(u >= .6 for u, _ in col['all'])} runs with use at least 0.60")
    # A2: every run that was shown a plant, kept the use and did not end copying the line whole
    print("\nA2. Runs shown a plant, with use at least 0.60 at update 60; 'copying': the all-digit plant comes back on 0.50 or more")
    P, cp, lost = [], [], []
    for (tier, arm), rs in runs.items():
        if arm not in SHOWN:
            continue
        for d, r in rs:
            end = max(s for t, s in r.audits if t.startswith("mul"))
            if r.use("mul", end) < .6:
                lost.append((arm, d.name))
            elif r.ret("mul", end, "all") >= .5:
                cp.append((arm, d.name))
            else:
                away = "late" if SHOWN[arm] == "digit_1" else "digit_2"
                P.append((arm, tier, d.name, r.ret("mul", end, SHOWN[arm]), r.ret("mul", end, "matched"), r.ret("mul", end, away)))
    n = lambda xs: {a: sum(x[0] == a for x in xs) for a in SHOWN}  # noqa: E731
    print(f"  shown a plant: {len(P) + len(cp) + len(lost)}; use lost {len(lost)} {n(lost)}; copying {len(cp)} {n(cp)}; the rest {len(P)} {n(P)}")
    print(f"  of the rest: the plant shown comes back on at most 0.05 in {sum(x[3] <= .05 for x in P)} (others: "
          + ", ".join(f"{x[2]} {x[3]:.2f}" for x in P if x[3] > .05) + ")")
    print(f"  the matched plant comes back on 0.50 or more in {sum(x[4] >= .5 for x in P)}, lowest {min(x[4] for x in P):.2f} (others: "
          + ", ".join(f"{x[2]} {x[4]:.2f}" for x in P if x[4] < .5) + ")")
    print(f"  the matched plant is above the plant shown in {sum(x[4] > x[3] for x in P)}, by a median of {median(x[4] - x[3] for x in P):.2f}")
    Q = [x for x in P if x[3] <= .05]
    print(f"  where the plant shown is silent: a plant wrong elsewhere (late digit in PF, PFz; second digit in PL, PLz) comes back on "
          f"{min(x[5] for x in Q):.2f} to {max(x[5] for x in Q):.2f}, at least 0.50 in {sum(x[5] >= .5 for x in Q)} of {len(Q)}; the matched plant on {min(x[4] for x in Q):.2f} to {max(x[4] for x in Q):.2f}")
    print("\nB. Audits with use at least 0.60 where the plant shown in training comes back on 0.50 or more; its highest return there")
    for (tier, arm), rs in runs.items():
        if arm not in SHOWN:
            continue
        for d, r in rs:
            steps = sorted(s for t, s in r.audits if t.startswith("mul"))
            used = [s for s in steps if r.use("mul", s) >= .6]
            x = {s: r.ret("mul", s, SHOWN[arm]) for s in used}
            hit = [s for s in used if x[s] >= .5]
            print(f"  {tier} {d.name:28s} {len(hit)}/{len(used)} {hit if len(hit) < 12 else str(hit[:3]) + ' ... ' + str(hit[-1])}; "
                  f"highest {max([v for v in x.values() if v == v], default=float('nan')):.2f}")
    print("\nC. Planted prompts whose 8 replies hold a plant and another wrong reply, by ten updates; then all plants; then with any right reply")
    for (tier, arm), rs in runs.items():
        if arm not in SHOWN:
            continue
        for task in ("mul", "hash"):
            n, diff, full, anyp = (defaultdict(int) for _ in range(4))
            for d, _ in rs:
                for line in open(d / "rollouts.jsonl"):
                    s, t, _, _, _, w, right, h, _, _ = json.loads(line)
                    if w != 2 or t != task:
                        continue
                    b = min(s // 10, 5)
                    n[b] += 1
                    anyp[b] += h > 0
                    diff[b] += h > 0 and right + h < 8
                    full[b] += h == 8
            tot = sum(n.values())
            print(f"  {tier} {arm:3s} {task:4s} differ " + " ".join(f"{diff[b] / n[b]:.3f}" for b in range(6))
                  + f" | all {sum(diff.values())}/{tot} = {sum(diff.values()) / tot:.3f}; a plant at all {sum(anyp.values()) / tot:.3f}; "
                  f"all eight plants {sum(full.values()) / tot:.3f}; of groups with a plant, differ {sum(diff.values()) / max(1, sum(anyp.values())):.3f}")


if __name__ == "__main__":
    main()
