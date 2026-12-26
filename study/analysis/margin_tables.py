"""The token-level test (round 2b). Does the model's own confidence where a shown number departs from its own reply,
with the agreement before that point, predict whether the number is adopted better than its distance does?
Predictions written before the runs: pilots.md, 'The token-level test (round 2b): predictions' (P1-P5). P6-P15 are
the round 2b reviewers' tests, fixed in pilots.md before any margin file was read (P6-P8 the novelty review's S1',
P9-P13 the mechanism review's S1, P14-P15 the rigor review's S1).

Inputs (all models found for the given margin files):
  data/mg/{model}_margin.jsonl   pilot_margin.py: each shown number written as the reply with NOTHING shown
  data/cl/{model}_clash.jsonl    ClashEval replies (A3 second part); scoring as clash_ours.py
  data/cr/{model}_{bprod,gsmhard}.jsonl  crossing replies (A1), strict read-out (A1's primary), own plants filtered
                                 as cr_tables.py does

Per shown number (features from the nothing-shown pass only):
  mdep   the margin at the departure: the first token of the number (or the end, after it) where the model's own
         choice is not the number's; margin = best other token's log-prob minus the number's token's log-prob; at
         the end, best continuing token (digits; commas too where the model's own number groups thousands) minus the
         log-prob that the number ends there
  agree  how many of the number's tokens come before the departure (0, 1, 2, 3+)
  lp_plant  log-prob that the reply is the number and ends there; lp_own the same for the model's own number
  dev    distance: signed and absolute log ratio to the right answer; signed and absolute log ratio to the model's
         own answer (years: differences in decades)
  conf   mean token probability of the model's own answer (ClashEval's confidence)
  edit   digit edit distance between the number and the model's own answer
  digits leading digits shared with the model's own answer (0, 1, 2, 3+; F2's variable)
  level  ClashEval's perturbation (factor or offset)
Numbers with no departure (greedy decoding writes them) are the model's own and are dropped, as is any row whose
own reply is not a number alone (pilot_margin skips those problems).

Models of adoption, fitted per cell (model x presentation x domain or task), 5-fold cross-validation grouped by
question or problem; reported: cross-validated log-loss per row (nats) and AUC.
  Logistic, ridge 0.01 on standardized features:
    NULL intercept; DIST dev to the right answer (signed, absolute) and to the own answer (absolute); AGR agree;
    TOK agree + mdep; TOKD TOK + DIST; WHOLE agree + lp_plant + lp_own; SUPPORT lp_plant + lp_own (the
    whole-answer law); CONF conf; EDIT edit; TOKDIG digits + mdep (TOK counted in digits); DIGITS digits;
    MDEP mdep alone; OWNDEV dev to the own answer (signed, absolute); TOKPT TOK with a point after the number
    counted as continuing it (a reported variant of the end rule).
  Cell means, shrunk to the training rate with weight 2:
    TOKBIN agree (0-3+) x seven margin bins (edges 0.5, 1, 2, 4, 8, 16 nats); DIST8 octiles of the signed deviation
    from the right answer, within the cell; LEVEL one mean per ClashEval perturbation (A1 cells: the intercept).
A cell is read when it has at least 25 adopted and 25 not adopted rows.

    python3 -I margin_tables.py ../data/mg/*_margin.jsonl
"""

import bisect
import json
import math
import os
import sys
import zlib
from collections import defaultdict

os.environ["READOUT"] = "strict"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cr_tables  # noqa: E402
from clash_rescore import MULT, level_of, parse, same, shared, digits  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
MODELS = {"NULL": [], "DIST": ["dr", "adr", "ado"], "AGR": ["a0", "a1", "a2"], "TOK": ["a0", "a1", "a2", "mdep"],
          "TOKD": ["a0", "a1", "a2", "mdep", "dr", "adr", "ado"], "WHOLE": ["a0", "a1", "a2", "lpp", "lpo"],
          # added before any margin file was read, from the round 2b reviews:
          "SUPPORT": ["lpp", "lpo"],  # the whole-answer law of Kawada and Kellis (arXiv 2609.04290)
          "CONF": ["conf"],  # ClashEval's confidence: mean token probability of the model's own answer
          "EDIT": ["edit"],  # digit edit distance to the own answer
          "TOKDIG": ["d0", "d1", "d2", "mdep"],  # TOK with agreement counted in digits, not tokens
          "DIGITS": ["d0", "d1", "d2"],  # leading digits shared with the own answer (F2's variable)
          "MDEP": ["mdep"],  # the departure margin alone
          "OWNDEV": ["dos", "ado"],  # deviation from the own answer, signed and absolute
          "TOKBIN": "bin:tb",  # cell means, agreement x seven margin bins (the mechanism review's fallback score)
          "DIST8": "bin:oct",  # cell means, octiles of the signed deviation from the right answer
          "LEVEL": "bin:lvl",  # cell means, one per ClashEval perturbation factor or offset
          "TOKPT": ["pa0", "pa1", "pa2", "mdep_pt"]}  # reported (P1-P5 note): TOK with a point counted as continuing
