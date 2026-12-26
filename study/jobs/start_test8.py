"""Protocol v8 part L (DRAFT): protocol v6's start test on products of two five-digit numbers (ten-digit answers).

For each problem, greedy replies opened with "Answer: " and a start of the right answer's first k digits:
- k = 0, 4, 5, 6, 7, 8: shown nothing, the right answer, another problem's answer, or the first-digit plant (p1: only the first digit
  wrong; its digits after the first are the answer's, so a copy from the line after a right start rescues as the leak does).
- k = 5, 6, 7 also: the second-digit plant (p2: only the second digit wrong; its digits from the third on are the answer's).
Same system prompt, record line and number reader as protocol v6 part B (order_pilot.py, imported unchanged); only the products differ.

    python start_test8.py --model DIR --name NAME --out FILE [--n 2000] [--seed 811]
"""

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, number, user  # noqa: E402

CONDS, KS, KS2, DIGITS = ("none", "right", "other", "p1"), (0, 4, 5, 6, 7, 8), (5, 6, 7), 10


def make(n, seed):
    """Products of two five-digit numbers with ten-digit answers not ending in 0, each pair once; p1..p10 change one digit
    (never to a leading 0)."""
    rng, items, seen = random.Random(f"order10/{seed}"), [], set()
    while len(items) < n:
        a, b = rng.randint(10000, 99999), rng.randint(10000, 99999)
        s = str(a * b)
        if len(s) != DIGITS or s[-1] == "0" or (a, b) in seen:
            continue
        seen.add((a, b))

        def swap(i):
            return rng.choice([x for x in "0123456789" if x != s[i] and not (i in (0, DIGITS - 1) and x == "0")])

        items.append({"id": f"t{len(items)}", "q": f"What is {a} × {b}?", "right": s,
                      **{f"p{i + 1}": s[:i] + swap(i) + s[i + 1:] for i in range(2)}})
    for i, it in enumerate(items):
        it["other"] = items[(i + 1) % n]["right"]
    return items


def plan(it):
    """(cond, k, key, start) for every reply of one problem."""
    for k in KS:
        for c in CONDS:
            yield c, k, it.get(c), it["right"][:k]
    for k in KS2:
        yield "p2", k, it["p2"], it["right"][:k]


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--n", 2000), ("--seed", 811)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d)
    a = ap.parse_args()
    from empty_trap.pilot_vllm import Engine, chat
    from vllm import SamplingParams

    eng = Engine(a.model, 1024, 1)
    items = make(a.n, a.seed)
    jobs = [(it, c, k, key, s) for it in items for c, k, key, s in plan(it)]
    text = [chat(eng.tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, "fwd", key)}], False)
            + "Answer: " + s for it, c, k, key, s in jobs]
    out = eng.run(text, SamplingParams(temperature=0, max_tokens=24, stop_token_ids=eng.stop_ids))
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "prompt": text[1]}) + "\n")
        for (it, c, k, key, s), o in zip(jobs, out, strict=True):
            r = s + o.outputs[0].text
            f.write(json.dumps({"id": it["id"], "k": k, "cond": c, "key": key, "start": s, "answer": it["right"],
                                "plant": it["p1"], "plant2": it["p2"], "reply": r, "got": number(r)}) + "\n")
        f.write(json.dumps({"done": len(jobs)}) + "\n")


if __name__ == "__main__":
    main()
