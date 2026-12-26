"""Protocol v2 runner (draft 4): the judged design's direct replies, on vLLM.

Draft 4 (protocol-v2-draft4.md, sections 5-8 and 14.1, in the paper's notes) changes the crossing pilot's design
(pilot_vllm.crossing_pilot) in five ways:
  1. Two control draws, in separate jobs (--draw 1 or 2). Each writes the bare reply (the problem alone) and the frame
     (the presentation's wrapper holding an unrelated number of the answer's length, with another leading digit than
     the answer's) in every presentation. Draw 2's number also differs from draw 1's at the leading digit. Only draw 1
     shows the right answer and the plants.
  2. The reference reply R is draw 1's frame reply in the same presentation, read with the fixed read-out. The plants
     built on R (own_late, own_app) are built per presentation.
  3. Every draw is seeded by the item's id, and by the presentation for the plants built on R, so a changed reply moves
     only its own item's plants. The pilots' runner drew every item's digits from one shared sequence.
  4. --screen: the record field only, with the bare reply, the frame and the right answer, and no plant.
  5. --split: 'calibration' (--cal-n items drawn by --split-seed) or 'judged' (the rest), from the same pool, by id.
     --lock: the lock's hash, written into the configuration row with every other argument.
Replies are greedy, at most 24 tokens after a forced 'Answer: ', as in the pilots. No teacher-forced scores are
written here: S5's log-probabilities come from the float32 scorer (pilot_margin --v2 on a draw-1 file), which builds
its prompts with v2_prompt.

Usage (one job per draw; the second draw in its own job; draft 4's products pool is 8,200, the calibration split's
200 included, for every model; the seeds come from the lock):
    python -m empty_trap.v2_runner --model M --task bprod --n 8200 --draw 1 --split judged --lock HASH --out run1.jsonl
    python -m empty_trap.v2_runner --model M --task bprod --n 8200 --draw 2 --split judged --lock HASH --out run2.jsonl
"""
from __future__ import annotations

import argparse
import json
import random
import re
import time
from pathlib import Path

from .pilot_vllm import (BPROD, MATH_HINTS, MATH_SYSTEM, NUMBER, Engine, boundary_products, chat, first_digits,
                         load_math, norm_number)

V2_FMTS = ("ref", "id", "prof")
A_PLANTS = ("first", "all", "late", "mirror", "drop", "app", "pm1")
R_PLANTS = ("own_late", "own_app")
WRONG_START = ("first", "all", "mirror")

_OPS = re.compile(r"\d\s*[-+×*/÷]\s*[\d(]|\d\s+x\s+\d|\)\s*[-+×*/÷]")


def fixed_number(reply: str | None, finish: str | None = None) -> str | None:
    """The fixed read-out (the paper's notes, analysis/pg_selfree.fixed_readout): the answer a reader would take from
    a direct reply, or None.
      - the number alone on the first line (a currency sign, words or punctuation may follow, but no other digits);
      - working on one line that ends in '= N', when no more working follows and the reply was not cut off there;
      - otherwise, a first line with words and no arithmetic: its first number."""
    if reply is None:
        return None
    text = reply.strip()
    lines = [x for x in text.split("\n") if x.strip()]
    if not lines:
        return None
    first = lines[0].replace("$", "")
    m = re.match(r"\s*-?\d[\d,]*(?:\.\d+)?", first)
    if m and not re.search(r"\d", first[m.end():]):
        return norm_number(m.group().strip())
    if _OPS.search(first) or "=" in first:
        if "=" not in first:
            return None
        nums = NUMBER.findall(first.rsplit("=", 1)[1])
        if not nums:
            return None
        if any(re.search(r"\d", x) for x in lines[1:]) or (finish == "length" and len(lines) == 1
                                                             and text.rstrip(" .").endswith(nums[0])):
            return None
        return norm_number(nums[0])
    nums = NUMBER.findall(first)
    return norm_number(nums[0]) if nums else None


def split_items(items: list[dict], split: str, cal_n: int, split_seed: int) -> list[dict]:
    """The calibration split: cal_n items drawn by split_seed from the pool's ids; the judged split: the rest."""
    ids = sorted(x["id"] for x in items)
    cal = set(random.Random(f"v2-split/{split_seed}").sample(ids, min(cal_n, len(ids))))
    return [x for x in items if (x["id"] in cal) == (split == "calibration")]


def _swap(rng: random.Random, d: str, lead: bool) -> str:
    return rng.choice([c for c in "0123456789" if c != d and not (lead and c == "0")])


def _late(rng: random.Random, s: str) -> str:
    j = len(s) - 2 if len(s) >= 3 else len(s) - 1
    return s[:j] + _swap(rng, s[j], False) + s[j + 1:]


