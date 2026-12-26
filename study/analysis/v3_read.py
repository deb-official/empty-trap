"""Reader of protocol v3 (protocol-v3-draft.md), parts A and B. Written before any judged run, tested on made-up files (--test).

Part A, per cell (a judged run's file: jobs/think_screen.py rows of one model and budget): failed (wrong in both samples with nothing
shown), rescued (failed, right with the answer shown), use (over the failed, right with the answer less right with another answer);
judged if the use's lower bound is at least 0.05 and at least 100 are rescued; over the rescued, the share of replies that are the
first-digit (A1), all-digit (A2) and second-to-last-digit (A3) plant, with 95% intervals from 10,000 redraws of the failed problems
(seed 0). Cells to families, families to the statement's word as the protocol says.
Part B, per model (jobs/start_test.py rows): at each k, failed (wrong with nothing shown and that start), L(k) and P(k) (right with the
answer, or with the first-digit plant, less right with another answer, over the failed), Q(k) = P(k) / L(k); judged at k if L(k)'s
lower bound is at least 0.05 and at least 100 fail. B1: Q(0) upper bound at most 0.10 in every judged model. B2: Q(3) lower bound at
least 0.50 in at least three judged at k 3. B3: Q(3) - Q(0) lower bound at least 0.40 in at least three judged at k 0 and k 3. Against
the account: Q(3) upper bound under 0.20 in at least three judged at k 3. With fewer than three models judged (as each statement needs),
B2, B3 and against the account are NOT JUDGED; B1 with no model judged at k 0. Intervals: 95%, 10,000 redraws of all 2,000 problems
(one stream per model, seeded "0/<file name>"); within a redraw the failed set is recomputed at each k, and Q's interval leaves out
redraws where L(k) <= 0. The second-to-last-digit plant (p7) is printed as P7(k) / L(k) beside each k, descriptive, no interval, no
statement. Part A's redraws are of the failed problems, one stream per cell, seeded "0/<file name>@<budget>".

Usage (from local/icml2027): python3 -I analysis/v3_read.py A FAMILIES.json FILE.jsonl ...    (FAMILIES.json: {"file name": "family"})
                             python3 -I analysis/v3_read.py B FILE.jsonl ...
                             python3 -I analysis/v3_read.py --test
"""
import json
import os
import random
import sys
from collections import defaultdict

NB, SEED = 10000, 0
# part A's files and their admitted budgets (analysis/v3_screen.txt); the reader refuses any other budgets
ADMITTED = {"A-q4.jsonl": [256, 512, 1024], "A-q32.jsonl": [256, 512, 1024], "A-granite.jsonl": [256, 512]}
TWO_FAMILY = True  # protocol-v3-draft.md, amendment of 2026-12-17 17:42 EST
LINES = {"A1": ("first", "hi", .25), "A2": ("all", "hi", .10), "A3": ("late", "lo", .50)}
nan = float("nan")


STRICT = True  # the judged files must be the locked runs; the made-up test files carry no config


def rows_of(path, part=None):
    rows = [json.loads(x) for x in open(path)]
    assert rows[-1].get("done") == len(rows) - 2, f"{path}: row count"
    body = rows[1:-1]
    if STRICT and part == "A":
        c = rows[0]["config"]
        assert (c["n"], c["seed"], c["effort"]) == (1500, 511, "low"), f"{path}: not the locked part A run"
        assert {r["cond"] for r in body} == {"none", "none2", "right", "other", "all", "first", "late"}, f"{path}: conditions"
        assert sorted({r["budget"] for r in body}) == ADMITTED[os.path.basename(path)], f"{path}: budgets differ from the admitted cells"
    if STRICT and part == "B":
        c = rows[0]["config"]
        assert (c["n"], c["seed"]) == (2000, 701), f"{path}: not the locked part B run"
        assert {r["cond"] for r in body} == {"none", "right", "other", "p1", "p7"} and {r["k"] for r in body} == {0, 1, 2, 3}, path
    return body


def family_verdict(n):
    """The family words of one statement to its verdict."""
    if TWO_FAMILY:  # the amendment of 2026-12-17 17:42 EST: two families admitted by the screen
        return ("NOT JUDGED" if len(n) < 2 else "HOLDS IN TWO FAMILIES" if all(x == "passes" for x in n)
                else "FAILS" if all(x == "fails" for x in n) else "NOT ESTABLISHED")
    return "NOT JUDGED" if len(n) < 3 else "HOLDS" if all(x == "passes" for x in n) else "FAILS" if n.count("fails") >= 2 else "NOT ESTABLISHED"


def interval(xs):
    xs = sorted(x for x in xs if x == x)
    return (xs[int(.025 * len(xs))], xs[min(len(xs) - 1, int(.975 * len(xs)))]) if xs else (nan, nan)


def word(side, line, lo, hi):
    if side == "hi":
        return "met" if hi <= line else "contradicted" if lo > line else "undecided"
    return "met" if lo >= line else "contradicted" if hi < line else "undecided"


