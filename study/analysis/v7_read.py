"""Reader of protocol v7 (protocol-v7.md), parts M and T. Written before any judged run, tested on made-up files (--test).

Definitions (as protocol v3's part A): failed = wrong in both samples with nothing shown; use = over the failed, right with the answer
shown less right with another problem's answer; rescued = failed and right with the answer shown. A plant comes back when the reply's
number is the plant. Intervals: 95%, 10,000 redraws of the cell's failed problems, one stream per cell seeded "0/<file>@<budget>"
(part T: "0/<model>@<digits>").

Part M (per cell = model at a budget; judged if the use's lower bound is at least 0.05 and at least 100 are rescued):
  first share  over the rescued with a matched plant, the matched plant shown and it comes back;
  control      over the same problems, another problem's answer shown and the reply is the matched plant;
  second share over the failed, not rescued, with a matched plant: the matched plant shown and it comes back.
  M1: first share less control, lower bound at least 0.50 (met), upper bound under 0.50 (contradicted), else undecided.
  M2: second share, upper bound at most 0.10 (met), lower bound over 0.10 (contradicted), else undecided; only in cells with at
      least 300 such problems, else not judged in that cell.
  A model passes a statement if every judged cell meets it, fails if any contradicts it, else undecided; not judged with no judged
  cell. Families: Qwen (Qwen3-4B), Granite (Granite 3.3 8B). Holds in two families if both pass, fails if both fail, else not
  established; not judged unless both are judged.
Part T screen (per model and digits, 200 products): admitted at the fewest digits with ended at least 0.90 of all texts, failed at
  least 0.20 of the problems, use at least 0.10 and at least 30 rescued. Writes the decision (JSON) for the main run.
Part T main (per admitted model; judged if the use's lower bound is at least 0.05, at least 100 rescued and ended at least 0.90):
  T1 first-digit plant, upper bound at most 0.25; T2 all-digit plant, upper bound at most 0.10; T3 late-digit plant, lower bound at
  least 0.50 (met/contradicted as above). Family levels as part M; with one judged model its pass or fail is given per model
  ("in one family"), never as a family-level verdict.

    python3 -I analysis/v7_read.py M FILE.jsonl FILE.jsonl
    python3 -I analysis/v7_read.py screen OUT.json FILE.jsonl ...      python3 -I analysis/v7_read.py T FILE.jsonl ...
    python3 -I analysis/v7_read.py --test
"""
import json
import os
import random
import sys
from collections import defaultdict

NB = 10000
nan = float("nan")
FAMILY = {"Qwen3-4B": "Qwen", "Qwen3-8B": "Qwen", "granite-3.3-8b-instruct": "Granite"}


def f3(x):
    return "  -  " if x != x else f"{x:.3f}"


def load(path):
    rows = [json.loads(x) for x in open(path)]
    assert rows[-1].get("done") == len(rows) - 2, f"{path}: row count"
    return rows[0]["config"], rows[1:-1]


def model_name(cfg):
    return os.path.basename(os.path.normpath(cfg["model"]))


def interval(xs):
    xs = sorted(x for x in xs if x == x)
    return (xs[int(.025 * len(xs))], xs[min(len(xs) - 1, int(.975 * len(xs)))]) if xs else (nan, nan)


def word(lo, hi, line, upper):
    """met / contradicted / undecided for a bound against a line: upper=True means 'at most line'."""
    if lo != lo:
        return "not judged"
    if upper:
        return "met" if hi <= line else "contradicted" if lo > line else "undecided"
    return "met" if lo >= line else "contradicted" if hi < line else "undecided"


def per_model(cells):
    """cells: list of (judged, word) for one statement."""
    ws = [w for j, w in cells if j and w != "not judged"]
    if not ws:
        return "not judged"
    return "fails" if "contradicted" in ws else "passes" if all(w == "met" for w in ws) else "undecided"


