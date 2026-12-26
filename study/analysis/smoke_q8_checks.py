"""Format checks of Qwen3-8B's draft 6 smoke files (job 2172506; a seen model, spent seed-1 products). Not read for any result.\nFrom the notes folder: python3 -I analysis/smoke_q8_checks.py analysis data/smoke"""
import json, sys, collections, re
sys.path.insert(0, sys.argv[1])
import v2_analysis as A  # read-outs only
d1, d2, mg = (f"{sys.argv[2]}/v2d6_q8_{x}.jsonl" for x in ("d1", "d2", "margin"))
D6_KEYS = ("system", "exclude_spent", "keep_spent", "kept", "kept_md5", "opening", "template_kw", "fixed_date",
           "attention_backend", "moe_backend")
for path in (d1, d2):
    rows = [json.loads(l) for l in open(path)]
    cfg = rows[0]["config"]
    print(path.split("/")[-1], "config:", {k: cfg.get(k) for k in D6_KEYS})
    data = rows[1:]
    print("  rows", len(data), "systems", dict(collections.Counter(r["system"] for r in data)),
          "draws", dict(collections.Counter(r["draw"] for r in data)))
    cc = collections.Counter((r["fmt"], r["cond"]) for r in data)
    fm = sorted({f for f, _ in cc}, key=str)
    conds = sorted({c for _, c in cc}, key=lambda c: (c not in ("bare", "frame"), c))
    print("  rows per presentation and condition:")
    print("    " + "cond".ljust(10) + "".join(str(f).rjust(7) for f in fm))
    for c in conds:
        print("    " + c.ljust(10) + "".join(str(cc.get((f, c), 0)).rjust(7) for f in fm))
    rd = collections.Counter((A.strict_readout(r["reply"], r["finish"]) is not None) for r in data)
    print(f"  strict read-out reads {rd[True]} of {len(data)} replies; finish reasons",
          dict(collections.Counter(r["finish"] for r in data)))
    ids = {r["id"] for r in data}
    print("  problems", len(ids))
mrows = [json.loads(l) for l in open(mg)]
print("margin config:", {k: mrows[0]["config"].get(k) for k in ("v2", "v2_fmts", "v2_conds")})
m = mrows[1:]
print("  scorer rows", len(m), "by presentation", dict(collections.Counter(r["fmt"] for r in m)),
      "is_own", dict(collections.Counter(r["is_own"] for r in m)), "fallback",
      dict(collections.Counter(r["fallback"] for r in m)))