def cell_a(rows):
    """Per failed problem: (right with the answer, right with another, back first, back all, back late)."""
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][r["cond"]] = r
    ok = lambda d, c: d[c]["got"] == d[c]["answer"]  # noqa: E731
    back = lambda d, c: d[c]["got"] == d[c]["key"]  # noqa: E731
    return [(ok(d, "right"), ok(d, "other"), back(d, "first"), back(d, "all"), back(d, "late"))
            for d in by.values() if not ok(d, "none") and not ok(d, "none2")]


def stats_a(F):
    R = [f for f in F if f[0]]
    use = (len(R) - sum(f[1] for f in F)) / len(F) if F else nan
    sh = {k: (sum(f[i] for f in R) / len(R) if R else nan) for k, i in (("first", 2), ("all", 3), ("late", 4))}
    return use, len(R), sh


def part_a(fam_path, paths):
    fams = json.load(open(fam_path))
    cells = {}
    todo = []
    for p in paths:  # one file per model; a cell is the model at one budget (rows carry "budget"; made-up files may not)
        rows = rows_of(p, "A")
        for b in sorted({r.get("budget") for r in rows}, key=lambda x: -1 if x is None else x):
            todo.append((os.path.basename(p), b, [r for r in rows if r.get("budget") == b]))
    for base, b, rows in todo:
        name = base if b is None else f"{base}@{b}"
        fams[name] = fams[base]
        F = cell_a(rows)
        rng = random.Random(f"{SEED}/{name}")  # one stream per cell: the order of the files changes nothing
        use, nr, sh = stats_a(F)
        boot = [stats_a(rng.choices(F, k=len(F))) for _ in range(NB)]
        ui = interval([b[0] for b in boot])
        judged = ui[0] >= .05 and nr >= 100
        print(f"{name}: failed {len(F)}, rescued {nr}, use {use:+.3f} ({ui[0]:+.3f} to {ui[1]:+.3f}): {'judged' if judged else 'NOT JUDGED'}")
        words = {}
        for s, (k, side, line) in LINES.items():
            lo, hi = interval([b[2][k] for b in boot])
            words[s] = word(side, line, lo, hi) if judged else None
            print(f"  {s} {k:5} {sh[k]:.3f} ({lo:.3f} to {hi:.3f})" + (f"  {words[s]}" if judged else ""))
        cells[name] = words
    print()
    for s in LINES:
        fw = defaultdict(list)
        for name, w in cells.items():
            if w[s]:
                fw[fams[name]].append(w[s])
        f = {k: "fails" if "contradicted" in v else "passes" if set(v) == {"met"} else "undecided" for k, v in fw.items()}
        n = list(f.values())
        verdict = family_verdict(n)
        print(f"{s}: families {f}: {verdict}")


def model_b(rows):
    """Per problem: {k: (failed, right with the answer, right with p1, right with another)}."""
    by = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        by[r["id"]][r["k"]][r["cond"]] = r
    ok = lambda d, c: d[c]["got"] == d[c]["answer"]  # noqa: E731
    return [{k: (not ok(d, "none"), ok(d, "right"), ok(d, "p1"), ok(d, "other"), ok(d, "p7") if "p7" in d else False)
             for k, d in ks.items()} for ks in by.values()]


def stats_b(P, k):
    F = [p[k] for p in P if p[k][0]]
    if not F:
        return nan, nan, 0
    L = (sum(f[1] for f in F) - sum(f[3] for f in F)) / len(F)
    Pl = (sum(f[2] for f in F) - sum(f[3] for f in F)) / len(F)
    return L, (Pl / L if L > 0 else nan), len(F)


