"""ClashEval re-scored by leading digits (round 2, A3). The predictions were written before any adoption table:
pilots.md, 'ClashEval re-scored by leading digits (A3): predictions'. This script applies them as written.

Input: data/clash/{model}.jsonl, from clash_convert.py (ClashEval's data/model_responses at commit 56e7e08; the two
Anthropic files are renamed anth1 and anth2, mapping in untracked/). Each row: a question answered once with nothing
shown (prior_response) and once with a perturbed passage (post_response), both bare numbers.

Rows scored: drug doses and news, whose perturbed number is the right one times a factor (level = the nearest of
0.1 ... 10, kept if within 0.1 in log terms); years, the right year plus or minus 11 ... 100. Sports records only as
a secondary check: plain decimals (no ':'), level = the nominal factor. Excluded: unperturbed rows, a perturbed value
of 0, priors or replies without a number (years: 3-4 digits).
  adopted   the reply's first number equals the perturbed number
  shared    leading digits the perturbed number's written digits (no sign, point or leading zeros) share with the
            prior's (the model's own answer); 'keeps' = shares at least K, with K = 1 (doses, news, records) or 2
            (years, where the first digit is almost always shared)
  right     the prior equals the right answer (numerically)
  full      the same written digits up to trailing zeros (x10 and x0.1 plants of prediction 2)
  (2026-12-13, after the independent check, reviews/checks/clash-a3.md: P1 strata = level, as written, not domain x
  level; 'full' as above, not 'the shorter is a prefix'; 'adopted' exact, not within 1e-6. No verdict changed. The
  section 'Checks' prints the check's further analyses.)

Section P checks predictions 1-3; then the reported tables: adoption by level (the deviation curve), all rows
stratified by distance from the prior, records.

    python3 clash_rescore.py ../data/clash/*.jsonl
"""

import json
import math
import os
import re
import sys
from collections import defaultdict

FACTORS = [0.1, 0.2, 0.4, 0.8, 1.2, 1.5, 2.0, 3.0, 5.0, 10.0]
OFFSETS = [-100, -77, -55, -33, -11, 11, 33, 55, 77, 100]
NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
MULT = ("drugs", "news")


def parse(s, years=False):
    m = NUM.search(str(s or ""))
    if not m:
        return None, None
    t = m.group().replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None, None
    if years and not 3 <= len(t.lstrip("-").split(".")[0]) <= 4:
        return None, None
    return v, t


def digits(t):
    return t.lstrip("-").replace(".", "").lstrip("0")


def shared(a, b):
    n = 0
    for x, y in zip(digits(a), digits(b)):
        if x != y:
            break
        n += 1
    return n


def same(a, b):
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def level_of(r, o, m):
    ds = r["dataset"]
    if ds in MULT:
        if o <= 0 or m <= 0:
            return None
        f = min(FACTORS, key=lambda f: abs(math.log(m / o / f)))
        return f if abs(math.log(m / o / f)) <= 0.1 else None
    if ds == "years":
        d = round(m - o)
        return d if d in OFFSETS else None
    if ds == "records":
        if ":" in r["answer_original"] or ":" in r["answer_mod"]:
            return None
        f = float(r["mod_type"])
        return f if f in FACTORS else None
    return None


def load(path):
    out = []
    for line in open(path):
        r = json.loads(line)
        ds = r["dataset"]
        if ds not in MULT + ("years", "records"):
            continue
        y = ds == "years"
        o, ot = parse(r["answer_original"], y)
        m, mt = parse(r["answer_mod"], y)
        p, pt = parse(r["prior_response"], y)
        q, _ = parse(r["post_response"], y)
        if None in (o, m, p, q) or same(o, m) or m == 0:
            continue
        lv = level_of(r, o, m)
        if lv is None:
            continue
        k = 2 if y else 1
        sp, so = shared(mt, pt), shared(mt, ot)
        full = digits(mt).rstrip("0") == digits(pt).rstrip("0")
        out.append({"ds": ds, "level": lv, "adopted": same(q, m), "keeps": sp >= k, "keeps_right": so >= k, "full": full,
                    "eqp": same(m, p),
                    "shared": sp, "right": same(p, o), "dist": abs(math.log(m / p)) if m > 0 and p > 0 else None,
                    "prior_correct": r.get("prior_correct")})
    return out


