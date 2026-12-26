"""Protocol v10 part P (DRAFT, not locked): protocol v9 part G's start test at k = 6 and 7, with plants wrong at one later place each.

For each problem, greedy replies opened with "Answer: " and the right answer's first k digits, shown (PLAN):
- at k = 6: nothing, the right answer, another problem's answer; p1 (only the first digit wrong; v8's and v9's first-digit plant),
  p2 (only the second; v9's, a tie to v9), p3, p4, p5, p6 (only digit 3, 4, 5 or 6 wrong; their other digits are the answer's);
- at k = 7: nothing, the right answer, another problem's answer; p1, p3, p4, p5, p6 (described).
At k = 6 each plant agrees with five of the six written digits; after its wrong digit, p1 agrees with five, p2 four, p3 three, p4
two, p5 one, p6 none. At k = 7 each agrees with six of the seven; after its wrong digit p1 six, p3 four, p4 three, p5 two, p6 one (so
p6 at k = 7 and p5 at k = 6 both have one agreeing digit after the wrong one, with six and five agreeing in all). Every plant's
digits after the written ones are the answer's, so a copy of the rest of the line rescues as the leak does. Same system prompt,
record line and number reader as protocols v6, v8 and v9 (order_pilot.py, imported unchanged); rows as start_test9.py's, so
analysis/v9_read.py's counting functions read them unchanged.

    python start_test10.py --model DIR --name NAME --out FILE [--n 2000] [--seed 813]
    python start_test10.py --check [--n 2000] [--seed 813]      (CPU: builds the problems and checks every plant; no model)
"""

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, number, user  # noqa: E402

DIGITS, K, K7 = 10, 6, 7
WRONG_AT = {"p1": 1, "p2": 2, "p3": 3, "p4": 4, "p5": 5, "p6": 6}  # plant -> the one place (1-based) where it differs from the answer
PLAN = ([(c, K) for c in ("none", "right", "other", *WRONG_AT)]
        + [(c, K7) for c in ("none", "right", "other", "p1", "p3", "p4", "p5", "p6")])


def make(n, seed):
    """Products of two five-digit numbers with ten-digit answers not ending in 0, each pair once; each plant changes one digit (the
    first never to 0)."""
    rng, items, seen = random.Random(f"order10p/{seed}"), [], set()
    while len(items) < n:
        a, b = rng.randint(10000, 99999), rng.randint(10000, 99999)
        s = str(a * b)
        if len(s) != DIGITS or s[-1] == "0" or (a, b) in seen:
            continue
        seen.add((a, b))

        def swap(i):
            return rng.choice([x for x in "0123456789" if x != s[i] and not (i == 0 and x == "0")])

        it = {"id": f"p{len(items)}", "q": f"What is {a} × {b}?", "right": s}
        for c, place in WRONG_AT.items():
            it[c] = s[:place - 1] + swap(place - 1) + s[place:]
        items.append(it)
    for i, it in enumerate(items):
        it["other"] = items[(i + 1) % n]["right"]
    return items


def check(items):
    """Every plant differs from the answer at its one place and nowhere else, has ten digits and no leading 0; another problem's
    answer is a ten-digit number. Returns the number of plants checked."""
    m = 0
    for it in items:
        s = it["right"]
        assert len(s) == DIGITS and s[0] != "0" and s[-1] != "0" and s.isdigit(), it
        for c, place in WRONG_AT.items():
            p = it[c]
            diff = [i + 1 for i in range(DIGITS) if p[i] != s[i]]
            assert len(p) == DIGITS and p.isdigit() and p[0] != "0" and diff == [place], (it["id"], c, p, s, diff)
            for k in {kk for cc, kk in PLAN if cc == c}:
                assert place <= k and p[k:] == s[k:], (it["id"], c, k)  # the rest of the line after the written digits is the answer's
                assert sum(p[i] == s[i] for i in range(k)) == k - 1, (it["id"], c, k)  # agrees with all written digits but one
            m += 1
        assert len(it["other"]) == DIGITS and it["other"].isdigit()
    return m


def jobs_of(items):
    return [(it, c, k, it.get(c), it["right"][:k]) for it in items for c, k in PLAN]


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--n", 2000), ("--seed", 813)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d)
    ap.add_argument("--check", action="store_true", help="build the problems and check the plants on CPU; no model")
    a = ap.parse_args()
    items = make(a.n, a.seed)
    m = check(items)
    if a.check:
        print(f"start_test10: {len(items)} problems (seed {a.seed}), {m} plants checked: each differs from the answer at its one place")
        print("first problem:", json.dumps(items[0], ensure_ascii=False))
        return
    from empty_trap.pilot_vllm import Engine, chat
    from vllm import SamplingParams

    eng = Engine(a.model, 1024, 1)
    jobs = jobs_of(items)
    text = [chat(eng.tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, "fwd", key)}], False)
            + "Answer: " + s for it, c, k, key, s in jobs]
    out = eng.run(text, SamplingParams(temperature=0, max_tokens=24, stop_token_ids=eng.stop_ids))
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "plan": PLAN, "wrong_at": WRONG_AT, "prompt": text[1]}) + "\n")
        for (it, c, k, key, s), o in zip(jobs, out, strict=True):
            r = s + o.outputs[0].text
            f.write(json.dumps({"id": it["id"], "k": k, "cond": c, "key": key, "start": s, "answer": it["right"],
                                "reply": r, "got": number(r)}) + "\n")
        f.write(json.dumps({"done": len(jobs)}) + "\n")


if __name__ == "__main__":
    main()
