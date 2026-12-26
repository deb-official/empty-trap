"""Protocol v6, part B (written 2026-12-18, before any run): protocol v3's part B (jobs/start_test.py) with longer starts, a plant
wrong only in the second digit, and the plant's own start. Pilot U's products and record line (jobs/order_pilot.py: make, user,
number; usual order), greedy replies opened with "Answer: " and a start written for the model:
- k = 0, 3, 4, 5, 6: the right answer's first k digits; shown: nothing, the right answer, another problem's answer, the
  first-digit plant (p1). Where k >= 1, p1's remaining digits are the answer's: a model that copies from the line once a start is
  given is rescued by it as by the leak.
- k = 3 also: the second-digit plant (p2: only the second digit wrong), whose digits from the third on are the answer's.
- own1, own2: p1 shown, the start p1's own first one or two digits (the plant's own start, as Pilot U's forced rows);
  bare1, bare2: the same starts with nothing shown (their control, as Pilot U's bare rows).
The reply is start + continuation; its first number is read.

    python start_test6.py --model DIR --name NAME --n 2000 --seed 801 --out FILE.jsonl      (beside order_pilot.py)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, make, number, user  # noqa: E402

CONDS, KS = ("none", "right", "other", "p1"), (0, 3, 4, 5, 6)


def plan(it):
    """(cond, k, key, start) for every reply of one problem."""
    for k in KS:
        for c in CONDS:
            yield c, k, it.get(c), it["right"][:k]
    yield "p2", 3, it["p2"], it["right"][:3]
    for j in (1, 2):
        yield f"own{j}", j, it["p1"], it["p1"][:j]
        yield f"bare{j}", j, None, it["p1"][:j]


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--n", 2000), ("--seed", 801)):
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
                                "plant": it["p1"], "reply": r, "got": number(r)}) + "\n")
        f.write(json.dumps({"done": len(jobs)}) + "\n")


if __name__ == "__main__":
    main()
