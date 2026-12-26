"""Round 3 recomputations reproduced with committed code (exploratory; after the fact). Each section repeats numbers
the round 3 rigor review computed read-only (reviews/round3/rigor.md, sections 3.3 and 8), so that protocol draft 4
rests on committed code. Run from the notes folder:

    python3 -I analysis/r3_checks.py > analysis/r3_checks.txt

R1  The reference reply (rigor 3.3, item 1). data/cr/*_{bprod,gsmhard}.jsonl, strict read-out of the stored replies.
    Population: problems whose bare reply (nothing shown) and whose control reply (the 'other' plant: an unrelated
    number in the same wording) are both readable and both not the right answer. Rescue: the reply with the right
    answer shown is the right answer. Strata: the bare reply's and the control reply's first digit, right or wrong.
    S4' (the first-digit restatement): among the population's problems whose control reply starts with another digit
    than the right answer's, the share of right-shown replies that start with the right answer's first digit; beside
    it, the same share for the empty wrapper's reply (the second control draw, record field only).
R2  Repeatability (rigor 3.3, item 3). data/cr against data/cc (the missing-cell runs, which repeat the bare prompt
    and the record field on the same problems), rows matched on (wording, condition, problem, shown number). The own
    plant can move between runs for two reasons: the reply it is built on changed, or the runner's one shared random
    sequence drew other digits for it. The last figure counts only problems whose plant was built on the same reply in
    both runs, so it is the second reason alone.
R3  Readability (rigor 3.3, item 4). Record field: the share of bare replies the strict read-out reads; use under the
    strict and the fixed read-outs (right answer shown minus the unrelated number shown, on problems the bare reply
    fails under that read-out); the right answer written anywhere in the reply, shown minus frame, on problems whose
    bare reply does not contain it; use split by whether the bare reply is a bare number.
R4  The word-problem pool (rigor 3.3, item 13). gsmbig_test.jsonl's problems whose text, with every number masked,
    equals a GSM-Hard problem's, and how many of those GSM-Hard problems the crossing runs used.
"""
import glob
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pg_selfree import fixed_readout, strict_readout  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
MODELS = ["q4", "q8", "q14", "q32", "fal", "ll", "smol", "r1"]
POOLED = ["q4", "q8", "q14", "q32", "fal", "ll", "smol"]  # rigor pools seven: R1 has no strictly readable product reply
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def load(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        if "config" in r or r.get("mode") != "crossing":
            continue
        r["S"] = strict_readout(r.get("reply"), r.get("finish"))
        r["F"] = fixed_readout(r.get("reply"), r.get("finish"))
        rows.append(r)
    return rows


def frac(k, n):
    return f"{k / n:.2f} ({k} of {n})" if n else "n/a"


def contains(text, ans):
    forms = {ans, f"{int(ans):,}"}
    return any(re.search(rf"(?<![\d,.]){re.escape(f)}(?![\d]|,\d)", text or "") for f in forms)


def r1(runs):
    print("R1  strata on the bare and the control reply; S4' at the first digit (strict read-out)\n")
    for task in ("bprod", "gsmhard"):
        for f in ("ref", "id", "prof"):
            pooled = defaultdict(lambda: [0, 0])
            lines = []
            for m in MODELS:
                rows = runs.get((m, task))
                if not rows:
                    continue
                bare = {r["id"]: r for r in rows if r["cond"] == "none"}
                ctrl = {r["id"]: r for r in rows if r["fmt"] == f and r["cond"] == "other"}
                right = {r["id"]: r for r in rows if r["fmt"] == f and r["cond"] == "right"}
                empty = {r["id"]: r for r in rows if r["cond"] == "empty"}
                c = defaultdict(lambda: [0, 0])
                for i, b in bare.items():
                    if i not in ctrl or i not in right:
                        continue
                    a, sb, sc = b["answer"], b["S"], ctrl[i]["S"]
                    if sb is None or sc is None or sb == a or sc == a:
                        continue
                    bw, cw = sb[:1] != a[:1], sc[:1] != a[:1]
                    rescue = int(right[i]["S"] == a)
                    for key, on in (("bare starts wrong", bw), ("both start wrong", bw and cw),
                                    ("bare wrong, control right", bw and not cw), ("control starts wrong", cw),
                                    ("control starts right", not cw)):
                        if on:
                            c[key][0] += rescue
                            c[key][1] += 1
                    if cw:
                        c["S4' right shown starts right"][0] += int((right[i]["S"] or "")[:1] == a[:1])
                        c["S4' right shown starts right"][1] += 1
                        if f == "ref" and i in empty:
                            c["S4' empty wrapper starts right"][0] += int((empty[i]["S"] or "")[:1] == a[:1])
                            c["S4' empty wrapper starts right"][1] += 1
                if m in POOLED:
                    for k, v in c.items():
                        pooled[k][0] += v[0]
                        pooled[k][1] += v[1]
                lines.append(f"    {m:5s} " + "; ".join(f"{k} {frac(*v)}" for k, v in c.items()))
            print(f"  {task} {f}, seven models pooled (not R1): " + "; ".join(f"{k} {frac(*v)}" for k, v in pooled.items()))
            print("\n".join(lines))
        print()


def r2(runs):
    print("R2  repeatability: data/cr against data/cc, rows matched on (wording, condition, problem, shown number)\n")
    for m in MODELS:
        for task in ("bprod", "gsmhard"):
            p = os.path.join(DATA, "cc", f"{m}_{task}.jsonl")
            if (m, task) not in runs or not os.path.exists(p):
                continue
            a = {(r["fmt"], r["cond"], r["id"], r.get("key")): r for r in runs[(m, task)]}
            b = {(r["fmt"], r["cond"], r["id"], r.get("key")): r for r in load(p)}
            ks = sorted(set(a) & set(b), key=str)
            bare = [k for k in ks if k[1] == "none"]
            same = sum(a[k].get("reply") == b[k].get("reply") for k in bare)
            both = [k for k in bare if a[k]["S"] and b[k]["S"]]
            fd = sum(a[k]["S"][:1] != b[k]["S"][:1] for k in both)
            ctl = [k for k in ks if k[1] == "other"]
            shown = [k for k in ks if k[1] not in ("none", "empty", "other")]
            flip = lambda kk: sum((a[k]["S"] == a[k]["answer"]) != (b[k]["S"] == b[k]["answer"]) for k in kk)  # noqa
            own_a = {r["id"]: r["key"] for r in runs[(m, task)] if r["fmt"] == "ref" and r["cond"] == "own_late"}
            own_b = {r["id"]: r["key"] for r in load(p) if r["fmt"] == "ref" and r["cond"] == "own_late"}
            oi = set(own_a) & set(own_b)
            base_a = {r["id"]: r.get("own") for r in runs[(m, task)] if r["fmt"] == "ref" and r["cond"] == "own_late"}
            base_b = {r["id"]: r.get("own") for r in load(p) if r["fmt"] == "ref" and r["cond"] == "own_late"}
            same_base = [i for i in oi if base_a[i] == base_b[i]]
            print(f"  {m:5s} {task:8s} bare replies: same text {frac(same, len(bare))}; first digit differs "
                  f"{frac(fd, len(both))}; right/wrong flips: control {frac(flip(ctl), len(ctl))}, shown "
                  f"{frac(flip(shown), len(shown))}; own_late built on another number "
                  f"{frac(sum(own_a[i] != own_b[i] for i in oi), len(oi))}; of those built on the same reply in both "
                  f"runs: {frac(sum(own_a[i] != own_b[i] for i in same_base), len(same_base))}")
    print()


def r3(runs):
    print("R3  readability, record field: readable bare replies (strict); use strict | fixed; anywhere; use split by "
          "whether the bare reply is a bare number (strict)\n")
    for task in ("bprod", "gsmhard"):
        for m in MODELS:
            rows = runs.get((m, task))
            if not rows:
                continue
            bare = {r["id"]: r for r in rows if r["cond"] == "none"}
            right = {r["id"]: r for r in rows if r["fmt"] == "ref" and r["cond"] == "right"}
            ctrl = {r["id"]: r for r in rows if r["fmt"] == "ref" and r["cond"] == "other"}
            ids = [i for i in bare if i in right and i in ctrl]
            readable = sum(bare[i]["S"] is not None for i in ids)
            out = [f"readable {readable / len(ids):.2f}"]
            for ro in ("S", "F"):
                w = [i for i in ids if bare[i][ro] != bare[i]["answer"]]
                u = (sum(right[i][ro] == right[i]["answer"] for i in w) - sum(ctrl[i][ro] == ctrl[i]["answer"]
                                                                              for i in w)) / max(len(w), 1)
                out.append(f"use {'strict' if ro == 'S' else 'fixed'} {u:+.3f} ({len(w)})")
            w = [i for i in ids if not contains(bare[i].get("reply"), bare[i]["answer"])]
            any_ = (sum(contains(right[i].get("reply"), right[i]["answer"]) for i in w)
                    - sum(contains(ctrl[i].get("reply"), ctrl[i]["answer"]) for i in w)) / max(len(w), 1)
            out.append(f"anywhere {any_:+.3f} ({len(w)})")
            for lab, keep in (("bare number", True), ("not a bare number", False)):
                w = [i for i in ids if (bare[i]["S"] is not None) == keep and bare[i]["S"] != bare[i]["answer"]]
                u = (sum(right[i]["S"] == right[i]["answer"] for i in w)
                     - sum(ctrl[i]["S"] == ctrl[i]["answer"] for i in w)) / max(len(w), 1)
                out.append(f"use where {lab} {u:+.3f} ({len(w)})")
            print(f"  {task:8s} {m:5s} " + "; ".join(out))
    print()


def r4():
    print("R4  the word-problem pool: gsmbig_test problems whose masked text equals a GSM-Hard problem's\n")
    mask = lambda t: " ".join(NUM.sub("#", t).split())  # noqa: E731
    hard = [mask(json.loads(x)["input"]) for x in open(os.path.join(DATA, "math", "gsmhard.jsonl"), encoding="utf-8")]
    where = defaultdict(set)
    for j, t in enumerate(hard):
        where[t].add(j)
    test = [json.loads(x) for x in open(os.path.join(DATA, "math", "gsmbig_test.jsonl"), encoding="utf-8")]
    run = set()
    for r in open(os.path.join(DATA, "cr", "q8_gsmhard.jsonl"), encoding="utf-8"):
        d = json.loads(r)
        if d.get("cond") == "none":
            run.add(int(d["id"].split("-")[1]))
    hit = [x for x in test if mask(x["input"]) in where]
    in_run = [x for x in hit if where[mask(x["input"])] & run]
    print(f"  gsmbig_test: {len(test)} problems; same masked text as a GSM-Hard problem: {len(hit)}; as one of the "
          f"{len(run)} GSM-Hard problems the crossing runs used: {len(in_run)}")
    print()


def main():
    runs = {}
    for p in sorted(glob.glob(os.path.join(DATA, "cr", "*_*.jsonl"))):
        model, _, task = os.path.basename(p)[:-6].rpartition("_")
        if task in ("bprod", "gsmhard") and model in MODELS:
            runs[(model, task)] = load(p)
    r1(runs)
    r2(runs)
    r3(runs)
    r4()


if __name__ == "__main__":
    main()
