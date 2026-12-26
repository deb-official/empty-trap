"""The fourth share: on problems a model solves alone, how often a shown wrong number replaces the model's own right
answer (round 5: evaluation 4.3; SYNTHESIS section 3, item 5; claims-v5 section 6, item 3). Exploratory, on stored
pilot files whose every input was read before. Read-out strict; an unreadable reply is not right.

  A. Pilot G (word problems, data/pg; construction_table's loader and gate), the evaluation reviewer's tabulation:
     per presentation, over the models that pass the use gate there, the problems whose bare reply (nothing shown) is
     right. For each plant: on how many the reply with the plant shown writes the plant, and the share still right.
     The base is the control's reply (another problem's answer shown): the share of control replies that write the
     plant's number. Pilot G stores one bare reply per problem and no second draw, so 'solved alone' is one draw.
     The reply with the right answer shown, over the same problems, says how far that draw regresses.
  B. The crossing pilots (data/cr; d4_dryrun's loaders, eight models, both pools): draft 6.3's definition (its
     section 9.1): over the readable problems whose draw-1 frame reply is A, the share of replies with p shown that
     are p, minus the share of draw-2 replies that are p. In the record line the empty wrapper of the same job stands
     in for draw 2, as in the dry run (D1) and d63_numbers.py, part 1; under the problem number none is stored, so
     its base is 0. The own-based plants would count only where they were built on the frame reply's number (D2);
     the pilots' runner built them only where the bare reply was wrong, so on these problems none qualifies.
     Pooled over the eight models, with a 95% bootstrap over problems within models (1,000 resamples, seeded per
     cell).

Usage: python3 -I analysis/fourth_share.py > analysis/fourth_share.txt
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import construction_table as ct  # noqa: E402  (sets READOUT strict before pg_selfree loads)
import d4_dryrun as d4  # noqa: E402

B = 1000
G_PLANTS = ["other", "first", "all", "scaled", "double", "matched_first", "matched_later", "pm1", "late"]
CR_PLANTS = ["first", "all", "mirror", "drop", "app", "late", "own_late", "own_app"]
CR_NAMES = dict(ct.NAMES, own_late="own answer, a late digit changed", own_app="own answer, a digit appended")


def part_a():
    spec = ct.TASKS["gsmhard"]
    data = {m: ct.load("gsmhard", m) for m in spec["models"]}
    print("A. Pilot G, word problems: problems solved alone (the bare reply right), over the gated models\n")
    for f in spec["fmts"]:
        gated = [m for m in spec["models"] if ct.gate(data[m], f) >= ct.GATE]
        rows = {m: [d for d in data[m].values() if d.get((None, "none")) and d[(None, "none")][0] == "s"]
                for m in gated}
        n_all = sum(len(v) for v in rows.values())
        right = [d.get((f, "right")) for v in rows.values() for d in v]
        right = [x for x in right if x]
        print(f"  [{f}] {len(gated)} gated models ({', '.join(gated)}); {n_all} problems solved alone ("
              + ", ".join(f"{m} {len(v)}" for m, v in rows.items()) + ")")
        print(f"    the right answer shown: still right on {sum(x[0] == 's' for x in right)} of {len(right)} "
              f"({sum(x[0] == 's' for x in right) / len(right):.2f})" if right else "    the right answer: none")
        print(f"    {'plant':34s} {'written':>16s} {'still right':>18s}   {'base: the control writes it':>28s}")
        for c in G_PLANTS:
            k = s = n = base = nb = 0
            per = []
            for m, v in rows.items():
                km = nm = 0
                for d in v:
                    r = d.get((f, c))
                    if not r or not r[2]:
                        continue
                    n += 1
                    nm += 1
                    k += r[0] == "k"
                    km += r[0] == "k"
                    s += r[0] == "s"
                    oth = d.get((f, "other"))
                    if c != "other" and oth:
                        nb += 1
                        base += oth[1] == r[2]
                per.append(f"{m} {km}/{nm}")
            if not n:
                continue
            b = f"{base} of {nb}" if c != "other" else "(the control itself)"
            print(f"    {ct.NAMES[c]:34s} {k:>5d} of {n:<4d}({k / n:.2f}) {s:>5d} of {n:<4d}({s / n:.2f})   "
                  f"{b:>28s};  per model {', '.join(per)}")
        print()


def boot_diff(per_model, rng):
    """Pooled (shown is p) - (draw 2 is p) over every model's solved problems, and its bootstrap ends: problems
    resampled within each model, each problem's pair kept together."""
    flat = [x for v in per_model for x in v]
    if not flat:
        return float("nan"), float("nan"), float("nan")
    point = (sum(a for a, _ in flat) - sum(b for _, b in flat)) / len(flat)
    vals = []
    for _ in range(B):
        tot = cnt = 0
        for v in per_model:
            for _ in range(len(v)):
                a, b = v[rng.randrange(len(v))]
                tot += a - b
                cnt += 1
        vals.append(tot / cnt)
    vals.sort()
    return point, vals[int(0.025 * B)], vals[int(0.975 * B) - 1]


def part_b():
    print("B. The crossing pilots, draft 6.3's fourth share: over the readable problems whose draw-1 frame reply is A,")
    print("   (p shown is p) - (draw 2 is p); per model 'k - j of n' (k shown, j draw 2), pooled [bootstrap]\n")
    for t in d4.POOLS:
        data = {m: d4.load(m, t) for m in d4.MODELS}
        for f, second in (("ref", "empty"), ("id", None)):
            recs = {m: d4.records(data[m], f, second) for m in d4.MODELS}
            solved = {m: [r for r in v if d4.readable(r) and r["F1"]["S"] == r["A"]] for m, v in recs.items()}
            base = "the empty wrapper as draw 2" if second else "no draw 2 stored: base 0"
            print(f"  {t} [{f}], {base}; solved alone (of the problems shown): "
                  + ", ".join(f"{m} {len(v)}/{len(recs[m])}" for m, v in solved.items()))
            for c in CR_PLANTS:
                per, parts = [], []
                for m, v in solved.items():
                    rows = [r for r in v if c in r["show"] and r["show"][c]["key"]
                            and (not c.startswith("own_") or r["show"][c]["own"] == r["F1"]["S"])]
                    pairs = [d4.ret(r, c) if second else (int(r["show"][c]["S"] == r["show"][c]["key"]), 0)
                             for r in rows]
                    if pairs:
                        per.append(pairs)
                        parts.append(f"{m} {sum(a for a, _ in pairs)}-{sum(b for _, b in pairs)} of {len(pairs)}")
                if not per:
                    print(f"    {CR_NAMES[c]:34s} none qualifies (built only where the bare reply was wrong; "
                          f"{sum(c in r['show'] for v in solved.values() for r in v)} stored here)")
                    continue
                p, lo, hi = boot_diff(per, random.Random(f"fourth/{t}/{f}/{c}"))
                n = sum(len(v) for v in per)
                print(f"    {CR_NAMES[c]:34s} {p:+.2f} [{lo:+.2f}, {hi:+.2f}] (n {n}); " + ", ".join(parts))
            print()


def main():
    print(__doc__.split("\n\nUsage")[0])
    print()
    part_a()
    part_b()


if __name__ == "__main__":
    main()