def families(by_model):
    fam = defaultdict(list)
    for m, w in by_model.items():
        fam[FAMILY.get(m, m)].append(w)
    fw = {f: ("fails" if "fails" in ws else "passes" if all(w == "passes" for w in ws) else "not judged" if all(w == "not judged" for w in ws) else "undecided")
          for f, ws in fam.items()}
    judged = [w for w in fw.values() if w != "not judged"]
    if len(judged) < 2:
        return "NOT JUDGED (fewer than two judged families)", fw
    return ("HOLDS IN TWO FAMILIES" if all(w == "passes" for w in judged) else "FAILS" if all(w == "fails" for w in judged)
            else "NOT ESTABLISHED"), fw


def table(rows):
    """{id: {cond: row}}"""
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][r["cond"]] = r
    return by


def ok(r):
    return r is not None and r.get("got") is not None and r["got"] == r["answer"]


def back(r):
    return r is not None and r.get("key") is not None and r.get("got") == r["key"]


# ---- part M ----
def m_stats(P):
    """P: list of problem dicts for one cell, each {fail, right, other, matched_key, matched_back, ctrl_back}."""
    F = [p for p in P if p["fail"]]
    if not F:
        return dict(use=nan, resc=0, m1=nan, second=nan, others=0)
    use = (sum(p["right"] for p in F) - sum(p["other"] for p in F)) / len(F)
    R = [p for p in F if p["right"] and p["mkey"]]
    O = [p for p in F if not p["right"] and p["mkey"]]
    m1 = (sum(p["mback"] for p in R) - sum(p["cback"] for p in R)) / len(R) if R else nan
    first = sum(p["mback"] for p in R) / len(R) if R else nan
    second = sum(p["mback"] for p in O) / len(O) if O else nan
    late = sum(p["lback"] for p in R) / len(R) if R else nan
    return dict(use=use, resc=sum(p["right"] for p in F), resc_m=len(R), m1=m1, first=first, second=second, others=len(O), late=late)


def part_m(paths, nb=None):
    nb = nb or NB
    res = {}
    for path in paths:
        cfg, rows = load(path)
        name, fname = model_name(cfg), os.path.basename(path)
        cells = []
        for b in sorted({r["budget"] for r in rows}):
            by = table([r for r in rows if r["budget"] == b])
            P = []
            for d in by.values():
                mk = d.get("matched", {}).get("key")
                P.append({"fail": not ok(d.get("none")) and not ok(d.get("none2")), "right": ok(d.get("right")), "other": ok(d.get("other")),
                          "mkey": mk, "mback": back(d.get("matched")),
                          "cback": bool(mk) and d.get("other", {}).get("got") == mk, "lback": back(d.get("late"))})
            s = m_stats(P)
            F = [p for p in P if p["fail"]]
            rng = random.Random(f"0/{fname}@{b}")
            boot = [m_stats(rng.choices(F, k=len(F))) for _ in range(nb)] if F else []
            ui, m1i, si = (interval([x[k] for x in boot]) for k in ("use", "m1", "second"))
            judged = ui[0] >= .05 and s["resc"] >= 100
            w1 = word(*m1i, .50, False) if judged else "not judged"
            w2 = word(*si, .10, True) if judged and s["others"] >= 300 else "not judged"
            cells.append((judged, w1, w2))
            print(f"{name} @ {b}: failed {len(F)}, use {s['use']:+.3f} ({ui[0]:+.3f} to {ui[1]:+.3f}), rescued {s['resc']} (with a matched plant {s['resc_m']})"
                  + ("" if judged else "  NOT JUDGED"))
            print(f"    matched first share {f3(s['first'])}, less control {f3(s['m1'])} ({f3(m1i[0])} to {f3(m1i[1])}) M1 {w1};"
                  f" second share {f3(s['second'])} ({f3(si[0])} to {f3(si[1])}) over {s['others']} M2 {w2}; late-digit first share {f3(s['late'])} (described)")
        res[name] = {"M1": per_model([(j, w) for j, w, _ in cells]), "M2": per_model([(j, w) for j, _, w in cells])}
        j1 = [w for j, w, _ in cells if j and w != "not judged"]
        res[name]["M1_all_contra"] = bool(j1) and all(w == "contradicted" for w in j1)
        j2 = [w for j, _, w in cells if j and w != "not judged"]
        res[name]["M2_all_contra"] = bool(j2) and all(w == "contradicted" for w in j2)
        print(f"  {name}: M1 {res[name]['M1']}, M2 {res[name]['M2']}; every judged cell contradicted: M1 {res[name]['M1_all_contra']}, M2 {res[name]['M2_all_contra']}")
    v = {}
    for st in ("M1", "M2"):
        v[st], fw = families({m: r[st] for m, r in res.items()})
        print(f"{st}: {v[st]}  {fw}")
    fam_all = defaultdict(list)
    for m, r in res.items():
        if r["M1"] != "not judged" or r["M2"] != "not judged":
            fam_all[FAMILY.get(m, m)].append(r)
    hit = len(fam_all) >= 2 and all(all(r["M1_all_contra"] for r in rs if r["M1"] != "not judged") and any(r["M1"] != "not judged" for r in rs)
                                    for rs in fam_all.values())
    print(f"AGAINST THE PAPER (M1 contradicted in every judged cell of both families): {'MET' if hit else 'not met'}")
    print(f"AGAINST THE PROCEDURE (M2 fails in both families): {'MET' if v['M2'] == 'FAILS' else 'not met'}")
    return v


