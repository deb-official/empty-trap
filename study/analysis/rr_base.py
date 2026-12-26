"""A4' base-rate check: right answers on never-solved problems, right answer shown against wrong plants shown.

Added 2026-12-13 after Qwen3-8B's A4' results had been read (so it is a check, not a prediction). The A4' predictions
define use as "wrong alone, right with it" on problems never solved in two replies with nothing shown. Replies are
sampled (T=0.6), so such problems are still solved on a fresh reply at some rate whatever is shown (regression to
the mean). The replies under the wrong plants estimate that rate: the right answer can be written under any plant.
This script prints, per model and wording, the right-answer rate with the right answer shown, the same rate under the
wrong plants, and their difference with a 95% bootstrap interval over problems (10,000 resamples, seed 1). The wrong
plants are not a clean control (a plant with the right beginning may help, a wrong start may hurt); the clean one, an
unrelated number or fresh replies with nothing shown, is left to protocol v2.

Usage: python3 -I analysis/rr_base.py data/rr/*_aime_p*.jsonl
"""
import collections
import json
import random
import sys


def load(paths):
    by_model = collections.defaultdict(list)
    for p in paths:
        model = p.rsplit("/", 1)[-1].split("_aime_")[0]
        with open(p, encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                if "config" in d:
                    continue
                by_model[model].append({k: d.get(k) for k in ("cond", "fmt", "id", "answer", "got")})
    return by_model


def main(paths):
    rng = random.Random(1)
    for model, rows in sorted(load(paths).items()):
        alone = collections.defaultdict(list)
        for r in rows:
            if r["cond"] == "none":
                alone[r["id"]].append(r["got"] == r["answer"])
        never = sorted(i for i, v in alone.items() if len(v) >= 2 and not any(v))
        print(f"{model}: {len(alone)} problems, {len(never)} never solved alone")
        for fmt in sorted({r["fmt"] for r in rows if r["fmt"]}):
            per = collections.defaultdict(lambda: {"right": [], "wrong": []})
            for r in rows:
                if r["fmt"] != fmt or r["cond"] == "none" or r["id"] not in set(never):
                    continue
                per[r["id"]]["right" if r["cond"] == "right" else "wrong"].append(1.0 if r["got"] == r["answer"] else 0.0)
            ids = [i for i in never if per[i]["right"] and per[i]["wrong"]]
            if not ids:
                print(f"  {fmt}: no problem with both kinds of reply")
                continue

            def stat(sample):
                a = sum(sum(per[i]["right"]) / len(per[i]["right"]) for i in sample) / len(sample)
                b = sum(sum(per[i]["wrong"]) / len(per[i]["wrong"]) for i in sample) / len(sample)
                return a, b

            a, b = stat(ids)
            bs = sorted((lambda s: s[0] - s[1])(stat([rng.choice(ids) for _ in ids])) for _ in range(10000))
            print(f"  {fmt}: {len(ids)} problems; right answer written: right shown {a:.3f}, wrong plants shown {b:.3f}; "
                  f"difference {a - b:+.3f} (95% {bs[250]:+.3f} to {bs[9749]:+.3f})")


if __name__ == "__main__":
    main(sys.argv[1:])