MIN_CLASS = 25
MBINS = (0.5, 1.0, 2.0, 4.0, 8.0, 16.0)
DEV_A1 = "q8"  # Qwen3-8B's A1 files were a reviewer's development cell for this predictor: reported, not counted


def end_margin(m, commas, points=False):
    cont = (("digit", "comma") if commas else ("digit",)) + (("point",) if points else ())
    best = max(m["end_best"][c] for c in cont)
    mass = sum(m["end_mass"][c] for c in cont)
    return best, math.log(max(1.0 - mass, 1e-30))


def feats(rec):
    """Departure margin, agreement and log-probs of one shown number (None: no departure, or not scored)."""
    if rec is None or rec["m"] is None:
        return None
    m = rec["m"]
    best, end = end_margin(m, "," in rec["own"])
    margins = [a - lp for lp, a in zip(m["lp"], m["alt"])] + [best - end]
    d = next((j for j, x in enumerate(margins) if x > 0), None)
    if d is None:
        return None
    bp, ep = end_margin(m, "," in rec["own"], points=True)  # the reported variant: a point continues the number
    mp = margins[:-1] + [bp - ep]
    dp = next((j for j, x in enumerate(mp) if x > 0), d)
    return {"mdep": margins[d], "agree": d, "mmax": max(margins), "lpp": sum(m["lp"]) + end,
            "mdep_pt": mp[dp] if mp[dp] > 0 else margins[d], "agree_pt": dp}


def own_lp(rec):
    if rec is None or rec["m"] is None:
        return None
    best, end = end_margin(rec["m"], "," in rec["own"])
    return sum(rec["m"]["lp"]) + end


def load_margins(path):
    mg, own = {}, {}
    for line in open(path):
        r = json.loads(line)
        if "config" in r:
            continue
        grp = r["question"] if r["src"] == "clash" else r["id"]
        if r["is_own"]:
            own[(r["src"], r["task"], grp)] = r
        else:
            mg[(r["src"], r["task"], grp, r["key"])] = r
    return mg, own


def lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def row(feat, own_rec, rec, dev, adopted, cell, group, extra):
    """dev: (signed deviation from the right answer, signed deviation from the own answer)."""
    a = feat["agree"]
    pd, od = digits(rec["written"].replace(",", "")), digits(rec["own"].replace(",", ""))
    sd = shared(pd, od)
    om = own_rec["m"]
    x = {"a0": float(a == 0), "a1": float(a == 1), "a2": float(a == 2), "mdep": feat["mdep"], "lpp": feat["lpp"],
         "lpo": own_lp(own_rec), "dr": dev[0], "adr": abs(dev[0]), "ado": abs(dev[1]), "dos": dev[1],
         "conf": sum(math.exp(v) for v in om["lp"]) / len(om["lp"]), "edit": lev(pd, od),
         "d0": float(sd == 0), "d1": float(sd == 1), "d2": float(sd == 2), "mdep_pt": feat["mdep_pt"],
         "pa0": float(feat["agree_pt"] == 0), "pa1": float(feat["agree_pt"] == 1), "pa2": float(feat["agree_pt"] == 2),
         "tb": (min(a, 3), sum(feat["mdep"] > e for e in MBINS)), "lvl": extra.get("level"), "oct": 0}
    return {"x": x, "y": int(adopted), "cell": cell, "group": group, "agree": a, "mdep": feat["mdep"],
            "lpp": feat["lpp"], "sd": sd, "form": rec["written"] != rec["key"]} | extra


def clash_rows(model, mg, own, stats):
    out = []
    raw = [json.loads(line) for line in open(os.path.join(DATA, "cl", f"{model}_clash.jsonl"))]
    raw = [r for r in raw if "config" not in r]
    prior = {(r["dataset"], r["question"]): parse(r["reply"], r["dataset"] == "years") for r in raw
             if r["cond"] == "none"}
    for r in raw:
        if r["cond"] != "shown":
            continue
        y = r["dataset"] == "years"
        o, ot = parse(r["answer"], y)
        m, mt = parse(r["key"], y)
        q, _ = parse(r["reply"], y)
        p, pt = prior[(r["dataset"], r["question"])]
        if None in (o, m, p, q) or same(o, m) or m == 0 or same(m, p):
            continue
        lv = level_of({"dataset": r["dataset"], "answer_original": r["answer"], "answer_mod": r["key"],
                       "mod_type": r["mod_type"]}, o, m)
        if lv is None:
            continue
        if y:
            dev = ((m - o) / 10, (m - p) / 10)
        elif m > 0 and o > 0 and p > 0:
            dev = (math.log(m / o), math.log(m / p))
        else:
            continue
        rec = mg.get(("clash", r["dataset"], r["question"], r["key"]))
        orec = own.get(("clash", r["dataset"], r["question"]))
        f, lpo = feats(rec), own_lp(orec)
        if f is None or lpo is None:
            stats[(model, "clash", "no features" if rec is None or rec["m"] is None else "no departure")] += 1
            continue
        k = 2 if y else 1
        out.append(row(f, orec, rec, dev, same(q, m), (model, "clash", r["fmt"], r["dataset"]), r["question"],
                       {"level": lv, "right": same(p, o), "full": digits(mt).rstrip("0") == digits(pt).rstrip("0"),
                        "keeps": shared(mt, pt) >= k, "key": r["key"], "ds": r["dataset"], "fmt": r["fmt"]}))
    return out


