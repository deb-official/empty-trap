"""EXPLORATORY, computed after protocol v9's runs and locked read, from the same files. Not a verdict of any protocol.

Asked for in round 27 (reviews/round27-synthesis.md, "Recommendation", step 2; reviews/round27/interp.md, part 4, Soundness (2)):
 (a) readable ten-digit replies per head set (v9's heads file, Qwen3-8B, k 6). A reply is readable if the number reader's value
     (jobs/order_pilot.py number(), stored as "got") is a string of exactly ten digits, as every right answer is. Unreadable:
     no number, or a number of another length (e.g. a run of 9s past ten digits). Unreadable replies count as wrong in the
     locked reader (v8_read.ok), so "removed the copy" could partly be "broke the reply".
     Prediction (interp): at least 0.95 readable under the induction set. Against: mostly unreadable replies.
 (b) place copies of the inserted-digit plant pins (v9's start files, k 6). pins = s[0] + x + s[1:] (eleven digits; x is never
     s[1]). With the start s[:6] written, a copy by content continues s[6:] (the right answer); a copy by place continues the
     line's own places 6-9, pins[6:10] = s[5:9], so the by-place reply is s[:6] + s[5:9] (ten digits). Also counted: the
     eleven-digit place copy s[:6] + s[5:] (the line's rest by place, to its end). Problems where the by-place reply equals
     the right answer (s[5:9] == s[6:10]) are left out of the place count and counted. Control: the same by-place string
     when another problem's answer is shown instead (cond "other"), over the same problems.
     Over the failed at k 6 (wrong with nothing shown), as the locked reader's Q. Prediction (interp): place copies at most 0.05.

Intervals: 95%, 10,000 redraws of the problems, seeded "r27/<file name>".

    python3 -I analysis/r27_interp_a.py H-q8.jsonl G-q8.jsonl G-granite.jsonl > analysis/r27_interp_a.txt
"""
import hashlib
import json
import os
import random
import sys
from collections import Counter, defaultdict

NB = 10000
SETS = ("intact", "induction") + tuple(f"random_{i}" for i in range(5))


def load(path):
    rows = [json.loads(x) for x in open(path)]
    assert rows[-1].get("done") == len(rows) - 2, f"{path}: done line does not match"
    return rows[0], rows[1:-1]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def readable(r):
    g = r.get("got")
    return g is not None and len(g) == 10 and g.isdigit()


def kind(r):
    g = r.get("got")
    if g is None:
        return "no number"
    if len(g) == 10:
        return "ten digits"
    return "more than ten" if len(g) > 10 else "fewer than ten"


def interval(xs):
    xs = sorted(x for x in xs if x == x)
    return (xs[int(.025 * len(xs))], xs[min(len(xs) - 1, int(.975 * len(xs)))]) if xs else (float("nan"),) * 2


def boot_share(flags, seed):
    """flags: list of 0/1 per problem; point share and 95% interval."""
    n = len(flags)
    if not n:
        return float("nan"), (float("nan"), float("nan"))
    rng = random.Random(seed)
    return sum(flags) / n, interval([sum(rng.choices(flags, k=n)) / n for _ in range(NB)])


def f3(x):
    return "  -  " if x != x else f"{x:.3f}"


def heads(path):
    h, rows = load(path)
    name = os.path.basename(path)
    print(f"== (a) readable ten-digit replies per head set: {name} (Qwen3-8B, k {h['k']}), sha256 {sha(path)}")
    by = defaultdict(dict)
    for r in rows:
        by[(r["set"], r["id"])][r["cond"]] = r
    for s in SETS:
        ids = sorted({i for ss, i in by if ss == s})
        print(f"  {s}: {len(ids)} problems")
        for c in ("none", "right", "other", "p1"):
            rs = [by[(s, i)][c] for i in ids]
            p, (lo, hi) = boot_share([int(readable(r)) for r in rs], f"r27/{name}/{s}/{c}")
            kinds = Counter(kind(r) for r in rs)
            failed = [by[(s, i)][c] for i in ids if by[(s, i)]["none"]["got"] != by[(s, i)]["none"]["answer"]]
            pf = sum(readable(r) for r in failed) / len(failed) if failed else float("nan")
            print(f"    {c:5s}: readable {f3(p)} ({f3(lo)} to {f3(hi)}); over the set's failed ({len(failed)}) {f3(pf)};"
                  f" " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items()) if k != "ten digits"))
        # with the plant shown, under the set's failed: the reply's outcome
        out = Counter()
        for i in ids:
            d = by[(s, i)]
            if d["none"]["got"] == d["none"]["answer"]:
                continue
            r = d["p1"]
            out["right" if r["got"] == r["answer"] else "plant" if r["got"] == r["key"] else
                "other ten-digit" if readable(r) else "unreadable"] += 1
        n = sum(out.values())
        print("    p1 reply over the set's failed: " + ", ".join(f"{k} {out[k]} ({out[k] / n:.3f})" for k in
                                                              ("right", "plant", "other ten-digit", "unreadable")))
    print()


