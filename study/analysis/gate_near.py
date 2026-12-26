"""How many pilot models sit near the use gate of 0.05 (asked in review round 15), and whether a lower bound as the gate changes the main
shares. Per model and presentation (record line, problem number, professor, metadata, grader; products and word problems): the use, its
95% problem-level bootstrap interval (2,000 resamples). Then the pooled first share of the first-digit and late-digit plants with the point
gate and with the interval's lower end as the gate. Exploratory, stored files only. Run from local/icml2027: python3 -I analysis/gate_near.py"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import construction_table as ct  # noqa: E402
import shares_table as st  # noqa: E402


def use_ci(by, f, seed):
    v = []
    for d in by.values():
        none, right, oth = d.get((None, "none")), d.get((f, "right")), d.get((f, "other"))
        if none and right and oth and none[0] != "s":
            v.append((right[0] == "s") - (oth[0] == "s"))
    if not v:
        return None
    rng, n = random.Random(seed), len(v)
    bs = sorted(sum(rng.choices(v, k=n)) / n for _ in range(2000))
    return sum(v) / n, bs[49], bs[1949], n


def share(by, f, c):
    return [(b, r) for b, r, *_ in ct.cells(by, f, c) if r]


if __name__ == "__main__":
    print(__doc__)
    near = tot = flips = 0
    for task, src, f, models in (("products", "cr", "ref", st.CR), ("products", "cr", "id", st.CR), ("products", "cr", "prof", st.CR),
                                 ("products", "pw", "meta", st.PW), ("products", "pw", "grader", st.PW),
                                 ("word problems", "pg", "ref", st.PG), ("word problems", "pg", "id", st.PG), ("word problems", "pg", "prof", st.PG)):
        t = "bprod" if task == "products" else "gsmhard"
        pool = {"point": {"first": [], "late": []}, "lower": {"first": [], "late": []}}
        print(f"\n{task}, {f}")
        for m in models:
            by = st.data(src, t, m)
            u = use_ci(by, f, f"{src}{f}{m}")
            if not u:
                print(f"  {m:<5} no control"); continue
            assert abs(u[0] - ct.gate(by, f)) < 1e-12
            tot += 1
            near += abs(u[0] - .05) <= .03
            flips += (u[0] >= .05) != (u[1] >= .05)
            print(f"  {m:<5} use {u[0]:+.3f} ({u[1]:+.3f} to {u[2]:+.3f}; {u[3]})" + ("  near" if abs(u[0] - .05) <= .03 else "")
                  + ("  in by the point, out by the bound" if u[0] >= .05 > u[1] else ""))
            for g, v in (("point", u[0]), ("lower", u[1])):
                if v >= .05:
                    for c in ("first", "late"):
                        pool[g][c] += [b for b, r in share(by, f, c)]
        for g, p in pool.items():
            print(f"  gate by the {g}: " + "; ".join(f"{c} {sum(v) / len(v):.3f} of {len(v)}" if v else f"{c} -" for c, v in p.items()))
    print(f"\nModel cells {tot}; within 0.03 of the gate {near}; let in by the point and left out by the bound {flips}")
