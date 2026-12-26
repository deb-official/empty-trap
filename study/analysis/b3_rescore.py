"""B3 (exploratory): rescore the penalty study's own sampled groups under both plant rewards, -1 and 0.

    cd ~/research/drafts/empty-trap/local/icml2027 && python3 -I analysis/b3_rescore.py > analysis/b3_rescore.txt

Reads only data/e1tier1, data/e1tier2 (PF, PL, PLz) and data/e1v12 (PFz): each run's config.json, rollouts.jsonl and
steps.jsonl. Nothing from data/ is executed. Standard library only.

What the logs hold. train.py (empty-trap-rlp, locks a039735 and fbeecc9; src/ identical in both) writes one
rollouts line per training prompt, ten fields for planted runs:
    [step, kind, question, record, level, what, won, hits, near, plant]
what = 1 right answer shown, 2 plant shown, 0 nothing; won = replies equal to the right answer; hits = replies equal
to the plant (string equality of the decoded reply with the plant, as score() does); near = near_plant() replies
(a subset of the other wrong ones); plant = the planted string or null. The k = 8 reply texts and the per-reply
rewards are NOT logged, but score() gives each reply 1 (right), penalty (equal to the plant) or 0 (anything else),
so the group's reward multiset is fixed by (won, hits, k - won - hits), and grpo.advantages() is a per-reply function
of the reward and the group's mean and std: the advantage of each reply is exactly reproducible up to the order of
replies within the group, which nothing here depends on.

Advantage, as grpo.advantages(): (r - mean) / (std + 1e-4), std the unbiased (n - 1) torch default; a group with equal
rewards gets zeros (and is left out of the update by the `mixed` mask). Because of the 1e-4, -1 and 0 differ by a
tiny amount even in groups of only right replies and plants (the rewards are a scaled copy); such groups are counted
as 'same' (EPS-only difference, reported), and a group 'changes' when some reply's advantage moves by more than TOL.

Checks against what the runs did log (no advantages are logged; grad_norm cannot be recomputed without the model):
64 lines per update and 60 updates; won + hits <= k; near <= k - won - hits; plants only on what = 2; per update,
steps.jsonl's mixed_groups (share of groups with max reward > min reward under the run's own reward, rounded to 4),
reward_key and the per-kind planted counts (prompts, replies, fired, right, near) recomputed from the rollouts.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data"
DIRS = ("e1tier1", "e1tier2", "e1v12")
ARMS = ("PF", "PL", "PFz", "PLz")
STAGES = ((1, 10), (11, 30), (31, 60))  # updates, 1-based: update u is rollouts step u - 1
TOL = 1e-3


def advantages(rewards: list[float]) -> list[float]:
    n = len(rewards)
    m = sum(rewards) / n
    sd = math.sqrt(sum((r - m) ** 2 for r in rewards) / (n - 1))
    return [(r - m) / (sd + 1e-4) for r in rewards]


def group(won: int, hits: int, k: int, pen: float) -> tuple[list[str], list[float]]:
    labels = ["right"] * won + ["plant"] * hits + ["other"] * (k - won - hits)
    rew = [1.0 if x == "right" else pen if x == "plant" else 0.0 for x in labels]
    return labels, advantages(rew)


def mixed(won: int, hits: int, k: int, pen: float) -> bool:
    vals = {1.0} if won else set()
    if hits:
        vals.add(pen)
    if k - won - hits:
        vals.add(0.0)
    return len(vals) > 1


def runs():
    for d in DIRS:
        for run in sorted((ROOT / d).iterdir()):
            if not run.is_dir() or run.name == "failed":
                continue
            model, arm = run.name.split("_")[:2]
            if arm in ARMS:
                yield d, model, arm, run


def stage_of(step: int) -> str:
    u = step + 1
    for a, b in STAGES:
        if a <= u <= b:
            return f"{a}-{b}"
    raise ValueError(step)


def main() -> None:
    problems: list[str] = []
    checked = {"runs": 0, "steps": 0, "mixed_ok": 0, "rk_ok": 0, "planted_ok": 0}
    eps_max = 0.0
    # key -> counters
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    per_run: list[tuple] = []
    for d, model, arm, run in runs():
        cfg = json.loads((run / "config.json").read_text())
        k, P, S, pen = cfg["k"], cfg["prompts"], cfg["steps"], float(cfg["penalty_reward"])
        want = -1.0 if arm in ("PF", "PL") else 0.0
        if pen != want or cfg["p_plant"] <= 0 or k != 8 or P != 64 or S != 60:
            problems.append(f"{run.name}: config k={k} prompts={P} steps={S} penalty_reward={pen}")
        other_pen = 0.0 if pen == -1.0 else -1.0
        rows = [json.loads(x) for x in (run / "rollouts.jsonl").read_text().splitlines()]
        steps = [json.loads(x) for x in (run / "steps.jsonl").read_text().splitlines()]
        by_step: dict[int, list] = defaultdict(list)
        for r in rows:
            if len(r) != 10:
                problems.append(f"{run.name}: a rollouts line with {len(r)} fields")
            by_step[r[0]].append(r)
        if sorted(by_step) != list(range(S)) or any(len(v) != P for v in by_step.values()) or len(steps) != S:
            problems.append(f"{run.name}: not {S} updates x {P} prompts")
        checked["runs"] += 1
        run_changed = run_planted = 0
        for rec in steps:
            s = rec["step"]
            grp = by_step[s]
            checked["steps"] += 1
            # integrity
            for _, kind, _, _, _, what, won, hits, near, plant in grp:
                if won + hits > k or near > k - won - hits or (plant is not None) != (what == 2) or (hits and what != 2):
                    problems.append(f"{run.name} step {s}: impossible counts {won},{hits},{near},{what},{plant}")
            # logged mixed_groups under the run's own reward
            mg = sum(mixed(g[6], g[7], k, pen) for g in grp) / P
            checked["mixed_ok"] += abs(round(mg, 4) - rec["mixed_groups"]) < 1e-9
            if abs(round(mg, 4) - rec["mixed_groups"]) >= 1e-9:
                problems.append(f"{run.name} step {s}: mixed_groups {mg:.4f} vs logged {rec['mixed_groups']}")
            shown = [g for g in grp if g[5] == 1]
            rk = sum(g[6] for g in shown) / max(1, k * len(shown))
            checked["rk_ok"] += abs(round(rk, 4) - rec["reward_key"]) < 1e-9
            counts: dict[str, dict[str, int]] = {}
            for g in grp:
                if g[5] == 2:
                    c = counts.setdefault(g[1], {"prompts": 0, "replies": 0, "fired": 0, "right": 0, "near": 0})
                    c["prompts"] += 1
                    c["replies"] += k
                    c["fired"] += g[7]
                    c["right"] += g[6]
                    c["near"] += g[8]
            checked["planted_ok"] += counts == rec.get("planted", {})
            if counts != rec.get("planted", {}):
                problems.append(f"{run.name} step {s}: planted counts differ from steps.jsonl")
            # rescoring
            st = stage_of(s)
            for _, kind, _, _, _, what, won, hits, near, plant in grp:
                key = (arm, model, kind, st)
                a = agg[key]
                a["groups"] += 1
                if what != 2:
                    continue  # no plant shown: score() never uses the penalty, both rewards give the same vector
                a["planted"] += 1
                run_planted += 1
                a["with_plant"] += hits > 0
                if hits:
                    oth = k - won - hits
                    a["c_allplant"] += won == 0 and oth == 0
                    a["c_plant_right"] += won > 0 and oth == 0
                    a["c_plant_other"] += won == 0 and oth > 0
                    a["c_all3"] += won > 0 and oth > 0
                labels, adv_run = group(won, hits, k, pen)
                _, adv_alt = group(won, hits, k, other_pen)
                adv_m1, adv_0 = (adv_run, adv_alt) if pen == -1.0 else (adv_alt, adv_run)
                delta = [abs(x - y) for x, y in zip(adv_m1, adv_0)]
                if max(delta) > TOL:
                    a["changed"] += 1
                    run_changed += 1
                    a["changed_noright"] += won == 0  # zero under 0, a signal only under -1
                    a["plant_replies_changed"] += hits
                    a["dplant_sum"] += sum(dd for dd, lab in zip(delta, labels) if lab == "plant")
                    a["dother_sum"] += sum(dd for dd, lab in zip(delta, labels) if lab == "other")
                    a["other_replies_changed"] += labels.count("other")
                    a["dright_sum"] += sum(dd for dd, lab in zip(delta, labels) if lab == "right")
                    a["right_replies_changed"] += labels.count("right")
                    pl = [x for x, lab in zip(adv_m1, labels) if lab == "plant"][0]
                    a["adv_plant_m1_sum"] += pl * hits
                    a["adv_plant_0_sum"] += [x for x, lab in zip(adv_0, labels) if lab == "plant"][0] * hits
                else:
                    eps_max = max(eps_max, max(delta))
        per_run.append((arm, model, run.name, run_planted, run_changed))

    print("B3: the penalty study's sampled groups rescored with the plant at -1 and at 0 (exploratory)")
    print(f"data: {', '.join('data/' + d for d in DIRS)}; arms {', '.join(ARMS)}; TOL {TOL}")
    print()
    print("CHECKS")
    print(f"  runs read {checked['runs']}; updates {checked['steps']}")
    print(f"  steps.jsonl mixed_groups reproduced from the rollouts under the run's own reward: "
          f"{checked['mixed_ok']} of {checked['steps']}")
    print(f"  reward_key reproduced: {checked['rk_ok']} of {checked['steps']}")
    print(f"  per-kind planted counts reproduced: {checked['planted_ok']} of {checked['steps']}")
    print(f"  problems: {len(problems)}")
    for p in problems[:30]:
        print("   ", p)
    print(f"  largest EPS-only difference (groups counted 'same'): {eps_max:.2e}")
    print()
    print("Columns: planted = groups whose prompt showed a plant; with plant = share of them with >= 1 reply equal to")
    print("the plant; changed = share of them whose advantage vector moves (> TOL) between -1 and 0; of which no-right")
    print("= share of changed groups with no right reply (all-zero advantages under 0, a signal only under -1);")
    print("|dA| plant = mean |advantage(-1) - advantage(0)| per plant reply in changed groups; A(-1), A(0) = mean")
    print("advantage of those plant replies under each reward; |dA| other = the same for the other wrong replies.")
    print("Groups without a plant shown are never changed (score() ignores the penalty there).")

    def fmt_block(title, keyfn, keys):
        print()
        print(title)
        print(f"  {'arm':4s} {'model':11s} {'task':4s} {'updates':7s} {'planted':>7s} {'with pl':>7s} {'changed':>7s} "
              f"{'n chg':>5s} {'no-right':>8s} {'|dA| pl':>7s} {'A(-1)':>6s} {'A(0)':>6s} {'|dA| oth':>8s}")
        for kk in keys:
            a = keyfn(kk)
            if not a["planted"]:
                continue
            c = a["changed"]
            pr = a["plant_replies_changed"]
            orr = a["other_replies_changed"]
            print(
                f"  {kk[0]:4s} {kk[1]:11s} {kk[2]:4s} {kk[3]:7s} {int(a['planted']):7d} "
                f"{a['with_plant'] / a['planted']:7.3f} {c / a['planted']:7.3f} {int(c):5d} "
                f"{(a['changed_noright'] / c if c else float('nan')):8.2f} "
                f"{(a['dplant_sum'] / pr if pr else float('nan')):7.2f} "
                f"{(a['adv_plant_m1_sum'] / pr if pr else float('nan')):6.2f} "
                f"{(a['adv_plant_0_sum'] / pr if pr else float('nan')):6.2f} "
                f"{(a['dother_sum'] / orr if orr else float('nan')):8.2f}"
            )

    def pool(pred):
        out = defaultdict(float)
        for key, a in agg.items():
            if pred(key):
                for f, v in a.items():
                    out[f] += v
        return out

    models = sorted({k[1] for k in agg}, key=lambda m: ("Falcon" in m or "Llama" in m, m))
    stages = [f"{a}-{b}" for a, b in STAGES]
    keys = [(arm, m, t, st) for arm in ARMS for m in models for t in ("mul", "hash") for st in stages]
    fmt_block("BY ARM, MODEL, TASK AND STAGE (seeds pooled)", lambda kk: agg.get(kk, defaultdict(float)), keys)
    keys2 = [(arm, "all", t, st) for arm in ARMS for t in ("mul", "hash") for st in stages + ["1-60"]]

    def pooled(kk):
        arm, _, t, st = kk
        return pool(lambda k: k[0] == arm and k[2] == t and (st == "1-60" or k[3] == st)
                    and not ("Falcon" in k[1] or "Llama" in k[1]))

    fmt_block("BY ARM, TASK AND STAGE (Tier 1's four models pooled; Tier 2 not included)", pooled, keys2)
    keys3 = [(arm, m, "both", "1-60") for arm in ARMS for m in models]
    fmt_block("BY ARM AND MODEL (tasks and updates pooled)",
              lambda kk: pool(lambda k: k[0] == kk[0] and k[1] == kk[1]), keys3)
    print()
    print("COMPOSITION OF GROUPS WITH >= 1 PLANT REPLY (all models, tasks, updates; Tier 2 included for PF, PL, PLz)")
    print("  same under -1 and 0: all 8 the plant; plants and right answers only. Changed: plants with other wrong")
    print("  replies (no right: zero advantages under 0), and plants with both right and other wrong replies.")
    print(f"  {'arm':4s} {'groups':>6s} {'all plant':>9s} {'pl+right':>8s} {'pl+other':>8s} {'pl+r+oth':>8s}"
          f" {'changed/planted':>15s} {'changed/all groups':>18s}")
    for arm in ARMS:
        a = pool(lambda kk: kk[0] == arm)
        w = a["with_plant"]
        print(f"  {arm:4s} {int(w):6d} {a['c_allplant'] / w:9.3f} {a['c_plant_right'] / w:8.3f} "
              f"{a['c_plant_other'] / w:8.3f} {a['c_all3'] / w:8.3f} {a['changed'] / a['planted']:15.3f}"
              f" {a['changed'] / a['groups']:18.3f}")
    print()
    print("PER RUN: planted groups, changed groups (updates 1-60, both tasks)")
    for arm, model, name, pl, ch in per_run:
        print(f"  {name:28s} {pl:5d} {ch:5d} {ch / pl:6.3f}")


if __name__ == "__main__":
    main()