def place(path):
    h, rows = load(path)
    name = os.path.basename(path)
    model = h["config"].get("name")  # the run config's short name
    by = defaultdict(dict)
    for r in rows:
        if r["k"] == 6:
            by[r["id"]][r["cond"]] = r
    failed = [d for d in by.values() if d["none"]["got"] != d["none"]["answer"]]
    print(f"== (b) place copies of the inserted-digit plant: {name} ({model}, k 6), sha256 {sha(path)}")
    print(f"  problems {len(by)}, failed at k 6 {len(failed)}")
    same = [d for d in failed if d["pins"]["start"] + d["pins"]["answer"][5:9] == d["pins"]["answer"]]
    use = [d for d in failed if d not in same]
    print(f"  left out: {len(same)} failed problems whose by-place reply equals the right answer")
    for label, pick in (("ten-digit place copy s[:6] + s[5:9]", lambda d: d["pins"]["answer"][:6] + d["pins"]["answer"][5:9]),
                        ("eleven-digit place copy s[:6] + s[5:]", lambda d: d["pins"]["answer"][:6] + d["pins"]["answer"][5:])):
        a = [int(d["pins"]["got"] == pick(d)) for d in use]
        c = [int(d["other"]["got"] == pick(d)) for d in use]
        p, (lo, hi) = boot_share(a, f"r27/{name}/{label}")
        pc, _ = boot_share(c, f"r27/{name}/{label}/ctrl")
        print(f"  {label}: with pins shown {sum(a)} of {len(a)} = {f3(p)} ({f3(lo)} to {f3(hi)}); control (other shown) {sum(c)}"
              f" ({f3(pc)})")
    out = Counter()
    for d in use:
        r, s = d["pins"], d["pins"]["answer"]
        out["right (content copy or own)" if r["got"] == s else "place copy (10 or 11 digits)"
            if r["got"] in (s[:6] + s[5:9], s[:6] + s[5:]) else "the plant itself" if r["got"] == r["key"] else
            "other ten-digit" if readable(r) else "unreadable"] += 1
    n = sum(out.values())
    print("  pins reply over the failed: " + "; ".join(f"{k} {v} ({v / n:.3f})" for k, v in out.most_common()))
    for c in ("none", "other", "p1", "pins"):
        rr = [int(readable(d[c])) for d in use]
        print(f"  readable (ten digits) over the failed, {c} shown: {f3(sum(rr) / len(rr))}")
    lens = Counter(len(d["pins"]["got"] or "") for d in use)
    print("  length of the number read, pins shown: " + ", ".join(f"{k} digits {v}" for k, v in sorted(lens.items())))
    ext = sum(1 for d in use if (d["pins"]["got"] or "").startswith(d["pins"]["answer"])
              and len(d["pins"]["got"]) > 10)
    print(f"  the right answer followed by more digits (a content copy run past ten digits, wrong as read): {ext} ({ext / len(use):.3f})")
    print(f"  right or that run-on: {(out['right (content copy or own)'] + ext) / len(use):.3f}"
          f" (right with another's answer shown: {sum(d['other']['got'] == d['other']['answer'] for d in use) / len(use):.3f})")
    print()


def main(paths):
    print("EXPLORATORY, computed after protocol v9's runs and its locked read (analysis/v9_G.txt), from the same files.")
    print("Not a verdict of any protocol. Asked for in round 27: interp's A (reviews/round27/interp.md, part 4).")
    print("Definitions and the reviewer's predictions: this script's docstring. Intervals 95%, 10,000 redraws of the problems.\n")
    for p in paths:
        if os.path.basename(p).startswith("H-"):
            heads(p)
    for p in paths:
        if os.path.basename(p).startswith("G-"):
            place(p)


if __name__ == "__main__":
    main(sys.argv[1:])