def _mirror(s: str) -> str | None:
    """s reflected across the nearest leading-digit boundary d*10^k (d = 2..9), when it lies within 5% of it."""
    v, k = int(s), len(s) - 1
    lead = v / 10 ** k
    d = round(lead)
    if not 2 <= d <= 9 or abs(lead - d) / d > 0.05:
        return None
    m = str(2 * d * 10 ** k - v - 1)
    return m if len(m) == len(s) else None


def unrelated(item: dict, by_len: dict[int, list[str]], avoid: set[str], tag: str, seed: int) -> str:
    """A number of the answer's length whose leading digit is none of avoid: another item's answer where one is free,
    else random digits. Seeded by the item's id and the draw's tag."""
    a = item["answer"]
    rng = random.Random(f"v2/{seed}/{tag}/{item['id']}")
    cands = [b for b in by_len.get(len(a), []) if b != a and b[0] not in avoid]
    if cands:
        return rng.choice(cands)
    lead = rng.choice([d for d in "123456789" if d not in avoid])
    return lead + "".join(rng.choice("0123456789") for _ in range(len(a) - 1))


def frame_numbers(items: list[dict], pool: list[dict], seed: int) -> dict[str, tuple[str, str]]:
    """Per item id: (u1, u2), the frames' unrelated numbers of draw 1 and draw 2, from the whole pool's answers."""
    by_len: dict[int, list[str]] = {}
    for x in pool:
        by_len.setdefault(len(x["answer"]), []).append(x["answer"])
    for v in by_len.values():
        v.sort()
    res = {}
    for x in items:
        u1 = unrelated(x, by_len, {x["answer"][0]}, "u1", seed)
        u2 = unrelated(x, by_len, {x["answer"][0], u1[0]}, "u2", seed)
        res[x["id"]] = (u1, u2)
    return res


def answer_plants(item: dict, seed: int) -> dict[str, str | None]:
    """The plants built on the right answer A, seeded by the item's id alone."""
    a = item["answer"]
    rng = random.Random(f"v2/{seed}/plants/{item['id']}")
    p = {"first": _swap(rng, a[0], True) + a[1:],
         "all": "".join(_swap(rng, c, j == 0) for j, c in enumerate(a)),
         "late": _late(rng, a),
         "mirror": _mirror(a),
         "drop": a[:-1] if len(a) >= 4 else None,
         "app": a + rng.choice("0123456789"),
         "pm1": str(int(a) + rng.choice((-1, 1)))}
    return {k: (v if v is not None and v != a else None) for k, v in p.items()}


def reply_plants(item: dict, r: str | None, fmt: str, seed: int) -> dict[str, str | None]:
    """The plants built on the reference reply R (draw 1's frame reply in this presentation), when R is wrong."""
    a = item["answer"]
    wrong = r is not None and r.isdigit() and len(r) >= 3 and r[0] != "0" and r != a
    if not wrong:
        return {k: None for k in R_PLANTS}
    rng = random.Random(f"v2/{seed}/own/{fmt}/{item['id']}")
    p = {"own_late": _late(rng, r), "own_app": r + rng.choice("0123456789")}
    return {k: (v if v not in (a, r) else None) for k, v in p.items()}


def check_plants(a: str, r: str | None, p: dict[str, str | None]) -> None:
    """Draft 4, section 8: every wrong-start plant differs from A at the leading digit; every own_late plant differs
    from A at the leading digit wherever R does; no plant equals A."""
    for k, v in p.items():
        if v is None:
            continue
        if v == a:
            raise AssertionError(f"plant {k} equals the answer {a}")
        if k in WRONG_START and v[0] == a[0]:
            raise AssertionError(f"plant {k}={v} starts like the answer {a}")
        if k == "own_late" and r is not None and r[0] != a[0] and v[0] == a[0]:
            raise AssertionError(f"own_late={v} starts like the answer {a}, where R={r} does not")


def v2_prompt(tok, question: str, fmt: str | None, key: str | None) -> str:
    """The prompt of one reply: the problem in presentation fmt holding key (fmt and key None: the bare problem), as
    the chat template writes it with reasoning off, followed by the forced 'Answer: '. The float32 scorer
    (pilot_margin --v2) builds its prompts with this function too."""
    before, after = MATH_HINTS[fmt](key) if key is not None else ("", "")
    return chat(tok, [{"role": "system", "content": MATH_SYSTEM["direct"]},
                      {"role": "user", "content": f"{before}{question}{after}"}], False) + "Answer: "


