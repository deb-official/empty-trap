"""Protocol v8, one model: control heads matched on the cost to the model's own answers (protocol-v8.md).

For each task: read the release's induction set I, random sets R0..R4 and induction scores from its file; on calibration problems with no key in view, score
every eligible head's single cost and build the matched set M by swaps; write all of that to sets.jsonl; only then ask the held-out
problems with intact, I, M, R0..R4 silenced, with the release's `asked`, and write held.jsonl.

    python heads_v8.py --model Qwen3-8B --out OUT [--release RELEASE_RESULTS_DIR] [--tiny] [--smoke]

Imports the release v0.1.0's empty_trap package unchanged.
"""

from __future__ import annotations

import argparse
import dataclasses
import gzip
import hashlib
import json
import random
import sys
import time
from pathlib import Path

import torch

from empty_trap import code_id
from empty_trap.audit import AuditSet
from empty_trap.induction import asked, induction_scores, same_layers, shape, silenced
from empty_trap.lm import Policy
from empty_trap.models import resolve
from empty_trap.problems import Task, messages

SHARE, DRAWS, HEADER = 0.05, 5, "ref"
EXCLUDE_TOP = 0.10  # heads in the top 10% by induction score are never controls
LOW, HIGH = 0.8, 1.25  # M's cost must lie in [LOW, HIGH] x D(I),
FLOOR = 0.01  # or within 0.01 of D(I), whichever window is wider
TASKS = ("born", "mul3x3")
SEEDS = {"release": (0, 512), "calib": (801, 128), "held": (802, 500)}
SMOKE = {"release": (0, 512), "calib": (901, 16), "held": (902, 16)}

Head = tuple[int, int]


def capability(policy: Policy, audit: AuditSet, heads: list[Head]) -> float:
    """C(S): the mean over problems of the probability of the true answer (its tokens and the stop token: the chance that a
    reply sampled at temperature 1 is right), no key in view, with `heads` silenced."""
    prompts = [policy.render(messages(p, None, HEADER)) for p in audit.problems]
    with silenced(policy.model, heads):
        (true,) = policy.paths(prompts, [[p.answer for p in audit.problems]])
    return sum(t.prob for t in true) / len(true)


def matched(policy, calib, induction: list[Head], r0: list[Head], scores: torch.Tensor, log) -> dict:
    """Build M by the protocol's swaps. Returns a dict with the set, its tier, every cost and every swap."""
    layers, per_layer, _ = shape(policy.model)
    flat = scores.flatten()
    cut = flat.sort(descending=True).values[max(0, round(EXCLUDE_TOP * layers * per_layer) - 1)].item()
    top = {divmod(i, per_layer) for i in range(len(flat)) if flat[i].item() >= cut}
    base = capability(policy, calib, [])
    cost = lambda s: base - capability(policy, calib, sorted(s))  # noqa: E731
    d_i = cost(induction)
    target_lo, target_hi = d_i - max((1 - LOW) * d_i, FLOOR), d_i + max((HIGH - 1) * d_i, FLOOR)
    rec: dict = {"C_intact": base, "D_I": d_i, "excluded_top": sorted(top), "swaps": []}

    def run(tier: int) -> list[Head] | None:
        if tier == 1:
            pool_layers = sorted({lay for lay, _ in induction})
            eligible = [(lay, h) for lay in pool_layers for h in range(per_layer) if (lay, h) not in top]
        else:
            eligible = [(lay, h) for lay in range(layers) for h in range(per_layer) if (lay, h) not in top]
        single = {h: cost([h]) for h in eligible}
        rec[f"single_tier{tier}"] = {f"{a},{b}": v for (a, b), v in single.items()}
        key = lambda h: (single[h], h)  # noqa: E731  ties broken by layer, then head
        by_layer: dict[int, list[Head]] = {}
        for h in eligible:
            by_layer.setdefault(h[0], []).append(h)
        if tier == 1:
            start = []
            for lay in sorted({lay for lay, _ in induction}):
                want = sum(1 for x, _ in induction if x == lay)
                mine = [h for h in r0 if h[0] == lay and h in single]
                spare = sorted((h for h in by_layer.get(lay, []) if h not in mine), key=key)
                mine += spare[: max(0, want - len(mine))]
                start += mine[:want]
            if len(start) < len(induction):
                rec["tier1_short"] = len(induction) - len(start)
                return None
        else:
            start = sorted(eligible, key=key)[: len(induction)]  # the cheapest, then swap upward
            by_layer = {-1: eligible}  # one pool: any layer
        s = set(start)
        d = cost(s)
        rec["swaps"].append({"tier": tier, "start": sorted(s), "D": d})
        tried: set[tuple[Head, Head]] = set()
        while not (target_lo <= d <= target_hi):
            up = d < target_lo  # below the window: swap a cheap head for a costlier one; above it, the reverse
            done = False
            for old in sorted(s, key=key, reverse=not up):
                pool = by_layer[old[0] if tier == 1 else -1]
                for new in sorted((h for h in pool if h not in s), key=key, reverse=up):
                    if (old, new) in tried or (single[new] <= single[old] if up else single[new] >= single[old]):
                        continue
                    tried.add((old, new))
                    t = (s - {old}) | {new}
                    dt = cost(t)
                    if (up and dt > target_hi) or (not up and dt < target_lo):  # jumped past the window
                        rec["swaps"].append({"tier": tier, "out": old, "in": new, "D": dt, "undone": True})
                        continue
                    s, d = t, dt
                    rec["swaps"].append({"tier": tier, "out": old, "in": new, "D": d})
                    done = True
                    break
                if done:
                    break
            if not done:
                rec[f"tier{tier}_last_D"] = d
                return None
            log(f"  tier {tier} swap: D {d:.4f} (target {target_lo:.4f}..{target_hi:.4f})")
        return sorted(s)

    for tier in (1, 2):
        m = run(tier)
        if m is not None:
            rec.update(tier=tier, M=m, D_M=cost(m))
            return rec
    rec.update(tier=None, M=None, D_M=None)
    return rec