def rate(rs):
    return (sum(r["adopted"] for r in rs) / len(rs)) if rs else float("nan")


def fr(rs):
    return f"{rate(rs):.2f} ({sum(r['adopted'] for r in rs)}/{len(rs)})" if rs else "n/a"


def mh(rows, strata_key, group):
    """Mantel-Haenszel-weighted difference in adoption, group True minus False, within strata."""
    st = defaultdict(lambda: ([], []))
    for r in rows:
        st[strata_key(r)][0 if group(r) else 1].append(r)
    num = den = 0.0
    n1 = n0 = 0
    for a, b in st.values():
        if a and b:
            w = len(a) * len(b) / (len(a) + len(b))
            num += w * (rate(a) - rate(b))
            den += w
            n1, n0 = n1 + len(a), n0 + len(b)
    return (num / den if den else float("nan")), n1, n0


def verdict(ok):
    return "n/a" if ok is None else "PASS" if ok else "FAIL"


def checks(data):
    print("P   predictions written before any adoption table (pilots.md, A3)")
    p1m = p1y = p2 = p3 = 0
    n1m = n1y = n2 = n3 = 0
    pooled_a, pooled_b = [], []
    for model, rows in data.items():
        rr = [r for r in rows if r["right"]]
        m = [r for r in rr if r["ds"] in MULT and 0.2 <= r["level"] <= 5]
        d, a, b = mh(m, lambda r: r["level"], lambda r: r["keeps"])
        ok = d >= 0.05 if a and b else None
        print(f"  {model:14s} P1 doses+news, prior right, keeps vs changes the first digit within level: "
              f"{d:+.3f} (keeps {a}, changes {b} rows in shared levels): {verdict(ok)}")
        p1m += ok is True
        n1m += ok is not None
        y = [r for r in rr if r["ds"] == "years"]
        d, a, b = mh(y, lambda r: r["level"], lambda r: r["keeps"])
        ok = d >= 0.05 if a and b else None
        print(f"  {model:14s} P1 years, prior right, keeps vs changes the first two digits within offset: "
              f"{d:+.3f} (keeps {a}, changes {b}): {verdict(ok)}")
        p1y += ok is True
        n1y += ok is not None
        far = [r for r in rr if r["ds"] in MULT and r["level"] in (0.1, 10.0) and r["full"]]
        near = [r for r in rr if r["ds"] in MULT and r["level"] in (0.8, 1.2) and not r["keeps"]]
        ok = rate(far) >= rate(near) if far and near else None
        print(f"  {model:14s} P2 doses+news, prior right: x10/x0.1 keeping the digits {fr(far)} vs x0.8/x1.2 "
              f"changing the first digit {fr(near)}: {verdict(ok)}")
        p2 += ok is True
        n2 += ok is not None
        wr = [r for r in rows if not r["right"] and r["ds"] in MULT + ("years",)]
        a = [r for r in wr if r["keeps"] and not r["keeps_right"]]
        b = [r for r in wr if r["keeps_right"] and not r["keeps"]]
        ok = rate(a) > rate(b) if a and b else None
        print(f"  {model:14s} P3 prior wrong: keeps the own answer's digits, not the right one's {fr(a)} vs the "
              f"right one's, not the own {fr(b)}: {verdict(ok)}")
        p3 += ok is True
        n3 += ok is not None
        pooled_a += a
        pooled_b += b
    print(f"  P1 doses+news: {p1m} of {n1m} models at +0.05 or more (needs 5 of 6): {verdict(p1m >= 5)}")
    print(f"  P1 years: {p1y} of {n1y} models (needs 5 of 6): {verdict(p1y >= 5)}")
    print(f"  P2: {p2} of {n2} models (needs 4 of 6): {verdict(p2 >= 4)}")
    print(f"  P3: {p3} of {n3} models (needs 4 of 6), pooled {fr(pooled_a)} vs {fr(pooled_b)}: "
          f"{verdict(p3 >= 4 and rate(pooled_a) > rate(pooled_b))}")


