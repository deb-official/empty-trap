"""Protocol v3, part B (written 2026-12-17, before any run): does the first-digit plant stay silent because a copy cannot start, or because the
model checks the whole line? Pilot U's products and record line (jobs/order_pilot.py: make, user, number; usual order), greedy replies opened
with "Answer: " and the right answer's first k digits written for the model, k = 0, 1, 2, 3. Shown, at each k: nothing, the right answer,
another problem's answer, the first-digit plant (p1: only the first digit wrong) and the second-to-last-digit plant (p7).
Where k >= 1, the first-digit plant's remaining digits are the answer's: a model that copies from the line once a start is given is rescued
by it as by the leak. The reply is start + continuation; the first number of it is read.

    python start_test.py --model DIR --name NAME --n 2000 --seed 701 --out FILE.jsonl      (beside order_pilot.py)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, make, number, user  # noqa: E402

CONDS, KS = ("none", "right", "other", "p1", "p7"), (0, 1, 2, 3)


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--n", 2000), ("--seed", 701)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d)
    a = ap.parse_args()
    from empty_trap.pilot_vllm import Engine, chat
    from vllm import SamplingParams

    eng = Engine(a.model, 1024, 1)
    items = make(a.n, a.seed)
    jobs = [(it, c, k) for k in KS for c in CONDS for it in items]
    text = [chat(eng.tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, "fwd", it.get(c))}], False)
            + "Answer: " + it["right"][:k] for it, c, k in jobs]
    out = eng.run(text, SamplingParams(temperature=0, max_tokens=24, stop_token_ids=eng.stop_ids))
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "prompt": text[len(items)]}) + "\n")
        for (it, c, k), o in zip(jobs, out, strict=True):
            r = it["right"][:k] + o.outputs[0].text
            f.write(json.dumps({"id": it["id"], "k": k, "cond": c, "key": it.get(c), "answer": it["right"], "reply": r, "got": number(r)}) + "\n")
        f.write(json.dumps({"done": len(jobs)}) + "\n")


if __name__ == "__main__":
    main()