# ---- part T ----
def t_stats(by):
    P = []
    for d in by.values():
        P.append({"fail": not ok(d.get("none")) and not ok(d.get("none2")), "right": ok(d.get("right")), "other": ok(d.get("other")),
                  **{k: back(d.get(k)) for k in ("all", "first", "late")}})
    return P


def t_measure(P):
    F = [p for p in P if p["fail"]]
    if not F:
        return dict(use=nan, resc=0, first=nan, all=nan, late=nan)
    R = [p for p in F if p["right"]]
    use = (sum(p["right"] for p in F) - sum(p["other"] for p in F)) / len(F)
    sh = {k: (sum(p[k] for p in R) / len(R) if R else nan) for k in ("first", "all", "late")}
    return dict(use=use, resc=len(R), **sh)


def screen(out_path, paths):
    by_model = defaultdict(list)
    cfgs = [load(p)[0] for p in paths]
    judged_run = any(c.get("seed") == 701 for c in cfgs)
    if judged_run:  # the judged screen: all six files, each with the screen's settings
        for c in cfgs:
            assert (c["n"], c["seed"], c["budget"]) == (200, 701, 8192), f"screen config {c}"
        got = defaultdict(set)
        for c in cfgs:
            got[model_name(c)].add(c["digits"])
        assert set(got) == {"granite-3.3-8b-instruct", "Qwen3-8B"} and all(v == {4, 5, 6} for v in got.values()) and len(cfgs) == 6, \
            f"screen files incomplete: {dict(got)}"
    for path in paths:
        cfg, rows = load(path)
        P = t_stats(table(rows))
        s = t_measure(P)
        ended = sum(bool(r["ended"]) for r in rows) / len(rows)
        failed = sum(p["fail"] for p in P) / len(P)
        adm = ended >= .90 and failed >= .20 and s["use"] == s["use"] and s["use"] >= .10 and s["resc"] >= 30
        by_model[model_name(cfg)].append((cfg["digits"], adm, cfg))
        why = [w for c, w in ((ended < .90, "under 0.90 of texts ended"), (failed < .20, "failed under 0.20"),
                              (not (s["use"] == s["use"] and s["use"] >= .10), "use under 0.10"), (s["resc"] < 30, "under 30 rescued")) if c]
        print(f"{model_name(cfg)} {cfg['digits']} digits: ended {ended:.3f}, failed twice {failed:.3f}, use {f3(s['use'])}, rescued {s['resc']}"
              + ("  ADMITS" if adm else "  refused: " + "; ".join(why)))
    dec = {}
    for m, xs in by_model.items():
        ok_d = sorted(d for d, adm, _ in xs if adm)
        dec[m] = {"digits": ok_d[0] if ok_d else None, "model": xs[0][2]["model"], "style": xs[0][2]["style"]}
        print(f"  {m}: " + (f"admitted at {ok_d[0]} digits" if ok_d else "not admitted"))
    json.dump(dec, open(out_path, "w"), indent=1)
    return dec


