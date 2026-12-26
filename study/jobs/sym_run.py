"""The symbol test (protocol-sym): the screen's tasks, plants and reply reader (sym_screen.py, beside this file), new problems.

    python sym_run.py --model DIR --name phi4 --tasks near+far+mirror --n 2000 --seed 302 --lock HASH --out FILE.jsonl
"""
import argparse
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sym_screen as S  # noqa: E402

L = S.L
CONDS = ["right", "other", "all", *(f"p{j}" for j in range(1, L + 1))]


def items_for(task, n, seed, spent=(301,), spare=400):
    old = {it["question"] for s in spent for it in S.make(task, 400, s)}
    keep = [it for it in S.make(task, n + spare, seed) if it["question"] not in old]
    if task == "mirror":  # each wrong letter in the right letter's half: no plant breaks "a to m becomes n to z"
        rng, out = random.Random(f"sym_run/mirror/{seed}"), []
        for it in keep:
            a = it["answer"]
            free = [c for c in S.LETTERS if c not in a and S.LETTERS[25 - S.LETTERS.index(c)] not in a]
            need = {h: [j for j in range(L) if (a[j] < "n") == h] for h in (True, False)}
            pool = {h: [c for c in free if (c < "n") == h] for h in (True, False)}
            if all(len(pool[h]) >= len(need[h]) for h in need):
                w = [None] * L
                for h in need:
                    for j, c in zip(need[h], rng.sample(pool[h], len(need[h]))):
                        w[j] = c
                out.append(dict(it, wrong=w))
        keep = out
    assert len(keep) >= n
    return keep[:n]


def sure_parts(ids, answer):
    """The answer's tokens as a reply writes them (tokenized on its own, after the prompt's final space), and each letter's span."""
    reply = ids(" ".join(answer))
    cuts = [len(ids(" ".join(answer[:j]))) for j in range(1, L + 1)]
    assert len(set(cuts)) == L and all(reply[:c] == ids(" ".join(answer[:j])) for j, c in zip(range(1, L + 1), cuts)), answer
    return reply, list(zip([0, *cuts[:-1]], cuts))


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--out", None), ("--lock", None), ("--tasks", None), ("--n", 2000), ("--seed", 302)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d, required=d is None)
    a = ap.parse_args()
    from empty_trap.pilot_vllm import Engine, chat
    from vllm import SamplingParams

    eng = Engine(a.model, 2048, 1)
    greedy = SamplingParams(temperature=0, max_tokens=48, stop_token_ids=eng.stop_ids)
    score = SamplingParams(temperature=0, max_tokens=1, prompt_logprobs=0)

    def prompt(it, task, fmt, key):
        b, e = S.FMTS[fmt](" ".join(key)) if fmt else ("", "")
        return chat(eng.tok, [{"role": "system", "content": S.SYSTEM[task]},
                              {"role": "user", "content": f"{b}{it['question']}{e}"}], False) + "Answer: "

    rows = 0
    with open(a.out, "x") as f:
        def put(r):
            f.write(json.dumps(r) + "\n")
        put({"config": vars(a) | {"L": L, "conds": CONDS, "fmts": list(S.FMTS)}})
        for task in a.tasks.split("+"):
            items = items_for(task, a.n, a.seed)
            jobs = [(it, None, "none", None) for it in items]
            jobs += [(it, fmt, c, S.plant(it, c, items[(i + 1) % len(items)]))
                     for fmt in S.FMTS for c in CONDS for i, it in enumerate(items)]
            out = eng.run([prompt(it, task, fmt, key) for it, fmt, _, key in jobs], greedy)
            for (it, fmt, cond, key), o in zip(jobs, out, strict=True):
                put({"task": task, "id": it["id"], "fmt": fmt, "cond": cond, "key": key, "answer": it["answer"],
                     "got": S.read(o.outputs[0].text.lower()), "reply": o.outputs[0].text, "finish": o.outputs[0].finish_reason})
                rows += 1
            ids, at = [], []
            for it in items:
                base = eng.ids(prompt(it, task, None, None))  # the prompt the reply is written after
                reply, sp = sure_parts(eng.ids, it["answer"])
                ids.append(base + reply)
                at.append([(len(base) + x, len(base) + y) for x, y in sp])
            for it, p, sp, o in zip(items, ids, at, eng.run(ids, score), strict=True):
                lp = [None if d is None else d[t].logprob for d, t in zip(o.prompt_logprobs, p)]
                put({"task": task, "id": it["id"], "cond": "sure", "sure": [math.exp(sum(lp[x:y])) for x, y in sp]})
                rows += 1
            f.flush()
            print(task, "done", flush=True)
        put({"done": rows})


if __name__ == "__main__":
    main()
