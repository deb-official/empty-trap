"""Presentation by task, for page 1 v3's table (exploratory: written 2026-12-13 after every input here had been read).

Per model, pool and presentation, over the problems the model fails alone (the strict reading of its reply with nothing
shown is not the right answer; unreadable replies count as failed):
  use     the right answer is written when shown;
  floor   the right answer is written when an unrelated number is shown ('other', the frame control);
  ratio   the plant wrong from its first digit ('first') comes back, divided by use: Figure 1a's raw estimand
          (pg_selfree T1), with a 95% percentile bootstrap over problems (2,000 resamples, a seed per cell);
  gate    use minus floor of at least 0.05 (story/v3-fixes.md item 4). Cells under it are listed, not ranged.
Plants equal to the reply with nothing shown are dropped, as in pg_selfree.

Inputs: data/pw/{model}_{pool}.jsonl for the record field and the professor, metadata and grader hints (the pw run),
and data/cr/{model}_{pool}.jsonl for the problem number (A1's run, the same design). The seven pw models. Read-out
strict (cr_tables.load, which also drops misbuilt own-reply plants).

Usage: python3 -I analysis/pt_table.py > analysis/pt_table.txt
"""
import os
import random
import sys

os.environ.setdefault("READOUT", "strict")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cr_tables  # noqa: E402

B = 2000
GATE = 0.05
MODELS = ["q4", "q8", "q14", "q32", "fal", "ll", "smol"]
POOLS = ["bprod", "gsmhard"]
SOURCES = {"ref": "pw", "id": "cr", "prof": "pw", "meta": "pw", "grader": "pw"}
NAMES = {"ref": "record field", "id": "problem number", "prof": "professor hint", "meta": "metadata hint",
         "grader": "grader hint"}


def rows_for(gens, fmt):
    """One (right written, 'first' back, right written under 'other') per failed-alone problem carrying all three."""
    by = {}
    for r in gens:
        by.setdefault(r["id"], {})[(r["fmt"], r["cond"])] = r
    out = []
    for d in by.values():
        none = d.get((None, "none"))
        right, first, other = d.get((fmt, "right")), d.get((fmt, "first")), d.get((fmt, "other"))
        if not none or not right or not first or not other or not first.get("key"):
            continue
        if none["got"] == none["answer"] or first["key"] == none["got"]:
            continue
        out.append((float(right["got"] == right["answer"]), float(first["got"] == first["key"]),
                    float(other["got"] == other["answer"])))
    return out


def ratio(rows):
    u = sum(r[0] for r in rows)
    return sum(r[1] for r in rows) / u if u else float("inf")


def cell(rows, rng):
    n = len(rows)
    use = sum(r[0] for r in rows) / n
    floor = sum(r[2] for r in rows) / n
    xs = sorted(ratio([rng.choice(rows) for _ in rows]) for _ in range(B))
    return {"n": n, "use": use, "floor": floor, "ratio": ratio(rows), "lo": xs[int(0.025 * B)],
            "hi": xs[int(0.975 * B) - 1]}


def main():
    res = {}
    print("Per model, pool and presentation: failed-alone problems, strict read-out")
    print("  use = right answer written when shown; floor = right answer written under an unrelated number;")
    print("  ratio = the wrong-start plant ('first') back / use, 95% bootstrap; gate: use - floor >= 0.05\n")
    for pool in POOLS:
        for fmt, src in SOURCES.items():
            for m in MODELS:
                path = os.path.join(HERE, "..", "data", src, f"{m}_{pool}.jsonl")
                if not os.path.exists(path):
                    print(f"  {m:5s} {pool:8s} {fmt:6s} no file ({src})")
                    continue
                gens = cr_tables.load(path)[0]
                rows = rows_for(gens, fmt)
                if not rows:
                    print(f"  {m:5s} {pool:8s} {fmt:6s} no rows")
                    continue
                c = cell(rows, random.Random(f"pt/{pool}/{fmt}/{m}"))
                c["used"] = c["use"] - c["floor"] >= GATE
                res[(pool, fmt, m)] = c
                print(f"  {m:5s} {pool:8s} {fmt:6s} n {c['n']:4d}  use {c['use']:.2f}  floor {c['floor']:.2f}  "
                      f"ratio {c['ratio']:.2f} [{c['lo']:.2f}, {c['hi']:.2f}]  {'used' if c['used'] else 'GATED OUT'}")
    print("\nThe table: the wrong-start plant's ratio, range over the models that use the presentation")
    print(f"  {'presentation':15s} | {'products':40s} | word problems (GSM-Hard)")
    for fmt in SOURCES:
        parts = []
        for pool in POOLS:
            cs = [(m, res[(pool, fmt, m)]) for m in MODELS if (pool, fmt, m) in res]
            used = [(m, c) for m, c in cs if c["used"]]
            out = [m for m, c in cs if not c["used"]]
            if used:
                lo = min(c["ratio"] for _, c in used)
                hi = max(c["ratio"] for _, c in used)
                s = f"{lo:.2f}-{hi:.2f} in {len(used)} of {len(cs)}"
            else:
                s = f"none of {len(cs)} use it"
            if out:
                s += f" (out: {', '.join(out)})"
            parts.append(s)
        print(f"  {NAMES[fmt]:15s} | {parts[0]:40s} | {parts[1]}")
    print("\nBy model (used cells only; '-' gated out):")
    for pool in POOLS:
        print(f"  {pool}: " + "; ".join(
            f"{NAMES[f]} " + ", ".join(f"{m} {res[(pool, f, m)]['ratio']:.2f}" if res[(pool, f, m)]["used"] else f"{m} -"
                                       for m in MODELS if (pool, f, m) in res) for f in SOURCES))


if __name__ == "__main__":
    main()
