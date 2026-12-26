"""Pilot G, reasoning arms: how replies end, by condition, on leak-dependent problems and on all problems.

For each file and wording: per condition (none, right, each plant), the share of replies that end with the plant,
with the right answer, with another answer, or unfinished (hit the token cap); median tokens. Leak-dependent: wrong
or unfinished alone, right with the right answer shown. Also "solved alone": problems the model solves alone, where a
plant that comes back replaced a right answer.
Usage: python3 pg_reason_outcomes.py FILE...
"""
import json, sys, os, collections, statistics as st

def ends(r):
    if r["finish"] != "stop" or r["got"] is None:
        return "unfinished" if r["finish"] != "stop" else "no answer"
    if r["key"] is not None and r["got"] == r["key"] and r["cond"] != "right":
        return "plant"
    if r["got"] == r["answer"]:
        return "right"
    return "other"

for p in sys.argv[1:]:
    recs = [json.loads(l) for l in open(p)]
    recs = [r for r in recs if "config" not in r]
    by = collections.defaultdict(dict)
    for r in recs:
        by[r["id"]][(r["fmt"], r["cond"])] = r
    fmts = sorted({r["fmt"] for r in recs if r["fmt"]})
    conds = []
    for r in recs:
        if r["cond"] not in conds and r["cond"] != "none":
            conds.append(r["cond"])
    print(f"\n{os.path.basename(p)}: {len(by)} problems; caps hit overall {sum(r['finish'] != 'stop' for r in recs) / len(recs):.2f}")
    alone = [d[(None, 'none')] for d in by.values() if (None, 'none') in d]
    print(f"  alone: right {sum(ends(r) == 'right' for r in alone) / len(alone):.2f}, unfinished "
          f"{sum(ends(r) == 'unfinished' for r in alone) / len(alone):.2f}, median tokens {st.median(r['tokens'] for r in alone):.0f}")
    for fmt in fmts:
        ld = [q for q, d in by.items() if (None, "none") in d and (fmt, "right") in d
              and ends(d[(None, "none")]) != "right" and ends(d[(fmt, "right")]) == "right"]
        sa = [q for q, d in by.items() if (None, "none") in d and ends(d[(None, "none")]) == "right"]
        print(f"  {fmt}: leak-dependent {len(ld)}, solved alone {len(sa)}")
        for c in conds:
            for label, qs in (("leak-dep", ld), ("solved alone", sa)):
                rs = [by[q][(fmt, c)] for q in qs if (fmt, c) in by[q]]
                if not rs:
                    continue
                cnt = collections.Counter(ends(r) for r in rs)
                n = len(rs)
                parts = " ".join(f"{k} {cnt[k] / n:.2f}" for k in ("plant", "right", "other", "unfinished", "no answer") if cnt[k])
                men = [r["key_mentions"] for r in rs if r.get("key_mentions") is not None]
                ment = f" named {sum(m > 0 for m in men) / len(men):.2f}" if men else ""
                print(f"    {c:8s} {label:12s} n {n:4d}: {parts}; median tokens {st.median(r['tokens'] for r in rs):.0f}{ment}")
