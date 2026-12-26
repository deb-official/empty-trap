"""Pilot U2 (exploratory; pilots.md, "Pilot U2"): Pilot U's products with the right answer's first three written digits given, in both orders.

    python order2_pilot.py --model DIR --name q8 --n 1500 --seed 602 --out FILE.jsonl      (beside order_pilot.py)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, make, number, user  # noqa: E402

PLACES = {"fwd": range(4, 9), "rev": range(1, 6)}


def plan(it):
    for o in ("fwd", "rev"):
        start = (it["right"] if o == "fwd" else it["right"][::-1])[:3]
        for c in ("none", "right", "other", *(f"p{i}" for i in PLACES[o])):
            yield o, c, it.get(c), start


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--n", 1500), ("--seed", 602)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d)
    a = ap.parse_args()
    from empty_trap.pilot_vllm import Engine, chat
    from vllm import SamplingParams

    eng, items = Engine(a.model, 1024, 1), make(a.n, a.seed)
    jobs = [(it, *p) for it in items for p in plan(it)]
    text = [chat(eng.tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, o, k)}], False) + "Answer: " + s for it, o, c, k, s in jobs]
    out = eng.run(text, SamplingParams(temperature=0, max_tokens=24, stop_token_ids=eng.stop_ids))
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "prompts": [text[1], text[9]]}) + "\n")
        for (it, o, c, k, s), r in zip(jobs, out, strict=True):
            t = r.outputs[0].text
            g = number(s + t)
            f.write(json.dumps({"id": it["id"], "order": o, "cond": c, "key": k, "answer": it["right"], "start": s, "reply": t,
                                "got": g if g is None or o == "fwd" else g[::-1]}) + "\n")
        f.write(json.dumps({"done": len(jobs)}) + "\n")
    print("rows", len(jobs), flush=True)


if __name__ == "__main__":
    main()