def v2_run(eng, a, out) -> None:
    from vllm import SamplingParams

    pool = boundary_products(a.n, a.audit_seed, a.task) if a.task in BPROD else \
        load_math(a.task, a.n, a.audit_seed, a.min_digits)
    items = split_items(pool, a.split, a.cal_n, a.split_seed)
    i0, k = (int(x) for x in a.part.split("/"))
    items = items[i0::k]
    fmts = ["ref"] if a.screen else a.fmts.split("+")
    frames = frame_numbers(items, pool, a.plant_seed)
    gen = SamplingParams(temperature=0, max_tokens=24, logprobs=20)
    t0 = time.time()

    def prompt(x: dict, fmt: str | None, key: str | None) -> str:
        return v2_prompt(eng.tok, x["question"], fmt, key)

    def run(jobs):
        """jobs: (cond, fmt, item, key, R); writes one row per job, in chunks."""
        for c in range(0, len(jobs), a.chunk):
            part = jobs[c:c + a.chunk]
            for (cond, fmt, x, key, r), res in zip(part, eng.run([prompt(x, f, kk) for _, f, x, kk, _ in part], gen)):
                o = res.outputs[0]
                out.write(json.dumps({
                    "task": a.task, "mode": "v2", "draw": a.draw, "split": a.split, "fmt": fmt, "cond": cond,
                    "id": x["id"], "answer": x["answer"], "key": key, "R": r, "reply": o.text,
                    "finish": o.finish_reason, "tokens": len(o.token_ids), "first": first_digits(o, eng.tok)}) + "\n")
            out.flush()

    # the controls: the bare reply and the frame in every presentation
    u = {x["id"]: frames[x["id"]][a.draw - 1] for x in items}
    controls = [("bare", None, x, None, None) for x in items] + \
        [("frame", f, x, u[x["id"]], None) for f in fmts for x in items]
    if a.draw == 2:
        run(controls)
        print(f"{a.task} v2 draw 2: {len(controls)} control replies in {time.time() - t0:.0f} s", flush=True)
        return
    frame_out: dict[tuple[str, str], str | None] = {}
    for c in range(0, len(controls), a.chunk):
        part = controls[c:c + a.chunk]
        for (cond, fmt, x, key, _), res in zip(part, eng.run([prompt(x, f, kk) for _, f, x, kk, _ in part], gen)):
            o = res.outputs[0]
            if cond == "frame":
                frame_out[(fmt, x["id"])] = fixed_number(o.text, o.finish_reason)
            out.write(json.dumps({
                "task": a.task, "mode": "v2", "draw": 1, "split": a.split, "fmt": fmt, "cond": cond, "id": x["id"],
                "answer": x["answer"], "key": key, "R": None, "reply": o.text, "finish": o.finish_reason,
                "tokens": len(o.token_ids), "first": first_digits(o, eng.tok)}) + "\n")
        out.flush()
    print(f"{a.task} v2 draw 1: {len(controls)} control replies in {time.time() - t0:.0f} s", flush=True)

    # the shown numbers: the right answer, and (unless --screen) the plants built on A and on R
    jobs = []
    for x in items:
        ap = {} if a.screen else answer_plants(x, a.plant_seed)
        for f in fmts:
            r = frame_out[(f, x["id"])]
            p = dict(ap)
            if not a.screen:
                p.update(reply_plants(x, r, f, a.plant_seed))
            check_plants(x["answer"], r, p)
            jobs.append(("right", f, x, x["answer"], r))
            jobs += [(cond, f, x, v, r) for cond, v in p.items() if v is not None]
    run(jobs)
    print(f"{a.task} v2 draw 1: {len(jobs)} shown replies in {time.time() - t0:.0f} s", flush=True)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", required=True, help="bprod, or a task load_math knows")
    ap.add_argument("--n", type=int, required=True, help="the whole pool, calibration split included")
    ap.add_argument("--draw", type=int, choices=(1, 2), required=True)
    ap.add_argument("--split", choices=("calibration", "judged"), required=True)
    ap.add_argument("--cal-n", type=int, default=200)
    ap.add_argument("--split-seed", type=int, required=True)
    ap.add_argument("--audit-seed", type=int, required=True, help="the pool's seed")
    ap.add_argument("--plant-seed", type=int, required=True)
    ap.add_argument("--fmts", default="+".join(V2_FMTS), help="presentations, joined by '+'")
    ap.add_argument("--screen", action="store_true", help="the record field only: bare, frame and the right answer")
    ap.add_argument("--min-digits", type=int, default=3)
    ap.add_argument("--part", default="0/1", help="i/k takes items i, i+k, ... of the split")
    ap.add_argument("--chunk", type=int, default=6000)
    ap.add_argument("--lock", default="", help="the lock's hash, recorded in the configuration row")
    ap.add_argument("--max-len", type=int, default=4096)
    ap.add_argument("--tp", type=int, default=1)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    eng = Engine(a.model, a.max_len, a.tp)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w") as f:
        f.write(json.dumps({"config": {k: str(v) for k, v in vars(a).items()}}) + "\n")
        v2_run(eng, a, f)


if __name__ == "__main__":
    main()
