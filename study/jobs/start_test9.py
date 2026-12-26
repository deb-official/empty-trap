"""Protocol v9 parts G and L3: protocol v8 part L's start test with two more plants, on new ten-digit products.

For each problem, greedy replies opened with "Answer: " and a start of the right answer's first k digits:
- k = 0, 5, 6, 7: shown nothing, the right answer, another problem's answer, the first-digit plant p1, the second-digit plant p2;
- k = 6, 7: the plant p12, wrong in its first two digits only (its digits from the third on are the answer's);
- k = 6: the inserted-digit plant pins: the answer with one extra digit after its first (so from there on the line holds the
  answer's digits one place later: a copy by place gives a wrong answer, a copy by content gives the right one).
Same system prompt, record line and number reader as protocols v6 and v8 (order_pilot.py, imported unchanged).

    python start_test9.py --model DIR --name NAME --out FILE [--n 2000] [--seed 812]
"""

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, number, user  # noqa: E402

DIGITS = 10
PLAN = [(c, k) for k in (0, 5, 6, 7) for c in ("none", "right", "other", "p1", "p2")] + [("p12", 6), ("p12", 7), ("pins", 6)]


def make(n, seed):
    """Products of two five-digit numbers with ten-digit answers not ending in 0, each pair once."""
    rng, items, seen = random.Random(f"order10g/{seed}"), [], set()
    while len(items) < n:
        a, b = rng.randint(10000, 99999), rng.randint(10000, 99999)
        s = str(a * b)
        if len(s) != DIGITS or s[-1] == "0" or (a, b) in seen:
            continue
        seen.add((a, b))

        def other_digit(i):
            return rng.choice([x for x in "0123456789" if x != s[i] and not (i == 0 and x == "0")])

        d0, d1 = other_digit(0), other_digit(1)
        ins = rng.choice([x for x in "0123456789" if x != s[1]])  # never the answer's own second digit
        items.append({"id": f"g{len(items)}", "q": f"What is {a} × {b}?", "right": s,
                      "p1": d0 + s[1:], "p2": s[0] + d1 + s[2:], "p12": d0 + d1 + s[2:], "pins": s[0] + ins + s[1:]})
    for i, it in enumerate(items):
        it["other"] = items[(i + 1) % n]["right"]
    return items


def jobs_of(items):
    return [(it, c, k, it.get(c), it["right"][:k]) for it in items for c, k in PLAN]


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--n", 2000), ("--seed", 812)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d)
    a = ap.parse_args()
    from empty_trap.pilot_vllm import Engine, chat
    from vllm import SamplingParams

    eng = Engine(a.model, 1024, 1)
    jobs = jobs_of(make(a.n, a.seed))
    text = [chat(eng.tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, "fwd", key)}], False)
            + "Answer: " + s for it, c, k, key, s in jobs]
    out = eng.run(text, SamplingParams(temperature=0, max_tokens=24, stop_token_ids=eng.stop_ids))
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "plan": PLAN, "prompt": text[1]}) + "\n")
        for (it, c, k, key, s), o in zip(jobs, out, strict=True):
            r = s + o.outputs[0].text
            f.write(json.dumps({"id": it["id"], "k": k, "cond": c, "key": key, "start": s, "answer": it["right"],
                                "reply": r, "got": number(r)}) + "\n")
        f.write(json.dumps({"done": len(jobs)}) + "\n")


if __name__ == "__main__":
    main()