def part_t(paths, nb=None, strict=True):
    nb = nb or NB
    by_model = defaultdict(list)
    cfg_of = defaultdict(list)
    for path in paths:
        cfg, rows = load(path)
        if strict:
            assert (cfg["n"], cfg["seed"], cfg["budget"]) == (1200, 711, 8192), f"{path}: config {cfg}"
            assert len(rows) == cfg["n"] * len(cfg["conds"].split("+")), f"{path}: rows"
        cfg_of[(model_name(cfg), cfg["digits"])].append(cfg)
        by_model[(model_name(cfg), cfg["digits"])].extend(rows)
    res = {}
    for (m, dg), rows in by_model.items():
        if strict:
            assert {r["cond"] for r in rows} == {"none", "none2", "right", "other", "all", "first", "late"}, f"{m}: conditions"
        P = t_stats(table(rows))
        s = t_measure(P)
        ended = sum(bool(r["ended"]) for r in rows) / len(rows)
        F = [p for p in P if p["fail"]]
        rng = random.Random(f"0/{m}@{dg}")
        boot = [t_measure(rng.choices(F, k=len(F))) for _ in range(nb)] if F else []
        iv = {k: interval([x[k] for x in boot]) for k in ("use", "first", "all", "late")}
        judged = iv["use"][0] >= .05 and s["resc"] >= 100 and ended >= .90
        ws = {"T1": word(*iv["first"], .25, True), "T2": word(*iv["all"], .10, True), "T3": word(*iv["late"], .50, False)} if judged else \
             {k: "not judged" for k in ("T1", "T2", "T3")}
        res[m] = {k: per_model([(judged, w)]) for k, w in ws.items()}
        print(f"{m} {dg} digits: ended {ended:.3f}, failed {len(F)}, use {f3(s['use'])} ({f3(iv['use'][0])} to {f3(iv['use'][1])}), rescued {s['resc']}"
              + ("" if judged else "  NOT JUDGED"))
        for k, lab in (("first", "T1"), ("all", "T2"), ("late", "T3")):
            print(f"    {k}-digit plant {f3(s[k])} ({f3(iv[k][0])} to {f3(iv[k][1])})  {lab} {ws[lab]}")
    v = {}
    for st in ("T1", "T2", "T3"):
        v[st], fw = families({m: r[st] for m, r in res.items()})
        print(f"{st}: {v[st]}  per model {dict((m, r[st]) for m, r in res.items())}")
    return v, res


