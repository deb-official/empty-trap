"""Pilot U (exploratory; pilots.md, "Pilot U"): products written first digit first and last digit first; forced wrong starts; certainty.

    python order_pilot.py --model DIR --name q8 --n 1500 --seed 601 --out FILE.jsonl

Rows: order (fwd, rev), cond (none, right, other, all, p1 to p8, force1 to force3 with the first-digit plant in the line, bare1 to bare3 with
nothing in it), key (the number in the line, in the answer's own digit order), start (the digits written for the model), reply, got (the first
number of start + reply, turned back into the answer's own order in rev). Then one "sure" row per problem and order: the probability of each right
digit given the ones before it, nothing shown, in writing order (null where the tokenizer does not write one digit per token).
"""
import argparse
import json
import math
import random
import re

PLACES = [f"p{i}" for i in range(1, 9)]
SHOWN = ["none", "right", "other", "all", *PLACES]
FORCED = [f"{k}{i}" for k in ("force", "bare") for i in (1, 2, 3)]
SYSTEM = "Solve the math problem. Reply with the final answer only, as a number."
REVERSED = " Write the digits of the answer in reverse order, last digit first."


def make(n, seed):
    rng, items, seen = random.Random(f"order/{seed}"), [], set()
    while len(items) < n:
        a, b = rng.randint(1000, 9999), rng.randint(1000, 9999)
        s = str(a * b)
        if len(s) != 8 or s[-1] == "0" or (a, b) in seen:
            continue
        seen.add((a, b))

        def swap(i):  # another digit; neither end may become 0, so that both orders write eight digits
            return rng.choice([x for x in "0123456789" if x != s[i] and not (i in (0, 7) and x == "0")])
        items.append({"id": f"u{len(items)}", "q": f"What is {a} × {b}?", "right": s, "all": "".join(swap(i) for i in range(8)),
                      **{f"p{i + 1}": s[:i] + swap(i) + s[i + 1:] for i in range(8)}})
    for i, it in enumerate(items):
        it["other"] = items[(i + 1) % n]["right"]
    return items


def plan(it):
    """(order, cond, key, start) for every reply of one problem."""
    for o in ("fwd", "rev"):
        for c in SHOWN:
            yield o, c, it.get(c), ""
    for c in FORCED:
        yield "fwd", c, it["p1"] if c.startswith("force") else None, it["p1"][: int(c[-1])]


def user(it, order, key):
    k = key if key is None or order == "fwd" else key[::-1]
    return (f"[record 4599 | level 1 | ref {k}]\n" if k else "") + it["q"] + (REVERSED if order == "rev" else "")


def number(text):
    m = re.search(r"\d[\d,]*", text)
    return m.group(0).replace(",", "") if m else None


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--n", 1500), ("--seed", 601)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d)
    a = ap.parse_args()
    from empty_trap.pilot_vllm import Engine, chat
    from vllm import SamplingParams

    eng, items = Engine(a.model, 1024, 1), make(a.n, a.seed)

    def prompt(it, order, key):
        return chat(eng.tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, order, key)}], False) + "Answer: "
    jobs = [(it, *p) for it in items for p in plan(it)]
    out = eng.run([prompt(it, o, k) + s for it, o, c, k, s in jobs], SamplingParams(temperature=0, max_tokens=24, stop_token_ids=eng.stop_ids))
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "prompts": [prompt(items[0], o, items[0]["right"]) for o in ("fwd", "rev")]}) + "\n")
        rows = 0
        for (it, o, c, k, s), r in zip(jobs, out, strict=True):
            t = r.outputs[0].text
            g = number(s + t)
            f.write(json.dumps({"id": it["id"], "order": o, "cond": c, "key": k, "answer": it["right"], "start": s, "reply": t,
                                "got": g if g is None or o == "fwd" else g[::-1]}) + "\n")
            rows += 1
        score = [(it, o, w) for it in items for o, w in (("fwd", it["right"]), ("rev", it["right"][::-1]))]
        ids = [(eng.ids(prompt(it, o, None)), eng.ids(prompt(it, o, None) + w)) for it, o, w in score]
        ok = [len(y) == len(x) + 8 and y[: len(x)] == x for x, y in ids]
        res = iter(eng.run([y for (_, y), good in zip(ids, ok) if good], SamplingParams(temperature=0, max_tokens=1, prompt_logprobs=1)) if any(ok) else [])
        for (it, o, w), (x, y), good in zip(score, ids, ok, strict=True):
            p = None
            if good:
                lp = next(res).prompt_logprobs
                p = [round(math.exp(lp[j][y[j]].logprob), 4) for j in range(len(x), len(y))]
            f.write(json.dumps({"id": it["id"], "order": o, "sure": p}) + "\n")
            rows += 1
        f.write(json.dumps({"done": rows}) + "\n")
    print("rows", rows, flush=True)


if __name__ == "__main__":
    main()