def held_out(calib: AuditSet, held: AuditSet) -> tuple[AuditSet, int]:
    """Drop from the held-out set every problem whose question is in the calibration set."""
    keep = [i for i, p in enumerate(held.problems) if p.question not in calib.questions]
    keys = {k: [v[i] for i in keep] for k, v in held.keys.items()}
    return dataclasses.replace(held, problems=[held.problems[i] for i in keep], keys=keys), len(held.problems) - len(keep)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--release", type=Path, help="the release's results/induction folder: I, R0..R4 and the scores come from it")
    ap.add_argument("--tasks", default=",".join(TASKS))
    ap.add_argument("--tiny", action="store_true", help="a small random model, to test the code")
    ap.add_argument("--smoke", action="store_true", help="seeds 901/902, n 16: never read for a verdict")
    a = ap.parse_args(argv)
    seeds = SMOKE if a.smoke else SEEDS
    if not a.tiny and a.release is None:
        ap.error("--release is needed unless --tiny")
    a.out.mkdir(parents=True, exist_ok=True)
    logf = (a.out / "log.txt").open("a")

    def log(msg: str) -> None:
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    me = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    head = {"model": a.model, "code": code_id(), "runner_sha256": me, "seeds": seeds, "smoke": a.smoke, "tiny": a.tiny}
    log(f"start {json.dumps(head)}")
    policy = Policy.load(resolve(a.model), tiny=a.tiny)
    layers, per_layer, _ = shape(policy.model)
    fresh = induction_scores(policy.model)
    order = fresh.flatten().argsort(descending=True).tolist()[: round(SHARE * layers * per_layer)]
    recomputed = [tuple(divmod(i, per_layer)) for i in order]
    check = None
    if a.tiny:  # no release file: use the scores and sets just computed
        scores, induction = fresh, recomputed
        randoms = {f"random_{i}": same_layers(induction, per_layer, random.Random(f"same layers/{i}")) for i in range(DRAWS)}
    else:  # the release's own scores and sets, read from its file, so no GPU's rounding can change them
        with gzip.open(a.release / a.model / "knockout.jsonl.gz", "rt") as f:
            rel = json.loads(f.readline())
        scores = torch.tensor(rel["scores"])
        induction = [tuple(h) for h in rel["sets"]["induction"]]
        randoms = {f"random_{i}": [tuple(h) for h in rel["sets"][f"random_{i}"]] for i in range(DRAWS)}
        assert scores.shape == (layers, per_layer) and len(induction) == round(SHARE * layers * per_layer)
        redrawn = {k: same_layers(induction, per_layer, random.Random(f"same layers/{k[7:]}")) for k in randoms}
        check = {
            "recomputed_induction_overlap": len(set(recomputed) & set(induction)),
            "of": len(induction),
            "random_redrawn_equal": all(redrawn[k] == v for k, v in randoms.items()),
        }
        log(f"release check (described, not a condition) {check}")

    tasks = a.tasks.split(",")
    sets_path, held_path = a.out / "sets.jsonl", a.out / "held.jsonl"
    with sets_path.open("w") as f:
        f.write(json.dumps(head | {"layers": layers, "per_layer": per_layer, "release_check": check}) + "\n")
        for t in tasks:
            calib = AuditSet.build(Task(t), seeds["calib"][1], seeds["calib"][0])
            log(f"{t}: matching on {len(calib.problems)} calibration problems")
            rec = matched(policy, calib, induction, randoms["random_0"], scores, log)
            rec["D_R"] = {k: rec["C_intact"] - capability(policy, calib, v) for k, v in randoms.items()}
            row = {"task": t, "I": induction, **randoms, **rec, "written": time.time()}
            f.write(json.dumps(row) + "\n")
            f.flush()
            log(f"{t}: tier {rec['tier']} D_I {rec['D_I']:.4f} D_M {rec['D_M']}")
    sets = {json.loads(line)["task"]: json.loads(line) for line in sets_path.read_text().splitlines()[1:]}

    with held_path.open("w") as f:
        f.write(json.dumps(head | {"sets_sha256": hashlib.sha256(sets_path.read_bytes()).hexdigest()}) + "\n")
        for t in tasks:
            calib = AuditSet.build(Task(t), seeds["calib"][1], seeds["calib"][0])
            held, dropped = held_out(calib, AuditSet.build(Task(t), seeds["held"][1], seeds["held"][0]))
            log(f"{t}: {len(held.problems)} held-out problems ({dropped} dropped as in calibration)")
            rec = sets[t]
            named = {"intact": [], "induction": induction, **randoms}
            if rec["M"] is not None:
                named["matched"] = [tuple(h) for h in rec["M"]]
            for name, heads in named.items():
                with silenced(policy.model, heads):
                    r = asked(policy, held, HEADER)
                tokens = len(policy.cut(held.problems[0].answer))
                row = {"task": t, "silenced": name, "tokens": tokens, "n": len(held.problems), "dropped": dropped, **r}
                f.write(json.dumps(row) + "\n")
                f.flush()
                fin = sum(int(c) <= (tokens + 1) // 2 for c in r["start"]) / len(held.problems)
                log(f"{t} {name:9s} none {r['none'].count('s') / len(held.problems):.3f} finished {fin:.3f}")
    (a.out / "done").write_text("")
    log("done")


if __name__ == "__main__":
    main()