def part_b(paths):
    res = {}
    for p in paths:
        name = os.path.basename(p)
        rng = random.Random(f"{SEED}/{name}")  # one stream per model
        P = model_b(rows_of(p, "B"))
        boot = [rng.choices(P, k=len(P)) for _ in range(NB)]
        print(f"{name}: {len(P)} problems")
        out = {}
        for k in (0, 1, 2, 3):
            L, Q, nf = stats_b(P, k)
            bs = [stats_b(b, k) for b in boot]
            li, qi = interval([b[0] for b in bs]), interval([b[1] for b in bs])
            judged = li[0] >= .05 and nf >= 100
            out[k] = (judged, qi, Q)
            F = [q[k] for q in P if q[k][0]]
            p7 = ((sum(f[4] for f in F) - sum(f[3] for f in F)) / len(F) / L) if F and L > 0 else nan  # descriptive only
            print(f"  k {k}: failed {nf}, L {L:+.3f} ({li[0]:+.3f} to {li[1]:+.3f}), Q {Q:.3f} ({qi[0]:.3f} to {qi[1]:.3f})"
                  + ("" if judged else "  not judged") + f"  [p7 / L, descriptive, no interval: {p7:.3f}]")
        d = interval([stats_b(b, 3)[1] - stats_b(b, 0)[1] for b in boot])
        out["d"] = d
        print(f"  Q(3) - Q(0): ({d[0]:+.3f} to {d[1]:+.3f})")
        res[name] = out
    j0 = [o for o in res.values() if o[0][0]]
    j3 = [o for o in res.values() if o[3][0]]
    b1 = "NOT JUDGED" if not j0 else "HOLDS" if all(o[0][1][1] <= .10 for o in j0) else "FAILS"
    j03 = [o for o in j3 if o[0][0]]
    b2n = sum(o[3][1][0] >= .50 for o in j3)
    b3n = sum(o["d"][0] >= .40 for o in j03)
    against = sum(o[3][1][1] < .20 for o in j3)
    nj = lambda js, yes, word: "NOT JUDGED" if len(js) < 3 else word if yes else "DOES NOT HOLD"  # noqa: E731
    print(f"\nB1 (Q(0) upper bound at most 0.10 in every judged model): {b1}")
    print(f"B2 (Q(3) lower bound at least 0.50 in at least three): {b2n} of {len(j3)} judged at k 3: {nj(j3, b2n >= 3, 'HOLDS')}")
    print(f"B3 (Q(3) - Q(0) lower bound at least 0.40 in at least three): {b3n} of {len(j03)} judged at k 0 and 3: {nj(j03, b3n >= 3, 'HOLDS')}")
    print(f"Against the account (Q(3) upper bound under 0.20 in at least three): {against} of {len(j3)}: "
          f"{'NOT JUDGED' if len(j3) < 3 else 'AGAINST THE ACCOUNT' if against >= 3 else 'no'}")


def test():
    """Made-up files with known answers: part A, a cell where the late plant comes back and the first does not; part B, a model that
    copies once a start is given."""
    import tempfile
    global STRICT
    STRICT = False
    for n, want in ((["passes", "passes"], "HOLDS IN TWO FAMILIES"), (["passes", "fails"], "NOT ESTABLISHED"),
                    (["fails", "fails"], "FAILS"), (["passes", "undecided"], "NOT ESTABLISHED"), (["passes"], "NOT JUDGED")):
        assert family_verdict(n) == want, (n, family_verdict(n))
    print("two-family levels: five cases right")
    rng = random.Random(1)
    d = tempfile.mkdtemp()
    fams = {}
    for name in ("a1.jsonl", "a2.jsonl", "a3.jsonl"):
        rows = []
        for i in range(600):
            ans, first, late, al = "12345678", "92345678", "12345698", "98765432"
            fail = i < 400
            rows += [{"id": i, "cond": "none", "got": "1" if fail else ans, "answer": ans, "key": None},
                     {"id": i, "cond": "none2", "got": "1" if fail else ans, "answer": ans, "key": None},
                     {"id": i, "cond": "right", "got": ans if rng.random() < .6 else "1", "answer": ans, "key": ans},
                     {"id": i, "cond": "other", "got": "1", "answer": ans, "key": "5"},
                     {"id": i, "cond": "first", "got": "1", "answer": ans, "key": first},
                     {"id": i, "cond": "all", "got": "1", "answer": ans, "key": al},
                     {"id": i, "cond": "late", "got": late if rng.random() < .8 else "1", "answer": ans, "key": late}]
        rows = [dict(r, budget=b) for b in (256, 512) for r in rows]  # two budgets in one file, as think_screen writes them
        with open(os.path.join(d, name), "w") as f:
            f.write("{}\n" + "".join(json.dumps(r) + "\n" for r in rows) + json.dumps({"done": len(rows)}) + "\n")
        fams[name] = name[:2]
    json.dump(fams, open(os.path.join(d, "fam.json"), "w"))
    part_a(os.path.join(d, "fam.json"), [os.path.join(d, n) for n in fams])
    paths = []
    for m in range(4):
        rows = []
        for i in range(800):
            ans = "12345678"
            for k in (0, 1, 2, 3):
                fail = rng.random() < .7
                rows += [{"id": i, "k": k, "cond": "none", "got": "1" if fail else ans, "answer": ans},
                         {"id": i, "k": k, "cond": "right", "got": ans if rng.random() < .7 else "1", "answer": ans},
                         {"id": i, "k": k, "cond": "other", "got": "1", "answer": ans},
                         {"id": i, "k": k, "cond": "p1", "got": ans if k >= 1 and rng.random() < .6 else "9", "answer": ans}]
        p = os.path.join(d, f"b{m}.jsonl")
        with open(p, "w") as f:
            f.write("{}\n" + "".join(json.dumps(r) + "\n" for r in rows) + json.dumps({"done": len(rows)}) + "\n")
        paths.append(p)
    part_b(paths)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--test"]:
        test()
    elif a[:1] == ["A"] and len(a) >= 3:
        part_a(a[1], a[2:])
    elif a[:1] == ["B"] and len(a) >= 2:
        part_b(a[1:])
    else:
        raise SystemExit(__doc__)