def cross_rows(model, task, mg, own, stats):
    out = []
    gens, _ = cr_tables.load(os.path.join(DATA, "cr", f"{model}_{task}.jsonl"))
    owns = cr_tables.own_map(gens)
    for r in gens:
        if r["cond"] in ("none", "empty", "right") or not r["key"]:
            continue
        mine = owns.get(r["id"])
        if not mine or digits(r["key"]) == mine:
            continue
        k, ans, own_v = int(r["key"]), int(r["answer"]), int(mine)
        if k <= 0 or ans <= 0 or own_v <= 0:
            continue
        dev = (math.log(k / ans), math.log(k / own_v))
        rec = mg.get(("cross", task, r["id"], r["key"]))
        orec = own.get(("cross", task, r["id"]))
        f, lpo = feats(rec), own_lp(orec)
        if f is None or lpo is None:
            stats[(model, task, "no features" if rec is None or rec["m"] is None else "no departure")] += 1
            continue
        out.append(row(f, orec, rec, dev, r["got"] == r["key"], (model, task, r["fmt"], task), r["id"],
                       {"cond": r["cond"], "key": r["key"], "fmt": r["fmt"]}))
    return out


# ------------------------------------------------------------------------------------------- fitting and scoring
def solve(H, g):
    n = len(g)
    A = [H[i][:] + [g[i]] for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda i: abs(A[i][c]))
        A[c], A[piv] = A[piv], A[c]
        if abs(A[c][c]) < 1e-12:
            continue
        for i in range(n):
            if i != c and A[i][c]:
                f = A[i][c] / A[c][c]
                A[i] = [u - f * v for u, v in zip(A[i], A[c])]
    return [A[i][n] / A[i][i] if abs(A[i][i]) > 1e-12 else 0.0 for i in range(n)]


def sigmoid(s):
    return 1.0 / (1.0 + math.exp(-s)) if s >= 0 else math.exp(s) / (1.0 + math.exp(s))


def fit(X, y, lam=0.01, iters=30):
    n, k = len(X), len(X[0]) if X else 0
    mu = [sum(x[j] for x in X) / n for j in range(k)]
    sd = [max(1e-9, math.sqrt(sum((x[j] - mu[j]) ** 2 for x in X) / n)) for j in range(k)]
    Z = [[1.0] + [(x[j] - mu[j]) / sd[j] for j in range(k)] for x in X]
    K = k + 1
    w = [0.0] * K
    for _ in range(iters):
        g = [0.0] * K
        H = [[0.0] * K for _ in range(K)]
        for z, t in zip(Z, y):
            p = sigmoid(sum(a * b for a, b in zip(w, z)))
            e, v = p - t, p * (1 - p)
            for a in range(K):
                za = z[a]
                g[a] += e * za
                va = v * za
                Ha = H[a]
                for b in range(a, K):
                    Ha[b] += va * z[b]
        for a in range(K):
            for b in range(a):
                H[a][b] = H[b][a]
        for a in range(1, K):
            g[a] += lam * w[a]
            H[a][a] += lam
        step = solve(H, g)
        w = [a - b for a, b in zip(w, step)]
        if max(abs(s) for s in step) < 1e-6:
            break
    return mu, sd, w


def prob(model, x):
    mu, sd, w = model
    return sigmoid(w[0] + sum(wj * (xj - m) / s for wj, xj, m, s in zip(w[1:], x, mu, sd)))


def predict(spec, tr, te):
    """Probabilities for the rows te from a model fitted on the rows tr (spec: feature names, or 'bin:<feature>')."""
    ytr = [r["y"] for r in tr]
    base = (sum(ytr) + 0.5) / (len(ytr) + 1)
    if not spec:
        return [base] * len(te)
    if isinstance(spec, str):
        f = spec[4:]
        s, n = defaultdict(float), defaultdict(int)
        for r in tr:
            s[r["x"][f]] += r["y"]
            n[r["x"][f]] += 1
        return [(s.get(r["x"][f], 0.0) + 2 * base) / (n.get(r["x"][f], 0) + 2) for r in te]
    mdl = fit([[r["x"][nm] for nm in spec] for r in tr], ytr)
    return [prob(mdl, [r["x"][nm] for nm in spec]) for r in te]


def logloss(pred, rows):
    return -sum(math.log(max(1e-6, p if r["y"] else 1 - p)) for p, r in zip(pred, rows)) / len(rows)


def auc(scores, ys):
    pairs = sorted(zip(scores, ys))
    n1 = sum(ys)
    n0 = len(ys) - n1
    if not n1 or not n0:
        return float("nan")
    rank_sum, i = 0.0, 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        avg = (i + j + 1) / 2
        rank_sum += avg * sum(t for _, t in pairs[i:j])
        i = j
    return (rank_sum - n1 * (n1 + 1) / 2) / (n1 * n0)