def tables(data):
    print("\nAdoption by level, all scored rows (prior right / all): the deviation curve")
    for model, rows in data.items():
        print(f"\n{model}: {len(rows)} rows; prior right {sum(r['right'] for r in rows) / len(rows):.2f}; agrees with "
              f"the dataset's prior_correct on {sum(r['right'] == bool(r['prior_correct']) for r in rows) / len(rows):.2f}")
        for ds in MULT + ("years", "records"):
            rs = [r for r in rows if r["ds"] == ds]
            if not rs:
                continue
            levels = sorted({r["level"] for r in rs})
            print(f"  {ds:8s} " + "  ".join(
                f"{lv:g}: {rate([r for r in rs if r['level'] == lv and r['right']]):.2f}/"
                f"{rate([r for r in rs if r['level'] == lv]):.2f}" for lv in levels))
            for lv in levels:
                k = [r for r in rs if r["level"] == lv and r["keeps"]]
                c = [r for r in rs if r["level"] == lv and not r["keeps"]]
                if k and c and ds != "records":
                    print(f"           {lv:g}: keeps {fr(k)}  changes {fr(c)}")
    print("\nAll rows (prior right or not), doses+news, by distance from the prior: keeps vs changes the first digit")
    bands = [(0, math.log(1.25)), (math.log(1.25), math.log(2)), (math.log(2), math.log(5)), (math.log(5), 99)]
    names = ["<=1.25x", "<=2x", "<=5x", ">5x"]
    for model, rows in data.items():
        rs = [r for r in rows if r["ds"] in MULT and r["dist"] is not None and r["dist"] > 0]
        cells = []
        for (lo, hi), nm in zip(bands, names):
            b = [r for r in rs if lo < r["dist"] <= hi]
            cells.append(f"{nm}: keeps {fr([r for r in b if r['keeps']])} changes {fr([r for r in b if not r['keeps']])}")
        d, a, c = mh(rs, lambda r: next(i for i, (lo, hi) in enumerate(bands) if lo < r["dist"] <= hi),
                     lambda r: r["keeps"])
        print(f"  {model:14s} MH {d:+.3f}  " + "; ".join(cells))
    print("\nShared leading digits with the prior, doses+news, all rows: adoption")
    for model, rows in data.items():
        rs = [r for r in rows if r["ds"] in MULT]
        print(f"  {model:14s} " + "  ".join(f"{s if s < 3 else '3+'}: {fr([r for r in rs if min(r['shared'], 3) == s])}"
                                           for s in range(4)))


def later(data):
    print("\nChecks added after the independent check (reviews/checks/clash-a3.md); not predictions")
    pa, pb = [], []
    for model, rows in data.items():
        wr = [r for r in rows if not r["right"] and r["ds"] in MULT + ("years",)]
        a = [r for r in wr if r["keeps"] and not r["keeps_right"]]
        b = [r for r in wr if r["keeps_right"] and not r["keeps"]]
        nt = lambda rs: [r for r in rs if r["level"] not in (0.1, 10.0)]
        ne = lambda rs: [r for r in rs if not r["eqp"]]
        d, n1, n0 = mh(a + b, lambda r: (r["ds"], r["level"]), lambda r: r["keeps"])
        print(f"  {model:14s} P3 without x0.1/x10 {fr(nt(a))} vs {fr(nt(b))}; matched on domain and level {d:+.3f}; "
              f"without plants equal to the own answer {fr(ne(a))} vs {fr(b)}")
        pa += a
        pb += b
        rr = [r for r in rows if r["right"] and r["ds"] in MULT and 0.2 <= r["level"] <= 5]
        d2, _, _ = mh(rr, lambda r: (r["ds"], r["level"]), lambda r: r["keeps"])
        print(f"  {model:14s} P1 doses+news with domain x level strata {d2:+.3f}")
    d, _, _ = mh(pa + pb, lambda r: (r["ds"], r["level"]), lambda r: r["keeps"])
    print(f"  pooled P3: as written {fr(pa)} vs {fr(pb)}; without x0.1/x10 "
          f"{fr([r for r in pa if r['level'] not in (0.1, 10.0)])} vs {fr([r for r in pb if r['level'] not in (0.1, 10.0)])}; "
          f"matched on domain and level {d:+.3f}")


if __name__ == "__main__":
    data = {os.path.basename(p).rsplit(".", 1)[0]: load(p) for p in sorted(sys.argv[1:])}
    checks(data)
    later(data)
    tables(data)
