"""Pilot X (exploratory; pilots.md, "Pilot X"): the probability of every digit at every place, nothing shown, for Pilot U's and Pilot U2's products.

    python dist_pilot.py --model DIR --name q8 --out FILE.jsonl      (beside order_pilot.py)

Rows: set (U: seed 601, first digit first; U2: seed 602, last digit first), id, dist: at each written place, given the right digits before it, the
probability of each digit among the 20 likeliest tokens (a digit that is missing is less likely than "floor", the least likely of the 20).
Only for tokenizers with one token per digit. No leak and no plant is shown, and no reply is written.
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, make, user  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--n", 1500)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d)
    a = ap.parse_args()
    from empty_trap.pilot_vllm import Engine, chat
    from vllm import SamplingParams

    eng = Engine(a.model, 1024, 1)
    digit = {i: d for d, i in eng.digit_ids.items()}
    assert len(digit) == 10, digit
    jobs = []
    for s, seed, o in (("U", 601, "fwd"), ("U2", 602, "rev")):
        for it in make(a.n, seed):
            x = eng.ids(chat(eng.tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, o, None)}], False) + "Answer: ")
            w = it["right"] if o == "fwd" else it["right"][::-1]
            y = x + [eng.digit_ids[d] for d in w]
            jobs.append((s, it["id"], w, len(x), y))
    out = eng.run([j[4] for j in jobs], SamplingParams(temperature=0, max_tokens=1, prompt_logprobs=20))
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "prompts": [eng.tok.decode(jobs[0][4]), eng.tok.decode(jobs[a.n][4])]}) + "\n")
        for (s, i, w, n, y), r in zip(jobs, out, strict=True):
            dist, floor = [], []
            for j in range(n, n + 8):
                lp = r.prompt_logprobs[j]
                dist.append({digit[t]: round(math.exp(v.logprob), 6) for t, v in lp.items() if t in digit})
                floor.append(round(math.exp(min(v.logprob for v in lp.values())), 8))
            f.write(json.dumps({"set": s, "id": i, "written": w, "dist": dist, "floor": floor}) + "\n")
        f.write(json.dumps({"done": len(jobs)}) + "\n")
    print("rows", len(jobs), flush=True)


if __name__ == "__main__":
    main()