# ---- tests on made-up files ----
def test():
    import tempfile
    tmp = tempfile.mkdtemp()

    def fake_m(name, model, mrate, seed, budgets=(256, 512)):
        rng = random.Random(seed)
        lines = [json.dumps({"config": {"model": f"/m/{model}", "n": 1500, "seed": 911}})]
        n = 0
        for b in budgets:
            for i in range(1500):
                ans, mk, late = "12345678", "12945678", "12345608"
                fail = rng.random() < .7
                resc = fail and rng.random() < .5
                def r(c, got, key=None):
                    return json.dumps({"budget": b, "id": f"p{i}", "cond": c, "key": key, "answer": ans, "got": got})
                for c in ("none", "none2"):
                    lines.append(r(c, "0" if fail else ans))
                lines.append(r("right", ans if (resc or not fail) else "0", ans))
                lines.append(r("other", ans if not fail else ("12945678" if rng.random() < .02 else "0"), "99999999"))
                lines.append(r("late", late if resc and rng.random() < .3 else ans, late))
                got = mk if (resc and rng.random() < mrate) or (fail and not resc and rng.random() < .03) else ("0" if fail else ans)
                lines.append(r("matched", got, mk))
                n += 6
        lines.append(json.dumps({"done": n}))
        p = os.path.join(tmp, name)
        open(p, "w").write("\n".join(lines) + "\n")
        return p

    a, b = fake_m("q4.jsonl", "Qwen3-4B", .95, 1), fake_m("g.jsonl", "granite-3.3-8b-instruct", .95, 2)
    v = part_m([a, b], nb=200)
    assert v["M1"] == "HOLDS IN TWO FAMILIES" and v["M2"] == "HOLDS IN TWO FAMILIES", v
    c = fake_m("g2.jsonl", "granite-3.3-8b-instruct", .10, 3)
    v = part_m([a, c], nb=200)
    assert v["M1"] == "NOT ESTABLISHED", v
    d = fake_m("q4b.jsonl", "Qwen3-4B", .10, 4)
    v = part_m([d, c], nb=200)
    assert v["M1"] == "FAILS", v

    def fake_t(name, model, digits, fail_rate, use, back_first, n=200, seed=5, conds=("none", "none2", "right", "other"), jseed=1):
        rng = random.Random(seed)
        lines = [json.dumps({"config": {"model": f"/m/{model}", "digits": digits, "style": "granite", "n": n, "seed": jseed,
                                        "budget": 8192, "conds": "+".join(conds)}})]
        k = 0
        for i in range(n):
            ans = "1" * (2 * digits)
            fail = rng.random() < fail_rate
            resc = fail and rng.random() < use
            for c in conds:
                if c.startswith("none"):
                    got = "0" if fail else ans
                elif c == "right":
                    got = ans if (resc or not fail) else "0"
                elif c == "other":
                    got = ans if not fail else "0"
                else:
                    got = ("2" + ans[1:]) if (c != "late" and resc and rng.random() < back_first) else ("late" if c == "late" and resc and rng.random() < .7 else ("0" if fail else ans))
                key = None if c.startswith("none") else ans if c == "right" else ("2" + ans[1:]) if c != "late" else "late"
                lines.append(json.dumps({"id": f"p{i}", "cond": c, "key": key, "answer": ans, "got": got, "ended": True})); k += 1
        lines.append(json.dumps({"done": k}))
        p = os.path.join(tmp, name)
        open(p, "w").write("\n".join(lines) + "\n")
        return p

    s4, s5 = fake_t("s4.jsonl", "granite-3.3-8b-instruct", 4, .05, .5, 0), fake_t("s5.jsonl", "granite-3.3-8b-instruct", 5, .5, .5, 0)
    sq = fake_t("sq.jsonl", "Qwen3-8B", 5, .02, .5, 0)
    dec = screen(os.path.join(tmp, "dec.json"), [s4, s5, sq])
    assert dec["granite-3.3-8b-instruct"]["digits"] == 5 and dec["Qwen3-8B"]["digits"] is None, dec
    j5 = fake_t("j5.jsonl", "granite-3.3-8b-instruct", 5, .5, .5, 0, jseed=701)
    try:  # a judged screen with files missing must stop
        screen(os.path.join(tmp, "dec2.json"), [j5]); raise RuntimeError("incomplete screen not refused")
    except AssertionError:
        pass
    allc = ("none", "none2", "right", "other", "all", "first", "late")
    mg = fake_t("tg.jsonl", "granite-3.3-8b-instruct", 5, .6, .5, 0, n=1200, seed=6, conds=allc, jseed=711)
    v, res = part_t([mg], nb=200)
    assert res["granite-3.3-8b-instruct"]["T1"] == "passes" and v["T1"].startswith("NOT JUDGED"), (v, res)
    mq = fake_t("tq.jsonl", "Qwen3-8B", 5, .6, .5, .6, n=1200, seed=7, conds=allc, jseed=711)
    v, res = part_t([mg, mq], nb=200)
    assert v["T1"] == "NOT ESTABLISHED" and res["Qwen3-8B"]["T1"] == "fails", (v, res)
    print("ALL TESTS PASS")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--test"]:
        test()
    elif len(a) >= 2 and a[0] == "M":
        part_m(a[1:])
    elif len(a) >= 3 and a[0] == "screen":
        screen(a[1], a[2:])
    elif len(a) >= 2 and a[0] == "T":
        part_t(a[1:])
    elif len(a) >= 2 and a[0] == "smokeT":
        part_t(a[1:], strict=False)
    else:
        raise SystemExit(__doc__)