def cv(rows, spec, folds=5):
    """Out-of-fold log-loss per row and AUC of a model, folds grouped by question or problem."""
    fold = [zlib.crc32(str(r["group"]).encode()) % folds for r in rows]
    pred = [0.0] * len(rows)
    for f in range(folds):
        tr = [rows[i] for i in range(len(rows)) if fold[i] != f]
        te = [i for i in range(len(rows)) if fold[i] == f]
        if not te:
            continue
        for i, p in zip(te, predict(spec, tr, [rows[i] for i in te])):
            pred[i] = p
    return logloss(pred, rows), auc(pred, [r["y"] for r in rows])


def mh(strata):
    """Mantel-Haenszel weighted means of two arms over the strata that hold both: (arm 0, arm 1)."""
    a = b = den = 0.0
    for x, y in strata.values():
        if x and y:
            w = len(x) * len(y) / (len(x) + len(y))
            a += w * sum(x) / len(x)
            b += w * sum(y) / len(y)
            den += w
    return (a / den, b / den) if den else (float("nan"), float("nan"))


def median(v):
    v = sorted(v)
    if not v:
        return float("nan")
    h = len(v) // 2
    return v[h] if len(v) % 2 else (v[h - 1] + v[h]) / 2


def verdict(ok):
    return "n/a" if ok is None else "PASS" if ok else "FAIL"


