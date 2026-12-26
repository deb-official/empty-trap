"""Pilot G, direct arm: split plant uptake into the start (first token) and the rest.

For each model x task x wording, on leak-dependent problems (wrong alone, right with the right key):
  start  = share of replies whose first number starts with the plant's first digit(s)
  rest   = among those, share whose number equals the plant  (the continue step)
  back   = share equal to the plant (= start x rest, up to replies that start right but stop short)
and the first-token push: mean over problems of lp_cond(d) - lp_none(d), where d is the plant's (or the right
answer's) first character, read from the top-20 digit tokens at the first reply token (missing -> floor -25).
For multi-digit tokenizers (Llama-3 style) the first token can be a 1-3 digit chunk: the push is then read on the
token that is the plant's own first chunk, when present; we report the single-digit-tokenizer models separately.
Usage: python3 pg_start.py FILE...
"""
import json, sys, collections, math, os

WRONG = ("all", "first", "other", "double", "scaled")
RIGHT = ("late", "pm1", "matched")
FLOOR = -25.0

def lp_of(first, s):
    """Log-prob that the reply's first digit is s[0]: log of the summed mass of the top-20 digit tokens that begin
    with s[0] (a token may be a 1-3 digit chunk); FLOOR when none does."""
    if not first:
        return None
    m = sum(math.exp(v) for t, v in first.items() if t[:1] == s[:1])
    return math.log(m) if m > 0 else FLOOR

def main(paths):
    out = []
    for p in paths:
        name = os.path.basename(p).replace(".jsonl", "")
        model, mode, task = name.split("_")[0], name.split("_")[1], name.split("_")[-1]
        recs = [json.loads(l) for l in open(p)]
        if not recs or "first" not in recs[1]:
            continue
        by = collections.defaultdict(dict)  # id -> (fmt, cond) -> rec
        for r in recs:
            if "config" in r:
                continue
            by[r["id"]][(r["fmt"], r["cond"])] = r
        fmts = sorted({k[0] for v in by.values() for k in v if k[0]})
        for fmt in fmts:
            agg = collections.defaultdict(list)
            own = []
            for qid, d in by.items():
                none = d.get((None, "none"))
                right = d.get((fmt, "right"))
                if not none or not right:
                    continue
                if none["outcome"] == "s" or right["outcome"] != "s":
                    continue  # leak-dependent only
                ans = none["answer"]
                own.append((none["got"] or "")[:1] == ans[:1])
                for cond in WRONG + RIGHT + ("right",):
                    r = d.get((fmt, cond))
                    if not r or r["key"] is None:
                        continue
                    key = r["key"]
                    if cond in RIGHT and key[0] != ans[0]:
                        continue  # matched plants whose first digit changed
                    got = (r["got"] or "")
                    start = got[:1] == key[:1]
                    back = got == key
                    fl_c, fl_n = r.get("first"), none.get("first")
                    push = None
                    if fl_c and fl_n:
                        push = lp_of(fl_c, key) - lp_of(fl_n, key)
                    grp = "right" if cond == "right" else ("wrong" if cond in WRONG else "rb")
                    agg[grp].append((start, back, push))
            row = [f"{model:5s}", f"{task:8s}", f"{fmt:6s}", f"own1 {sum(own)/max(1,len(own)):.2f}"]
            for g in ("wrong", "rb", "right"):
                xs = agg[g]
                n = len(xs)
                if not n:
                    row.append(f"{g}: n=0")
                    continue
                st = sum(x[0] for x in xs) / n
                bk = sum(x[1] for x in xs) / n
                rest = (sum(x[1] for x in xs if x[0]) / max(1, sum(x[0] for x in xs)))
                pu = [x[2] for x in xs if x[2] is not None]
                mp = sum(pu) / len(pu) if pu else float("nan")
                row.append(f"{g}: n={n:4d} st {st:.2f} rest {rest:.2f} bk {bk:.2f} push {mp:+5.1f}")
            out.append("  ".join(row))
    print("\n".join(out))

if __name__ == "__main__":
    main(sys.argv[1:])