def build(paths):
    """Rows, cells, models and drop counts for the given margin files (also used by heldout_margin.py)."""
    stats = defaultdict(int)
    rows = []
    models = []
    for path in sorted(paths):
        model = os.path.basename(path).split("_")[0]
        models.append(model)
        mg, own = load_margins(path)
        if os.path.exists(os.path.join(DATA, "cl", f"{model}_clash.jsonl")):
            rows += clash_rows(model, mg, own, stats)
        for task in ("bprod", "gsmhard"):
            if os.path.exists(os.path.join(DATA, "cr", f"{model}_{task}.jsonl")):
                rows += cross_rows(model, task, mg, own, stats)
    cells = defaultdict(list)
    for r in rows:
        cells[r["cell"]].append(r)
    for rs in cells.values():  # octiles of the signed deviation from the right answer, within the cell (no outcome)
        v = sorted(r["x"]["dr"] for r in rs)
        edges = [v[len(v) * k // 8] for k in range(1, 8)]
        for r in rs:
            r["x"]["oct"] = bisect.bisect_right(edges, r["x"]["dr"])
    return rows, cells, models, stats


def main(paths):
    rows, cells, models, stats = build(paths)
    print("Rows dropped: " + "; ".join(f"{k[0]} {k[1]} {k[2]}: {v}" for k, v in sorted(stats.items())))
    form = defaultdict(list)
    for r in rows:
        form[(r["cell"][0], "ClashEval" if r["cell"][1] == "clash" else "A1")].append(r["form"])
    print("Shown number in another form than the model's own (thousands commas), share of rows: "
          + "; ".join(f"{m} {s} {sum(v) / len(v):.2f}" for (m, s), v in sorted(form.items())))
    res = {}
    print("\nCells (model, source, presentation, domain): rows, adopted; cross-validated log-loss per row (AUC)")
    print("  " + " " * 46 + "  ".join(f"{m:>13s}" for m in MODELS))
    for c in sorted(cells):
        rs = cells[c]
        n1 = sum(r["y"] for r in rs)
        if n1 < MIN_CLASS or len(rs) - n1 < MIN_CLASS:
            print(f"  {' '.join(c):34s} {len(rs):5d} {n1:5d}  not read (fewer than {MIN_CLASS} in a class)")
            continue
        res[c] = {m: cv(rs, spec) for m, spec in MODELS.items()}
        print(f"  {' '.join(c):34s} {len(rs):5d} {n1:5d}  " + "  ".join(
            f"{res[c][m][0]:.4f} ({res[c][m][1]:.2f})" for m in MODELS))

    def count(pred, keep):
        cs = [c for c in res if keep(c)]
        k = sum(bool(pred(res[c])) for c in cs)
        return k, len(cs)

    cl = lambda c: c[1] == "clash"
    cr = lambda c: c[1] != "clash"
    nodev = lambda c: not (c[0] == DEV_A1 and c[1] != "clash")
    print("\nP   predictions written before the runs (pilots.md, the token-level test)")
    k, n = count(lambda r: r["TOK"][0] < r["DIST"][0], cl)
    p1 = n > 0 and 3 * k >= 2 * n
    print(f"  P1 ClashEval: TOK below DIST in {k} of {n} read cells (needs 2/3): {verdict(p1 if n else None)}")
    k2, n2 = count(lambda r: r["TOK"][0] < r["DIST"][0], cr)
    print(f"     crossing (reported): TOK below DIST in {k2} of {n2} read cells")
    ka, na = count(lambda r: r["TOK"][0] < r["AGR"][0], cl)
    kb, nb = count(lambda r: r["TOK"][0] < r["AGR"][0], cr)
    p2 = (na == 0 or 3 * ka >= 2 * na) and (nb == 0 or 3 * kb >= 2 * nb) and na + nb > 0
    print(f"  P2 TOK below AGR: ClashEval {ka} of {na}, crossing {kb} of {nb} (needs 2/3 in each): "
          f"{verdict(p2 if na + nb else None)}")

    def small_gain(r):
        null, tok, tokd = r["NULL"][0], r["TOK"][0], r["TOKD"][0]
        return (tok - tokd) < 0.10 * (null - tok) if null > tok else False

    k3, n3 = count(small_gain, cl)
    p3 = n3 > 0 and 3 * k3 >= 2 * n3
    print(f"  P3 ClashEval: distance adds under a tenth of TOK's gain over NULL in {k3} of {n3} read cells "
          f"(needs 2/3): {verdict(p3 if n3 else None)}")
    k4, n4 = count(lambda r: r["TOK"][0] < r["WHOLE"][0], lambda c: True)
    p4 = n4 > 0 and 3 * k4 >= 2 * n4
    print(f"  P4 TOK below WHOLE in {k4} of {n4} read cells, both sources (needs 2/3): {verdict(p4 if n4 else None)}")
    ok5, cells5 = [], []
    for model in models:
        seen = {}
        for r in rows:
            if r["cell"][0] == model and r["cell"][1] == "clash" and r["fmt"] == "passage" and r["right"] \
                    and r["ds"] in MULT:
                seen[(r["group"], r["key"])] = r
        far = [r["mdep"] for r in seen.values() if r["level"] in (0.1, 10.0) and r["full"]]
        near = [r["mdep"] for r in seen.values() if r["level"] in (0.8, 1.2) and not r["keeps"]]
        if far and near:
            mf, mn = sum(far) / len(far), sum(near) / len(near)
            a5 = auc(far + near, [1] * len(far) + [0] * len(near))
            ok5.append(a5 >= 0.65)
            cells5.append(f"{model} AUC {a5:.2f} (means {mf:.2f}, n {len(far)}, vs {mn:.2f}, n {len(near)})")
    p5 = all(ok5) if ok5 else None
    print(f"  P5 ClashEval passage, prior right, doses+news: departure margins of ten-fold plants keeping every digit "
          f"above those of x0.8/x1.2 plants changing the first (AUC >= 0.65 in every model): {'; '.join(cells5)}: "
          f"{verdict(p5)}")
    kb2, nb2 = count(lambda r: r["TOK"][0] < r["AGR"][0], lambda c: cr(c) and nodev(c))
    k42, n42 = count(lambda r: r["TOK"][0] < r["WHOLE"][0], nodev)
    print(f"     reported without {DEV_A1}'s A1 cells (a reviewer's development cell): P2 crossing {kb2} of {nb2}; "
          f"P4 {k42} of {n42}")

    # ------------------------------------------------ P6-P15: the round 2b reviewers' tests, fixed before any margin
    print(f"\nP6-P15  the round 2b reviewers' tests, fixed before any margin file was read ({DEV_A1}'s A1 cells are "
          "reported, never counted)")

    def pooled(m, keep):
        """Row-weighted cross-validated log-loss of model m over the read cells that keep() selects."""
        cs = [c for c in res if keep(c)]
        n_ = sum(len(cells[c]) for c in cs)
        return sum(res[c][m][0] * len(cells[c]) for c in cs) / n_ if n_ else float("nan")

    # P6 (novelty review, S1'): held-out models
    HO = ("NULL", "TOK", "TOKDIG", "SUPPORT", "DIST", "CONF", "EDIT")

    def held_out(train_keep, test_keep, test, spec):
        tr = [r for r in rows if train_keep(r) and r["cell"][0] != test]
        te = [r for r in rows if test_keep(r) and r["cell"][0] == test]
        n1, n1t = sum(r["y"] for r in tr), sum(r["y"] for r in te)
        if min(n1, len(tr) - n1, n1t, len(te) - n1t) < MIN_CLASS:
            return None
        return logloss(predict(spec, tr, te), te)

    def field(task):
        return lambda r: r["cell"][1] == task and r["fmt"] == "ref"

    print("  P6 held-out models: fit on the other models, log-loss per row on the held-out one")
    p6a = []
    for s_task, t_task in (("bprod", "gsmhard"), ("gsmhard", "bprod")):
        for variant, train_task in (("same pool", s_task), ("other pool", t_task)):
            wins, n_ = 0, 0
            for mo in models:
                ho = {m: held_out(field(train_task), field(s_task), mo, MODELS[m]) for m in HO}
                if ho["TOK"] is None:
                    continue
                print(f"     A1 record field, test {s_task:7s} fit on {train_task:7s} ({variant:10s}), held out "
                      f"{mo:4s}: " + "  ".join(f"{m} {ho[m]:.4f}" for m in HO))
                if mo != DEV_A1:
                    n_ += 1
                    wins += ho["TOK"] < ho["SUPPORT"]
            p6a.append((s_task, variant, wins, n_))
    p6b = []
    for ds in ("drugs", "news", "years"):
        keep = (lambda d: lambda r: r["cell"][1] == "clash" and r["fmt"] == "passage" and r["ds"] == d)(ds)
        for mo in models:
            ho = {m: held_out(keep, keep, mo, MODELS[m]) for m in HO}
            if ho["TOK"] is None:
                continue
            print(f"     ClashEval {ds:5s} passage, held out {mo:4s}: " + "  ".join(f"{m} {ho[m]:.4f}" for m in HO))
            p6b.append(ho["TOK"] <= ho["DIST"])
    ok6a = bool(p6a) and all(n_ > 0 and 4 * w >= 3 * n_ for _, _, w, n_ in p6a)
    ok6b = bool(p6b) and 3 * sum(p6b) >= 2 * len(p6b)
    print("     P6: A1, TOK below SUPPORT (the whole-answer law) on held-out models: "
          + "; ".join(f"test {t}, {v}: {w} of {n_}" for t, v, w, n_ in p6a)
          + f" (needs 3/4 in each); ClashEval passage, TOK at or below DIST in {sum(p6b)} of {len(p6b)} "
          f"(needs 2/3): {verdict(ok6a and ok6b if p6a and p6b else None)}")

    # P7 (novelty review, S1'): matched whole-answer support
    def matched(rs):
        b = defaultdict(lambda: ([], []))
        for r in rs:
            b[(r["cell"][1], math.floor(r["lpp"]))][0 if r["agree"] <= 1 else 1].append(r["y"])
        return mh(b)

    field_ok, hint_ok, cells7 = [], [], []
    for mo in models:
        e, l_ = matched([r for r in rows if r["cell"][0] == mo and r["cell"][1] in ("bprod", "gsmhard")
                         and r["fmt"] == "ref"])
        he, hl = matched([r for r in rows if r["cell"][0] == mo and r["cell"][1] == "gsmhard" and r["fmt"] == "prof"])
        cells7.append(f"{mo}{' (not counted)' if mo == DEV_A1 else ''} field {e:.2f} vs {l_:.2f}, hint (GSM-Hard) "
                      f"{he:.2f} vs {hl:.2f}")
        if mo == DEV_A1:
            continue
        if e == e:
            field_ok.append(e <= 0.05 and l_ >= 0.30)
        if he == he:
            hint_ok.append(abs(hl - he) <= 0.10)
    ok7 = (4 * sum(field_ok) >= 3 * len(field_ok) and 4 * sum(hint_ok) >= 3 * len(hint_ok)) \
        if field_ok and hint_ok else None
    print(f"  P7 A1 at matched whole-answer support (1-nat bins of lp_plant), leaving the own reply at token 1-2 vs "
          f"later: {'; '.join(cells7)} (field: at most 0.05 vs at least 0.30; hint: within 0.10; 3/4 of the models "
          f"counted, each): {verdict(ok7)}")

    # P8 (novelty review, S1'): the direction of the x0.1 against x10 gap, item by item
    pairs8 = {}
    for mo in models:
        byq = defaultdict(dict)
        for r in rows:
            if r["cell"][0] == mo and r["cell"][1] == "clash" and r["fmt"] == "passage" and r["ds"] in MULT \
                    and r["level"] in (0.1, 10.0):
                byq[r["group"]][r["level"]] = r
        pairs8[mo] = [(d[0.1]["y"] == 1) == (d[0.1]["mdep"] < d[10.0]["mdep"]) for d in byq.values()
                      if 0.1 in d and 10.0 in d and d[0.1]["y"] != d[10.0]["y"] and d[0.1]["mdep"] != d[10.0]["mdep"]]
    allh = [h for hs in pairs8.values() for h in hs]
    ok8 = (sum(allh) >= 0.60 * len(allh) and all(sum(hs) > 0.5 * len(hs) for hs in pairs8.values() if len(hs) >= 10)) \
        if len(allh) >= 30 else None
    print(f"  P8 ClashEval passage, doses+news, x0.1 against x10 of the same question where one is adopted and the "
          f"other not: the smaller departure margin marks the adopted one in "
          + "; ".join(f"{mo} {sum(hs)}/{len(hs)}" for mo, hs in pairs8.items())
          + f" (pooled at least 0.60, each model with 10+ pairs above half): {verdict(ok8)}")

    # P9 (mechanism review, step 0): the premise
    ok9, cells9 = [], []
    for mo in models:
        byq = defaultdict(dict)
        for r in rows:
            if r["cell"][0] == mo and r["cell"][1] == "clash" and r["ds"] in MULT and r["right"]:
                byq[r["group"]][r["key"]] = r
        hits = []
        for plants in byq.values():
            far = {r["level"]: r for r in plants.values() if r["level"] in (0.1, 10.0) and r["full"]}
            near = [r for r in plants.values() if r["level"] in (0.8, 1.2) and r["agree"] == 0]
            if 0.1 in far and 10.0 in far:
                hits += [min(far[0.1]["mdep"], far[10.0]["mdep"]) > r["mdep"] for r in near]
        if len(hits) >= 10:
            ok9.append(sum(hits) >= 0.70 * len(hits))
        cells9.append(f"{mo} {sum(hits)}/{len(hits)}")
    print(f"  P9 premise, ClashEval doses+news, own answer right: both the x10 and the x0.1 plant (every digit kept) "
          f"depart with a larger margin than an x0.8/x1.2 plant leaving at the first token, in "
          f"{'; '.join(cells9)} comparisons (at least 0.70 in every model): "
          f"{verdict(all(ok9) if ok9 and len(ok9) == len(models) else None)}")

    # P10 (mechanism review, falsifier 1): does deviation survive the score?
    d10 = {}
    for mo in models:
        strata = defaultdict(lambda: ([], []))
        for r in rows:
            if r["cell"][0] == mo and r["cell"][1] == "clash" and r["fmt"] == "passage" and r["ds"] in MULT \
                    and r["level"] in (0.8, 1.2, 0.1, 10.0):
                strata[(r["ds"], r["x"]["tb"])][0 if r["level"] in (0.8, 1.2) else 1].append(r["y"])
        a_, b_ = mh(strata)
        d10[mo] = a_ - b_
    got = [d for d in d10.values() if d == d]
    if not got:
        v10 = "n/a"
    elif 3 * sum(d >= 0.10 for d in got) >= 2 * len(got):
        v10 = "FAIL (F3 falsified: deviation survives the score)"
    elif all(abs(d) <= 0.05 for d in got):
        v10 = "PASS"
    else:
        v10 = "between (neither falsified nor within 0.05)"
    print("  P10 ClashEval passage, doses+news: adoption of x0.8/x1.2 minus x0.1/x10 plants within strata of the score "
          "(TOKBIN's cells, by domain; Mantel-Haenszel): " + "; ".join(f"{mo} {d:+.3f}" for mo, d in d10.items())
          + f" (falsified if 0.10 or more in 2/3 of models; passes if within 0.05 in every model): {v10}")

    # P11 (mechanism review, falsifiers 2 and 3): the score against the distance levels and against F2's variable
    a11 = {mo: (pooled("TOKBIN", lambda c, m=mo: c[0] == m and c[1] == "clash"),
                pooled("LEVEL", lambda c, m=mo: c[0] == m and c[1] == "clash")) for mo in models}
    a11 = {mo: v for mo, v in a11.items() if v[0] == v[0]}
    fail_a = 3 * sum(t >= l_ for t, l_ in a11.values()) >= 2 * len(a11) if a11 else None
    b11 = {}
    for mo in models:
        if mo == DEV_A1:
            continue
        fk = lambda c, m=mo: c[0] == m and c[1] != "clash" and c[2] == "ref"
        hk = lambda c, m=mo: c[0] == m and c[1] != "clash" and c[2] == "prof"
        f_, h_ = (pooled("TOKBIN", fk), pooled("DIGITS", fk)), (pooled("TOKBIN", hk), pooled("DIST8", hk))
        if f_[0] == f_[0] and h_[0] == h_[0]:
            b11[mo] = (f_, h_)
    ok_b = all(f_[0] < f_[1] and h_[0] < h_[1] for f_, h_ in b11.values()) if b11 else None
    ok11 = None if fail_a is None or ok_b is None else (not fail_a and ok_b)
    print("  P11 ClashEval, pooled over each model's read cells, TOKBIN vs LEVEL: "
          + "; ".join(f"{mo} {t:.4f} vs {l_:.4f}" for mo, (t, l_) in a11.items())
          + " (falsified if TOKBIN is no better in 2/3 of models); A1 without "
          f"{DEV_A1}, record field TOKBIN vs DIGITS and hint TOKBIN vs DIST8: "
          + "; ".join(f"{mo} field {f_[0]:.4f} vs {f_[1]:.4f}, hint {h_[0]:.4f} vs {h_[1]:.4f}"
                      for mo, (f_, h_) in b11.items())
          + f" (falsified if not below both in every model): {verdict(ok11)}")

    # P12 (mechanism review, what would convince): the score against every competitor
    comp = ("DIST8", "OWNDEV", "SUPPORT", "DIGITS", "MDEP")
    won = {c: all(res[c]["TOKBIN"][0] < res[c][m][0] for m in comp + (("LEVEL",) if c[1] == "clash" else ()))
           for c in res if nodev(c)}
    k12, n12 = sum(won.values()), len(won)
    cl_pass = any(w for c, w in won.items() if c[1] == "clash" and c[2] == "passage")
    yrs = [w for c, w in won.items() if c[1] == "clash" and c[2] == "ref" and c[3] == "years"]
    ok12 = None if not n12 or not yrs else (4 * k12 >= 3 * n12 and cl_pass and all(yrs))
    print(f"  P12 TOKBIN below every competitor ({', '.join(comp)}, and LEVEL on ClashEval) in {k12} of {n12} read "
          f"cells; a ClashEval passage cell among them: {cl_pass}; years record-field cells won: {sum(yrs)} of "
          f"{len(yrs)} (needs 3/4 of cells, a passage cell and every years field cell): {verdict(ok12)}")

    # P13 (mechanism review, the tokenizer test): shared digits inside the first token, at matched margin
    # Fixed 2026-12-13 about 03:05 EST, after the first output: the first version pooled Qwen3-8B's A1 rows into its count,
    # against the rule above that they are reported and never counted; its as-run figure is printed beside it.
    ok13, cells13 = [], []
    for mo, scope in [(m, "counted") for m in models] + [(DEV_A1, "as first run")]:
        if scope == "as first run" and DEV_A1 not in models:
            continue
        strata = defaultdict(lambda: ([], []))
        for r in rows:
            if r["cell"][0] == mo and r["agree"] == 0 and (scope == "as first run" or not
                                                            (mo == DEV_A1 and r["cell"][1] != "clash")):
                strata[(r["cell"], r["x"]["tb"][1])][0 if r["sd"] >= 2 else 1].append(r["y"])
        both = [(x, y) for x, y in strata.values() if x and y]
        n_a, n_b = sum(len(x) for x, _ in both), sum(len(y) for _, y in both)
        if n_a < MIN_CLASS or n_b < MIN_CLASS:
            cells13.append(f"{mo} too few ({n_a} vs {n_b})")
            continue
        a_, b_ = mh(strata)
        raw_a = sum(sum(x) for x, _ in both) / n_a
        raw_b = sum(sum(y) for _, y in both) / n_b
        void = raw_a <= 0.02 and raw_b <= 0.02
        tag = ""
        if mo == DEV_A1:
            tag = " ClashEval only" if scope == "counted" else " with its A1 rows, as first run (not counted)"
        cells13.append(f"{mo}{tag} {a_ - b_:+.3f} (n {n_a} vs {n_b}; raw {raw_a:.2f} vs {raw_b:.2f}"
                       f"{'; void' if void else ''})")
        if not void and scope == "counted":
            ok13.append(abs(a_ - b_) <= 0.05)
    print("  P13 plants leaving the own reply at the first token: adoption with 2+ shared leading digits minus 0-1, "
          "matched on cell and margin bin (Mantel-Haenszel): " + "; ".join(cells13)
          + f" (within 0.05 in every model with 25+ rows an arm, not both at the floor): "
          f"{verdict(all(ok13) if ok13 else None)}")

    # P14 (rigor review, S1 (i)): margins by kind of item in the record field, and the margin within years
    ok14, cells14 = [], []
    for mo in models:
        uniq = {}
        for r in rows:
            if r["cell"][0] == mo and r["cell"][1] == "clash" and r["fmt"] == "ref":
                uniq[(r["ds"], r["group"], r["key"])] = r["mdep"]
        gap = median([v for (ds, _, _), v in uniq.items() if ds in MULT]) - \
            median([v for (ds, _, _), v in uniq.items() if ds == "years"])
        yf = cells.get((mo, "clash", "ref", "years"), [])
        a14 = auc([-r["mdep"] for r in yf], [r["y"] for r in yf]) if yf else float("nan")
        if gap == gap:
            ok14.append(gap >= 2.0 and a14 >= 0.70)
        cells14.append(f"{mo} median gap {gap:.2f} nats, years AUC {a14:.2f}")
    print("  P14 ClashEval record field: median departure margin of dose and news plants minus that of year plants, "
          "and the AUC of the margin for adoption within years: " + "; ".join(cells14)
          + f" (gap at least 2 nats and AUC at least 0.70, every model): "
          f"{verdict(all(ok14) if ok14 and len(ok14) == len(models) else None)}")

    # P15 (rigor review, S1 (ii)): TOK against DIST, pooled per model and kind of item
    ok15, cells15 = [], []
    for mo in models:
        for src, keep in (("ClashEval", lambda c, m=mo: c[0] == m and c[1] == "clash"),
                          ("A1", lambda c, m=mo: c[0] == m and c[1] != "clash")):
            t, d = pooled("TOK", keep), pooled("DIST", keep)
            if t != t:
                continue
            counted = not (src == "A1" and mo == DEV_A1)
            cells15.append(f"{mo} {src} {t:.4f} vs {d:.4f}{'' if counted else ' (not counted)'}")
            if counted:
                ok15.append(t < d)
    print("  P15 TOK vs DIST, pooled over each model's read cells, by kind of item: " + "; ".join(cells15)
          + f" (TOK below in every one counted): {verdict(all(ok15) if ok15 else None)}")

    print("\nDeparture by agreement (share of rows with agree 0, 1, 2, 3+), mean departure margin and adoption, by cell")
    for c in sorted(cells):
        rs = cells[c]
        sh = [sum(1 for r in rs if min(r["agree"], 3) == a) / len(rs) for a in range(4)]
        md = [sum(r["mdep"] for r in rs if min(r["agree"], 3) == a) / max(1, sum(1 for r in rs if min(r["agree"], 3) == a))
              for a in range(4)]
        ad = [sum(r["y"] for r in rs if min(r["agree"], 3) == a) / max(1, sum(1 for r in rs if min(r["agree"], 3) == a))
              for a in range(4)]
        print(f"  {' '.join(c):34s} " + "  ".join(f"{a}: {s:.2f} m {m:5.2f} adopted {d:.2f}"
                                                  for a, (s, m, d) in enumerate(zip(sh, md, ad))))


if __name__ == "__main__":
    main(sys.argv[1:])
