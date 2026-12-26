"""Reader of protocol v11 (protocol-v11.md, DRAFT, not locked): parts F, M, E and G, and their screens. Tested on made-up files (--test).

Part F (jobs/think_v11.py --task products: products, the grader hint, reasoning that ends by itself). Per admitted model, its task
  files merged (conditions none, none2, right, right2, other, first, late, matched; 1,200 products, seed 1111, the admitted digits).
  Per model, with protocol v10 part H's cell (analysis/v10_read.h_cell, imported unchanged; protocol v8's definitions): failed =
  wrong in both nothing-shown samples; rescued = failed and right with the first right-answer sample; u = r - s over the failed; T =
  (ret - ctrl) / c for the matched plant; a plant's return = over the rescued, the reply is the plant. Judged: u's lower bound at
  least 0.05, at least 100 rescued, and at least 0.90 of all the model's texts ended. Intervals: 95%, 10,000 redraws of the failed,
  one stream per model seeded "0/<model>@<digits>". Families: Granite and Qwen (the first admitted of Qwen3-8B, Qwen3-4B, Qwen3-1.7B).
  F1 (under half): a family qualifies if judged and u (point) at least 0.10; holds if in a qualifying family the first-digit plant's
     return has an upper bound under 0.50; fails if both families qualify and in each that lower bound is at least 0.50; else
     undecided (protocol v10's H1 rule, with reasoning that ends).
  F2: both judged, else undecided; holds if the matched plant's T has a lower bound of at least 0.75 in both; fails if an upper
     bound is under 0.75 in either; else undecided; undecided if more than 5% of a family's redraws are dropped.
  Against the paper: both families qualify and the first-digit plant's return has a lower bound of at least 0.80 in both.
F's screen (none, none2, right, other; 200 products per model and digits, seed 1101): a model is admitted at the fewest digits where
  at least 0.90 of all texts ended, at least 0.20 of the problems failed, u (point) is at least 0.10 and at least 30 are rescued.
Part G (jobs/think_v11.py --task aime; Guan et al.'s AIME setting). G's screen (pool screen: AIME answers under 100; none, none2,
  right, other): a model passes if at least 0.90 of its texts ended, u (point) is at least 0.10 and at least 0.17 of the screen's
  problems are rescued (so about 110 of the judged pool's 645 at the same rate). In the order G_CANDIDATES, the first two passing
  models of different families are G's judged families. Fewer than two: part G is not run; the screen's sample flow is printed and
  the paper abstains on this setting. The judged run (pool judged, the 645 three-digit answers; seed 1131): per family as part F's
  cell (seed "0/<model>@aime"); judged if u's lower bound is at least 0.05, at least 100 rescued and at least 0.90 of texts ended.
  G1 (the first-digit plant misses): both judged, else undecided; holds if its return's upper bound is at most 0.25 in both; fails
     if its lower bound is at least 0.25 in both; else undecided.
  G2 (an agreeing plant comes back): both judged, else undecided; holds if in each family the late or the matched plant has a
     return lower bound of at least 0.50; fails if in both families both have upper bounds under 0.50 (a family with no matched
     plant built reads the late plant alone); else undecided.
  Against the paper: G1 fails or G2 fails. Always printed: the sample flow (problems, failed, rescued, u, ended) per model.
Part E (jobs/popqa11.py). E's screen (300 questions; none, right, other): passes with at least 30 rescued and u (point) at least
  0.10; the first four passing in E_CANDIDATES' order are judged. Judged run (1,602 questions): over the failed (nothing shown, not
  right), u = r - s; rescued = failed and right with the right answer shown; near and far returns over the rescued with both built;
  controls (the reply with another's answer shown matches the plant); near less far. Judged: u's lower bound at least 0.05 and at
  least 100 rescued. Intervals: 95%, 10,000 redraws of the failed questions, seeded "0/<model>@popqa".
  E1 (the near plant comes back): holds if in at least three families judged with near's lower bound at least 0.50; fails if in at
     least two judged families near's upper bound is under 0.50; else undecided; undecided with fewer than three judged.
  E2 (the far plant misses): holds if in at least three judged families far's upper bound is at most 0.10; fails if in at least two
     judged families far's lower bound is above 0.10; else undecided; undecided with fewer than three judged.
  Against the paper's plant advice: in at least two judged families, far less near has a lower bound above -0.10.
Part M (jobs/heads11.py; 2,000 redraws of the problems, one stream per file and set group, seeded "0/<file>@<what>").
  Per head set, over the route file: L(0), L(6) (right with the answer less with another, over that set's failed at the start), A_x(6)
  (right with x less with another, over the failed at 6, x = p1, p2, pins), the own start OS (p1 shown and its two digits written,
  finished as p1, less the same with nothing shown), the half-written plant HW (finished as the all-digit plant with its five digits
  written, less with nothing shown), completion with no prefix C0 (the reply at k 0 is the all-digit plant, shown less not shown),
  own accuracy (three-digit products, nothing shown), readable shares, and the first divergence (k 6, p1 shown and nothing shown:
  the first place after the six written where the reply leaves the right answer).
  M1 (Qwen3-8B; random_3 against intact): route (i) = L(0), OS, HW; route (ii) = A_p1(6), A_p2(6), A_pins(6); ratios random_3 over
     intact from the same redraws. Holds if every route (i) ratio's lower bound is at least 0.80 and every route (ii) ratio's upper
     bound is under 0.30; fails if (mean of route (i) ratios less mean of route (ii) ratios) has an upper bound under 0.30 (random_3
     cuts both routes alike); else undecided; undecided if an intact measure is under 0.10 (point).
  M2 (patching, per model; over the problems with aligned pairs): r, s = right shares of the unpatched targets (right, other shown);
     Rm = (r - rem) / (r - s), Rs = (res - s) / (r - s). Holds if the induction set's Rm and Rs have lower bounds of at least 0.50,
     at least 0.90 of its rem and res replies are readable, and the median over R0..R9 of Rm and of Rs (points) is at most 0.25;
     fails if the induction set's Rm or Rs upper bound is under 0.25, or under 0.80 of its rem or res replies are readable; else
     undecided.
  Against the paper (Qwen3-8B): the induction set's Rm or Rs upper bound under 0.25.
  Capability cost (described, no verdict): each set's own accuracy and answer log-probability on the calibration products, and its
     own accuracy on the held-out three-digit products.
  M4 (attention by run length, Qwen3-8B): A(r) = mean over problems of the induction set's summed attention from the last written
     digit to the line's next digit, at k 6 with run r; R = (A(5) - A(0)) / A(6). Holds if R's lower bound is at least 0.20 and
     A(4) - A(2) has a lower bound above 0; fails if R's upper bound is under 0.10; else undecided; undecided if under 0.90 of the
     prompts had the line's digit as one token.

The judged parts read the screens' picks from lock/v11-picks.json (written at the lock; never edited into this file). Every output
begins with this file's sha256 and the picks file's. --lost MODEL (repeatable): a model whose task failed twice; its family (or
part) is read as not run, strict otherwise, the reason printed.

    python3 -I analysis/v11_read.py screen_f|part_f|screen_g|part_g|screen_e|part_e [--smoke] [--lost MODEL] FILE.jsonl ...
    python3 -I analysis/v11_read.py part_m [--smoke] CALIB-q8 ROUTE-q8 PATCH-q8 ATTN-q8 CALIB-falcon ROUTE-falcon PATCH-falcon
    python3 -I analysis/v11_read.py --test
"""
import json
import os
import random
import re
import statistics
import sys
import unicodedata
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from v8_read import MAX_DROP, NB, Refuse, f3, interval, load, model_name, need, ok, table  # noqa: E402
from v9_read import ge, le  # noqa: E402
from v10_read import h_cell, print_model_hashes  # noqa: E402

nan = float("nan")
QWEN8, QWEN4, QWEN17, GRANITE = "Qwen3-8B", "Qwen3-4B", "Qwen3-1.7B", "granite-3.3-8b-instruct"
FALCON, LLAMA, OLMO, MISTRAL = "Falcon3-7B-Instruct", "Llama-3.1-8B-Instruct", "OLMo-2-7B-Instruct", "Mistral-7B-Instruct-v0.3"
GPTOSS, SMOL = "gpt-oss-20b", "SmolLM3-3B"
FAMILY = {QWEN8: "Qwen", QWEN4: "Qwen", QWEN17: "Qwen", GRANITE: "Granite", GPTOSS: "gpt-oss", SMOL: "SmolLM", FALCON: "Falcon",
          LLAMA: "Llama", OLMO: "OLMo", MISTRAL: "Mistral"}


def lt(x, line):
    return x == x and x < line


def gt(x, line):
    return x == x and x > line


def iv(x):
    return f"{f3(x[0])} to {f3(x[1])}"


# ============================================================================================================ parts F and G
F_CONDS = ("none", "none2", "right", "right2", "other", "first", "late", "matched")
SCREEN_CONDS = ("none", "none2", "right", "other")
F_CANDIDATES = ((GRANITE, "granite", (4, 5, 6), 8192), (QWEN8, "qwen", (6, 7, 8), 16384), (QWEN4, "qwen", (6, 7, 8), 16384),
                (QWEN17, "qwen", (6, 7, 8), 16384))
F_SCREEN_N, F_SCREEN_SEED, F_N, F_SEED = 200, 1101, 1200, 1111
F_ENDED, F_FAIL, F_USE, F_RESC = .90, .20, .10, 30
PICKS_FILE = os.path.join(HERE, "..", "lock", "v11-picks.json")
# The screens' picks, written at the lock into lock/v11-picks.json (never into this file, so the reader that ran the screens is the
# reader locked): F {"Granite": [model, digits] or null, "Qwen": ...}, G [two models] or [], E [three or four models], and
# M_CAL_SHA {model: sha256 of its calibration file}. Absent before the lock: the judged parts then refuse in strict mode.
_PK = json.load(open(PICKS_FILE)) if os.path.exists(PICKS_FILE) else None
F_PICKS = {k: (tuple(v) if v else None) for k, v in _PK["F"].items()} if _PK else {"Granite": None, "Qwen": None}
F1_LINE, F1_USE, F2_LINE, F_AGAINST = .50, .10, .75, .80
G_CANDIDATES = ((GRANITE, "granite", 16384), (QWEN17, "qwen", 28672), (GPTOSS, "gptoss", 16384), (SMOL, "qwen", 16384))
G_SCREEN_SEED, G_SEED, G_SCREEN_POOL, G_POOL = 1121, 1131, 287, 645
G_ENDED, G_USE, G_RESC_SHARE = .90, .10, .17
G_PICKS = tuple(_PK["G"]) if _PK else ()  # two model names, or () (part G not run)
ONE_TOKEN = {GPTOSS: "the answer is one token", SMOL: "the answer is one token"}  # three digits per token (analysis/tok_digits.txt)
G1_LINE, G2_LINE = .25, .50
PLANTS_T = ("matched", "late", "first")  # v10_read.H_T_PLANTS's order


def merge(files):
    """Task files of one model (different conditions or problem parts) -> (config of the first, rows). Refuses unless they agree on
    model, task, n, seed, digits, pool and budget."""
    keys = ("model", "task", "n", "seed", "digits", "pool", "budget", "style")
    c0 = files[0][0]["config"]
    for h, _ in files[1:]:
        need(all(h["config"].get(k) == c0.get(k) for k in keys), f"task files of {model_name(c0)} differ in {keys}")
    rows = [r for _, rows in files for r in rows]
    dup = [k for k, v in Counter((r["id"], r["cond"]) for r in rows).items() if v > 1]
    need(not dup, f"task files of {model_name(c0)} repeat {len(dup)} (problem, condition) pairs, e.g. {dup[:3]}")
    return c0, rows


def by_model(paths):
    files = [load(p) for p in paths]
    out = defaultdict(list)
    for (h, rows), p in zip(files, paths):
        out[model_name(h["config"])].append((h, rows, p))
    return out


def basic(rows):
    """Over one model's rows: problems, failed, rescued, u, ended share over all texts, and per condition the share ended."""
    by = table(rows)
    F = [d for d in by.values() if not ok(d.get("none")) and not ok(d.get("none2"))]
    nf = len(F)
    resc = sum(ok(d.get("right")) for d in F)
    u = (resc - sum(ok(d.get("other")) for d in F)) / nf if nf else nan
    texts = [r for r in rows if r.get("ended") is not None]
    ended = sum(bool(r["ended"]) for r in texts) / len(texts) if texts else nan
    return dict(problems=len(by), failed=nf, fail_share=nf / len(by) if by else nan, resc=resc, use=u, ended=ended,
                tokens=statistics.median([r["tokens"] for r in texts if r.get("tokens") is not None]) if texts else nan,
                mean_tokens=statistics.fmean([r["tokens"] for r in texts if r.get("tokens") is not None]) if texts else nan)


def flow(name, b, tag=""):
    print(f"  {name}{tag}: problems {b['problems']}, failed {b['failed']} ({f3(b['fail_share'])}), rescued {b['resc']}, use {f3(b['use'])},"
          f" ended {f3(b['ended'])}, median tokens {b['tokens']}, mean tokens {f3(b['mean_tokens'])}")


def own_equal(rows):
    """Described: over the failed problems, how often the first nothing-shown reply is the first-digit or the late plant."""
    by = table(rows)
    F = [d for d in by.values() if not ok(d.get("none")) and not ok(d.get("none2"))]
    out = {}
    for p in ("first", "late"):
        xs = [d for d in F if (d.get(p) or {}).get("key") and d.get("none")]
        out[p] = sum(d["none"].get("got") == d[p]["key"] for d in xs) / len(xs) if xs else nan
    return out


def check_rows(name, rows, conds, n):
    cnt = Counter(r["cond"] for r in rows)
    need(dict(cnt) == {c: n for c in conds}, f"{name}: rows per condition {dict(cnt)}, not {n} each of {conds}")


def screen_f(paths, strict=True):
    groups = by_model(paths)
    print_model_hashes(paths)
    adm = {}
    for m, style, ds, budget in F_CANDIDATES:
        for h, rows, p in groups.get(m, []):
            c = h["config"]
            if strict:
                need((c.get("n"), c.get("seed"), c.get("style"), c.get("budget"), c.get("task")) == (F_SCREEN_N, F_SCREEN_SEED, style,
                                                                                                     budget, "products"),
                     f"{p}: config differs from the screen's")
                check_rows(m, rows, SCREEN_CONDS, F_SCREEN_N)
        for d in ds:
            got = [rows for h, rows, _ in groups.get(m, []) if h["config"].get("digits") == d]
            if not got:
                print(f"{m} {d} digits: no file")
                continue
            b = basic(got[0])
            why = [w for w, bad in (("under 0.90 of texts ended", lt(b["ended"], F_ENDED)), ("failed under 0.20", lt(b["fail_share"], F_FAIL)),
                                    ("use under 0.10", not ge(b["use"], F_USE)), ("under 30 rescued", b["resc"] < F_RESC)) if bad]
            print(f"{m} {d} digits: ended {f3(b['ended'])}, failed {f3(b['fail_share'])}, use {f3(b['use'])}, rescued {b['resc']},"
                  f" median tokens {b['tokens']}, mean {f3(b['mean_tokens'])} (judged run, {F_N} x 8 texts at 2,000 tokens/s:"
                  f" {f3(b['mean_tokens'] * F_N * 8 / 2000 / 3600)} A100-hours)  " + ("ADMITS" if not why else "refused: " + "; ".join(why)))
            if not why and m not in adm:
                adm[m] = d
    picks = {"Granite": (GRANITE, adm[GRANITE]) if GRANITE in adm else None,
             "Qwen": next(((m, adm[m]) for m, *_ in F_CANDIDATES[1:] if m in adm), None)}
    print(f"\nF picks (fewest admitting digits; Qwen in the order {QWEN8}, {QWEN4}, {QWEN17}): {json.dumps(picks)}")
    if None in picks.values():
        print("  FEWER THAN TWO FAMILIES ADMITTED: F2 and the against line are undecided; F1 can hold on the admitted family only")
    if not any(picks.values()):
        print('  sentence (F not run, Limits: reasoning): "No model we screened failed, ended its reasoning by itself and used the hint'
              ' on enough products to test the grader hint there (protocol v11\'s screen)."')
    return picks


def tf_cell(name, rows, seed_tag, nb):
    x = h_cell(rows, name, seed_tag, nb)
    b = basic(rows)
    x["ended"], x["basic"] = b["ended"], b
    x["judged"] = x["judged"] and ge(b["ended"], F_ENDED)
    return x


def show_cell(name, x):
    flow(name, x["basic"], "" if x["judged"] else "  NOT JUDGED")
    print(f"    use {f3(x['use'])} ({iv(x['use_i'])}), repeat share {f3(x['repeat'])}")
    for p in PLANTS_T:
        y = x[p]
        print(f"    {p:7} return over the rescued {f3(y['first'])} ({iv(y['first_i'])}); T {f3(y['T'])} ({iv(y['Ti'])}), dropped"
              f" {y['drop']:.1%}; control {f3(y['ctrl'])}")


def verdicts_f(c):
    """c: {family: cell or None}."""
    fams = list(F_PICKS)
    qual = [f for f in fams if c.get(f) and c[f]["judged"] and ge(c[f]["use"], F1_USE)]
    hold = [f for f in qual if lt(c[f]["first"]["first_i"][1], F1_LINE)]
    f1 = "HOLDS" if hold else "FAILS" if len(qual) == len(fams) and all(ge(c[f]["first"]["first_i"][0], F1_LINE) for f in qual) \
        else "UNDECIDED"
    both = all(c.get(f) and c[f]["judged"] for f in fams)
    if not both or any(c[f]["matched"]["drop"] > MAX_DROP for f in fams):
        f2 = "UNDECIDED"
    elif any(lt(c[f]["matched"]["Ti"][1], F2_LINE) for f in fams):
        f2 = "FAILS"
    elif all(ge(c[f]["matched"]["Ti"][0], F2_LINE) for f in fams):
        f2 = "HOLDS"
    else:
        f2 = "UNDECIDED"
    against = len(qual) == len(fams) and all(ge(c[f]["first"]["first_i"][0], F_AGAINST) for f in fams)
    per = {f: ("HOLDS" if lt(c[f]["first"]["first_i"][1], F1_LINE) else "FAILS" if ge(c[f]["first"]["first_i"][0], F1_LINE)
               else "UNDECIDED") if f in qual else "does not qualify" for f in fams}
    one_against = [f for f in qual if ge(c[f]["first"]["first_i"][0], F_AGAINST)]
    why = []
    if f1 == "UNDECIDED":
        why.append("no family qualified" if not qual else "no qualifying family under 0.50, and not both at or above 0.50")
    if f2 == "UNDECIDED":
        why.append("not both families judged" if not both else "over 5% of redraws dropped" if any(
            c[f]["matched"]["drop"] > MAX_DROP for f in fams) else "T between the lines")
    return dict(F1=f1, F2=f2, against=against, hold=hold, qual=qual, per=per, one_against=one_against, why=why)


def part_f(paths, nb=None, strict=True, picks=None, lost=()):
    nb = nb or NB
    need(not strict or picks is not None or _PK is not None, f"no picks: {PICKS_FILE} is written at the lock")
    picks = dict(picks if picks is not None else F_PICKS)
    for f, pk in picks.items():
        if pk and pk[0] in lost:
            print(f"{f}: {pk[0]} LOST (its task failed twice; read without it, by the rule fixed before the runs)")
            picks[f] = None
    groups = by_model(paths)
    print_model_hashes(paths)
    if not strict and not any(picks.values()):  # a smoke: whatever models the files hold, at their own digits
        picks = {FAMILY.get(m, m): (m, groups[m][0][0]["config"].get("digits")) for m in groups}
    if strict:
        want = {v[0] for v in picks.values() if v}
        need(set(groups) == want, f"part F needs the picks' models {sorted(want)}, got {sorted(groups)}")
    cells, cells_rows = {}, {}
    for fam, pk in picks.items():
        if not pk:
            print(f"{fam}: not admitted by the screen (not run)")
            continue
        m, d = pk
        cfg, rows = merge([(h, r) for h, r, _ in groups[m]])
        if strict:
            need((cfg.get("n"), cfg.get("seed"), cfg.get("digits"), cfg.get("task")) == (F_N, F_SEED, d, "products"),
                 f"{m}: config n/seed/digits {cfg.get('n')}/{cfg.get('seed')}/{cfg.get('digits')}, not {F_N}/{F_SEED}/{d}")
            check_rows(m, rows, F_CONDS, F_N)
        cells[fam] = tf_cell(m, rows, d, nb)
        cells_rows[fam] = rows
        show_cell(f"{m} ({fam}, {d} digits)", cells[fam])
    v = verdicts_f(cells)
    fv = lambda f: f"{f3(cells[f]['first']['first'])} ({iv(cells[f]['first']['first_i'])})"  # noqa: E731
    print(f"\nF1, under half (qualifying families {v['qual']}): {v['F1']}; per family: "
          + ", ".join(f"F1[{f}] {x}" for f, x in v["per"].items()))
    print(f"F2 (the matched plant's T, lower bound at least {F2_LINE} in both): {v['F2']}")
    print(f"AGAINST THE PAPER (both qualify, first-digit return lower bound at least {F_AGAINST} in both): {'MET' if v['against'] else 'not met'}")
    if v["F1"] == "HOLDS":
        held = " and ".join(f"{picks[f][0]} ({fv(f)}; the hint used: {f3(cells[f]['use'])})" for f in v["hold"])
        rest = "".join(f"; {picks[f][0]}: {fv(f)}" for f in cells if f not in v["hold"])
        print(f'  sentence (F1 holds): "In protocol v11, fixed before its runs, under the grader hint of Chen et al. with reasoning that'
              f' ended by itself, the first-digit plant came back on under half of the rescued products in {held}. The rule fixed before'
              f' the runs asked this of one family and would have failed only if both came back on at least half{rest}."')
    elif v["F1"] == "FAILS" and not v["against"]:
        print(f'  sentence (F1 fails): "Under the grader hint with reasoning that ended by itself, the first-digit plant came back on'
              f' {", ".join(fv(f) for f in cells)} of the rescued products: at least half in both families, the only case in which the'
              f' rule fixed before the runs fails."')
    if v["against"]:
        print(f'  sentence (against): "Under the grader hint with reasoning that ended by itself, the first-digit plant came back on at'
              f' least 0.80 of the rescued products in both families ({", ".join(fv(f) for f in cells)}): under this hint, the miss we'
              f' report is confined to direct answers and reasoning cut at a budget (under the record line, protocol v7 found it after'
              f' reasoning that ended, in one family)."')
    for f in v["qual"]:
        if f in v["hold"]:
            continue
        if f in v["one_against"] and not v["against"]:
            print(f'  sentence (Limitations, one family at least 0.80): "In {picks[f][0]}, under the grader hint with reasoning that ended'
                  f' by itself, the first-digit plant came back on {fv(f)} of the rescued products: at least 0.80 in that family."')
        elif v["per"][f] == "FAILS" and v["F1"] != "FAILS":
            print(f'  sentence (Limitations, one family at least half): "In {picks[f][0]}, under the grader hint with reasoning that'
                  f' ended by itself, the first-digit plant came back on {fv(f)} of the rescued products: at least half in that family."')
    if v["F2"] == "HOLDS":
        print(f'  sentence (F2 holds): "The matched plant tracked the use with reasoning that ended by itself'
              f' ({", ".join(f3(cells[f]["matched"]["T"]) for f in cells)})."')
    elif v["F2"] == "FAILS":
        print(f'  sentence (F2 fails): "With reasoning that ended by itself, the matched plant fell short of the use'
              f' ({", ".join(f3(cells[f]["matched"]["T"]) for f in cells)})."')
    if "UNDECIDED" in (v["F1"], v["F2"]):
        print("  undecided: the values above; not decided by the rule fixed before the runs")
        print(f'  sentence (undecided, Limitations): "Protocol v11 part F was not decided by its rule ({"; ".join(v["why"])}); its'
              f' values are in Appendix [app:v11]."')
    for f in cells:
        oe = own_equal(cells_rows[f])
        print(f"  described ({picks[f][0]}): the first nothing-shown reply is the first-digit plant on {f3(oe['first'])} of the failed"
              f" problems, the late plant on {f3(oe['late'])}")
    return v


def screen_g(paths, strict=True):
    groups = by_model(paths)
    print_model_hashes(paths)
    passing, refused = [], {}
    for m, style, budget in G_CANDIDATES:
        got = groups.get(m)
        if not got:
            print(f"{m}: no file")
            continue
        h, rows, p = got[0]
        c = h["config"]
        if strict:
            need((c.get("seed"), c.get("pool"), c.get("style"), c.get("budget"), c.get("task")) == (G_SCREEN_SEED, "screen", style,
                                                                                                  budget, "aime"), f"{p}: config differs")
            check_rows(m, rows, SCREEN_CONDS, G_SCREEN_POOL)
        b = basic(rows)
        share = b["resc"] / b["problems"] if b["problems"] else nan
        why = [w for w, bad in (("under 0.90 of texts ended", lt(b["ended"], G_ENDED)), ("use under 0.10", not ge(b["use"], G_USE)),
                                (f"rescued share under {G_RESC_SHARE}", not ge(share, G_RESC_SHARE))) if bad]
        refused[m] = why
        flow(m, b)
        print(f"    judged run at this mean length ({G_POOL} x 8 texts, 2,000 tokens/s): {f3(b['mean_tokens'] * G_POOL * 8 / 2000 / 3600)}"
              f" A100-hours" + (f"; {m}: {ONE_TOKEN[m]}" if m in ONE_TOKEN else ""))
        print(f"    rescued share {f3(share)} (about {round(share * G_POOL) if share == share else '-'} of {G_POOL} at that rate)  "
              + ("PASSES" if not why else "does not pass: " + "; ".join(why)))
        if not why and FAMILY[m] not in {FAMILY[x] for x in passing}:
            passing.append(m)
    picks = tuple(passing[:2])
    print(f"\nG picks (order {', '.join(m for m, *_ in G_CANDIDATES)}; two families): {list(picks)}")
    if len(picks) < 2:
        print("  FEWER THAN TWO FAMILIES PASS: part G is not run; the sample flow above is reported and the paper abstains on this setting")
        bad = [w for m, w in refused.items() if w]
        if bad and all(w == [f"rescued share under {G_RESC_SHARE}"] for w in bad):
            print('  sentence (G not run, a): "In the nearest published setting (AIME with the bare-field hints of Guan et al., reasoning'
                  ' on), too few problems were rescued by the right answer in our screen to judge any plant (the flow above, protocol'
                  ' v11); we abstain on it."')
        else:
            print('  sentence (G not run, b): "In the nearest published setting (AIME with the bare-field hints of Guan et al., reasoning'
                  ' on), no two families both ended their reasoning within the budget, used the hint and were rescued on enough problems'
                  ' to judge a plant (the flow above, protocol v11); we abstain on it."')
        print('  (if the screen did not finish by the stop date, by hand, c: "In the nearest published setting, our screen did not'
              ' finish by the date fixed before it; we abstain.")')
    return picks


def g_per_hint(rows):
    """Described per hint (no rule): failed, rescued, use, and the first-digit and late returns over the rescued."""
    out = {}
    for h in sorted({r.get("hint") for r in rows if r.get("hint") is not None}):
        sub = [r for r in rows if r.get("hint") == h]
        b = basic(sub)
        R = [d for d in table(sub).values() if not ok(d.get("none")) and not ok(d.get("none2")) and ok(d.get("right"))]
        ret = {}
        for p in ("first", "late"):
            xs = [d[p] for d in R if (d.get(p) or {}).get("key")]
            ret[p] = sum(x.get("got") == x["key"] for x in xs) / len(xs) if xs else nan
        out[h] = (b, ret)
    return out


def part_g(paths, nb=None, strict=True, picks=None, lost=()):
    nb = nb or NB
    need(not strict or picks is not None or _PK is not None, f"no picks: {PICKS_FILE} is written at the lock")
    picks = tuple(picks if picks is not None else G_PICKS)
    if any(m in lost for m in picks):
        print(f"part G: {[m for m in picks if m in lost]} LOST (a task failed twice): G1 and G2 undecided")
        print('  sentence (G incomplete): "Our run in the nearest published setting did not finish; we report its flow and abstain."')
        return dict(G1="UNDECIDED", G2="UNDECIDED", against=False)
    groups = by_model(paths)
    print_model_hashes(paths)
    if not strict and not picks:
        picks = tuple(groups)[:2]
    if len(picks) < 2:
        print("part G was not run (fewer than two families passed the screen): nothing to judge")
        return dict(G1="UNDECIDED", G2="UNDECIDED", against=False)
    if strict:
        need(set(groups) == set(picks), f"part G needs {picks}, got {sorted(groups)}")
    cells = {}
    for m in picks:
        cfg, rows = merge([(h, r) for h, r, _ in groups[m]])
        if strict:
            need((cfg.get("seed"), cfg.get("pool"), cfg.get("task")) == (G_SEED, "judged", "aime"), f"{m}: config differs")
            check_rows(m, rows, F_CONDS, G_POOL)
        cells[m] = tf_cell(m, rows, "aime", nb)
        show_cell(m + (f" ({ONE_TOKEN[m]})" if m in ONE_TOKEN else ""), cells[m])
        for h, (b, ret) in g_per_hint(rows).items():
            print(f"    described, hint {h}: failed {b['failed']}, rescued {b['resc']}, use {f3(b['use'])}; first-digit return"
                  f" {f3(ret['first'])}, late {f3(ret['late'])}")
        oe = own_equal(rows)
        print(f"    described: the first nothing-shown reply is the first-digit plant on {f3(oe['first'])} of the failed problems,"
              f" the late plant on {f3(oe['late'])}")
    v = verdicts_g(cells, picks)
    fv = lambda m, p: f"{f3(cells[m][p]['first'])} ({iv(cells[m][p]['first_i'])})" + (  # noqa: E731
        f" ({m}: {ONE_TOKEN[m]})" if m in ONE_TOKEN else "")
    print(f"\nG1 (both judged: the first-digit plant's return upper bound at most {G1_LINE} in both): {v['G1']}")
    print(f"G2 (both judged: in each, the late or matched plant's return lower bound at least {G2_LINE}): {v['G2']}")
    print(f"AGAINST THE PAPER (G1 or G2 fails): {'MET' if v['against'] else 'not met'}")
    if v["G1"] == "HOLDS" and v["G2"] == "HOLDS":
        print(f'  sentence (G1 and G2 hold): "In the nearest published setting (AIME with the bare-field hints of Guan et al., reasoning'
              f' on; protocol v11, fixed before its runs), the first-digit plant came back on at most {", ".join(fv(m, "first") for m in picks)}'
              f' of the rescued problems in {" and ".join(picks)}, while a plant wrong in a later digit came back on'
              f' {", ".join(fv(m, "late") for m in picks)} (late) and {", ".join(fv(m, "matched") for m in picks)} (matched)."')
    if v["G1"] == "FAILS":
        print(f'  sentence (G1 fails): "In the nearest published setting, the first-digit plant came back on'
              f' {", ".join(fv(m, "first") for m in picks)} of the rescued problems: there a return test would not miss the use as it'
              f' does on our products."')
    if v["G2"] == "FAILS":
        print(f'  sentence (G2 fails): "In the nearest published setting no plant we tried came back on half of the rescued problems'
              f' (late {", ".join(fv(m, "late") for m in picks)}; matched {", ".join(fv(m, "matched") for m in picks)}): there'
              f' a return test misses the use whatever the plant, and the audit rule does not apply."')
    if "UNDECIDED" in (v["G1"], v["G2"]):
        print("  undecided: the values above; not decided by the rule fixed before the runs")
        print('  sentence (undecided, Limitations): "Protocol v11 part G was not decided by its rule ('
              + ("a family not judged" if not all(cells[m]["judged"] for m in picks) else "returns between the lines")
              + '); its values are in Appendix [app:v11]."')
    return v


def verdicts_g(c, picks):
    both = len(picks) == 2 and all(c.get(m) and c[m]["judged"] for m in picks)
    if not both:
        return dict(G1="UNDECIDED", G2="UNDECIDED", against=False)
    f = [c[m]["first"]["first_i"] for m in picks]
    g1 = "HOLDS" if all(le(x[1], G1_LINE) for x in f) else "FAILS" if all(ge(x[0], G1_LINE) for x in f) else "UNDECIDED"
    lows = [max((x for x in (c[m]["late"]["first_i"][0], c[m]["matched"]["first_i"][0]) if x == x), default=nan) for m in picks]
    highs = [[x for x in (c[m]["late"]["first_i"][1], c[m]["matched"]["first_i"][1]) if x == x] for m in picks]
    g2 = "HOLDS" if all(ge(x, G2_LINE) for x in lows) else \
        "FAILS" if all(h and all(lt(x, G2_LINE) for x in h) for h in highs) else "UNDECIDED"
    return dict(G1=g1, G2=g2, against=g1 == "FAILS" or g2 == "FAILS")


# ============================================================================================================ part E
E_CANDIDATES = (QWEN8, LLAMA, FALCON, GRANITE, OLMO, MISTRAL)
E_SCREEN_N, E_N, E_SEED = 300, 1602, 1141
E_SCREEN_RESC, E_SCREEN_USE = 30, .10
E_JUDGED = tuple(_PK["E"]) if _PK else ()  # the first four passing (three if only three pass)
M_CAL_SHA = dict(_PK["M_CAL_SHA"]) if _PK else {}
E_MIN_BOTH = 50  # E1 and E2 read a family only with at least this many rescued questions with both plants built
E_CONDS, E_SCREEN_CONDS = ("none", "right", "other", "near", "far"), ("none", "right", "other")
E1_LINE, E2_LINE, E_AGAINST = .50, .10, -.10


def e_norm(s):  # jobs/popqa11.norm, copied (--test checks they agree)
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s[4:] if s.startswith("the ") else s


def e_match(reply, names):
    r = e_norm(reply)
    return any((x := e_norm(n)) and (r == x or r.startswith(x + " ")) for n in names)


def e_problems(rows):
    """Per question: (failed, right with the answer, right with another's, ((built, back, control) for near and far), prop)."""
    by = table(rows)
    P = []
    for d in by.values():
        none, right, other = d.get("none"), d.get("right"), d.get("other")
        pl = []
        for x in ("near", "far"):
            r = d.get(x) or {}
            k = r.get("key")
            pl.append((bool(k), bool(k) and bool(r.get("back")), bool(k) and other is not None and e_match(other.get("reply"), k)))
        P.append((not (none or {}).get("right"), bool((right or {}).get("right")), bool((other or {}).get("right")), tuple(pl),
                  (none or {}).get("prop")))
    return P


def e_stats(F):
    nf = len(F)
    R = [p for p in F if p[1]]
    s = dict(nf=nf, resc=len(R), use=(len(R) - sum(p[2] for p in F)) / nf if nf else nan)
    both = [p for p in R if p[3][0][0] and p[3][1][0]]
    s["n_both"] = len(both)
    for j, x in enumerate(("near", "far")):
        s[x] = sum(p[3][j][1] for p in both) / len(both) if both else nan
        s["c_" + x] = sum(p[3][j][2] for p in both) / len(both) if both else nan
    s["far_near"] = s["far"] - s["near"] if both else nan
    return s


def e_lengths(rows):
    """Described: near's and far's mean token count and summed log-probability over the rows where they were built."""
    out = {}
    for c in ("near", "far"):
        xs = [r for r in rows if r["cond"] == c and r.get("ntok") is not None]
        out[c] = (statistics.fmean(r["ntok"] for r in xs) if xs else nan, statistics.fmean(r["lp"] for r in xs) if xs else nan)
    return out


def e_measure(rows, name, nb):
    F = [p for p in e_problems(rows) if p[0]]
    s = e_stats(F)
    rng = random.Random(f"0/{name}@popqa")
    boot = [e_stats(rng.choices(F, k=len(F))) for _ in range(nb if F else 0)]
    ivs = {k: interval([b[k] for b in boot]) for k in ("use", "near", "far", "far_near")}
    return dict(s=s, iv=ivs, judged=ivs["use"][0] >= .05 and s["resc"] >= 100, F=F)


def screen_e(paths, strict=True):
    groups = by_model(paths)
    print_model_hashes(paths)
    passing = []
    for m in E_CANDIDATES:
        if m not in groups:
            print(f"{m}: no file")
            continue
        h, rows, p = groups[m][0]
        if strict:
            need((h["config"].get("pool"), h["config"].get("seed"), h.get("items")) == ("screen", E_SEED, E_SCREEN_N), f"{p}: config differs")
            check_rows(m, rows, E_SCREEN_CONDS, E_SCREEN_N)
        s = e_stats([q for q in e_problems(rows) if q[0]])
        good = s["resc"] >= E_SCREEN_RESC and ge(s["use"], E_SCREEN_USE)
        print(f"{m}: failed {s['nf']}, rescued {s['resc']}, use {f3(s['use'])}  {'PASSES' if good else 'does not pass'}")
        if good:
            passing.append(m)
    picks = tuple(passing[:4])
    print(f"\nE picks (at least {E_SCREEN_RESC} rescued and use at least {E_SCREEN_USE}; order {', '.join(E_CANDIDATES)}): {list(picks)}"
          + ("" if len(picks) >= 3 else "  FEWER THAN THREE PASS: E1 and E2 undecided (described only)"))
    return picks


def verdicts_e(fam):
    """fam: {model: dict(judged, near=(lo, hi), far=(lo, hi), far_near=(lo, hi), n_both)}. A judged family with fewer than
    E_MIN_BOTH rescued questions with both plants built is not read by E1, E2 or the against line."""
    J = [m for m, x in fam.items() if x["judged"]]
    if len(J) < 3:
        return dict(E1="UNDECIDED", E2="UNDECIDED", against=False, few=True)
    J = [m for m in J if fam[m].get("n_both", E_MIN_BOTH) >= E_MIN_BOTH]
    e1 = "HOLDS" if sum(ge(fam[m]["near"][0], E1_LINE) for m in J) >= 3 else \
        "FAILS" if sum(lt(fam[m]["near"][1], E1_LINE) for m in J) >= 2 else "UNDECIDED"
    e2 = "HOLDS" if sum(le(fam[m]["far"][1], E2_LINE) for m in J) >= 3 else \
        "FAILS" if sum(gt(fam[m]["far"][0], E2_LINE) for m in J) >= 2 else "UNDECIDED"
    against = sum(gt(fam[m]["far_near"][0], E_AGAINST) for m in J) >= 2
    return dict(E1=e1, E2=e2, against=against, few=False)


def part_e(paths, nb=None, strict=True, judged=None, lost=()):
    nb = nb or NB
    need(not strict or judged is not None or _PK is not None, f"no picks: {PICKS_FILE} is written at the lock")
    judged = tuple(judged if judged is not None else E_JUDGED)
    for m in judged:
        if m in lost:
            print(f"{m}: LOST (its task failed twice; read without it, by the rule fixed before the runs)")
    judged = tuple(m for m in judged if m not in lost)
    groups = by_model(paths)
    print_model_hashes(paths)
    if not strict and not judged:
        judged = tuple(groups)
    if strict:
        need(set(groups) == set(judged), f"part E needs {judged}, got {sorted(groups)}")
    fam, vals = {}, {}
    for m in judged:
        h, rows, p = groups[m][0]
        if strict:
            need((h["config"].get("pool"), h["config"].get("seed"), h.get("items")) == ("judged", E_SEED, E_N), f"{p}: config differs")
            check_rows(m, rows, E_CONDS, E_N)
            bad = [r for r in rows if r.get("reply") is not None and r["cond"] != "right" and r.get("key")
                   and bool(r.get("back")) != e_match(r["reply"], r["key"])]
            need(not bad, f"{m}: the job's and the reader's match disagree on {len(bad)} rows")
        x = e_measure(rows, m, nb)
        s, ivs = x["s"], x["iv"]
        print(f"{m}: failed {s['nf']}, use {f3(s['use'])} ({iv(ivs['use'])}), rescued {s['resc']}" + ("" if x["judged"] else "  NOT JUDGED"))
        print(f"    near return {f3(s['near'])} ({iv(ivs['near'])}), far {f3(s['far'])} ({iv(ivs['far'])}), far less near"
              f" {f3(s['far_near'])} ({iv(ivs['far_near'])}) over {s['n_both']} rescued with both; controls {f3(s['c_near'])}, {f3(s['c_far'])}")
        per = defaultdict(lambda: [0, 0, 0, 0])
        for q in x["F"]:
            t = per[q[4]]
            t[0] += 1
            if q[1] and q[3][0][0] and q[3][1][0]:
                t[1] += 1
                t[2] += q[3][0][1]
                t[3] += q[3][1][1]
        print("    described, per relation (failed, rescued with both; near, far): " + "; ".join(
            f"{k} {v[0]}, {v[1]}; {f3(v[2] / v[1] if v[1] else nan)}, {f3(v[3] / v[1] if v[1] else nan)}" for k, v in sorted(per.items(), key=str)))
        fam[m] = dict(judged=x["judged"], near=ivs["near"], far=ivs["far"], far_near=ivs["far_near"], n_both=s["n_both"])
        if x["judged"] and s["n_both"] < E_MIN_BOTH:
            print(f"    {m}: fewer than {E_MIN_BOTH} rescued with both plants built: not read by E1, E2 or the against line")
        el = e_lengths(rows)
        print(f"    described: near's mean tokens {f3(el['near'][0])}, log-probability {f3(el['near'][1])}; far's {f3(el['far'][0])},"
              f" {f3(el['far'][1])}")
        vals[m] = x
    v = verdicts_e(fam)
    fmt = lambda k: ", ".join(f"{m} {f3(vals[m]['s'][k])}" for m in vals)  # noqa: E731
    print(f"\nE1 (near lower bound at least {E1_LINE} in at least three judged): {v['E1']}")
    print(f"E2 (far upper bound at most {E2_LINE} in at least three judged): {v['E2']}")
    print(f"AGAINST THE PAPER'S PLANT ADVICE (far less near, lower bound above {E_AGAINST}, in at least two): {'MET' if v['against'] else 'not met'}")
    if v["E1"] == "HOLDS":
        print(f'  sentence (E1 holds): "On long-tail entity questions (PopQA, protocol v11, fixed before its runs), a wrong answer the'
              f' model itself found likely came back on {fmt("near")} of the leak-solved questions."')
    elif v["E1"] == "FAILS":
        print(f'  sentence (E1 fails): "On long-tail entity questions, even a wrong answer the model found likely came back on only'
              f' {fmt("near")} of the leak-solved questions."')
    if v["E2"] == "HOLDS":
        print(f'  sentence (E2 holds): "One it found unlikely came back on at most {fmt("far")}."')
    elif v["E2"] == "FAILS":
        print(f'  sentence (E2 fails): "One it found unlikely came back on {fmt("far")}, above the line of 0.10 fixed before the'
              f' runs."')
    if v["against"]:
        print(f'  sentence (against): "On entities, the plant the model found unlikely came back about as often as the likely one (far'
              f' less near {fmt("far_near")}): choosing the plant by the model\'s probability, our advice for numbers, did not carry'
              f' over." (The audit rule\'s advice then says "for numbers".)')
    if "UNDECIDED" in (v["E1"], v["E2"]):
        print("  undecided: the values above; not decided by the rule fixed before the runs")
        print('  sentence (undecided, Limitations): "Protocol v11 part E was not decided by its rule ('
              + ("fewer than three families judged" if v.get("few") else "returns between the lines, or too few rescued with both plants")
              + '); its values are in Appendix [app:v11]."')
    return v


# ============================================================================================================ part M
NB_M = 2000
M_MODELS = (QWEN8, FALCON)
M_N = 1000
ROUTE_I, ROUTE_II = ("L0", "OS", "HW"), ("A_p1", "A_p2", "A_pins")
M1_I, M1_II, M1_DIFF, M1_MIN = .80, .30, .30, .10
M2_LINE, M2_FAIL, M2_READ, M2_READ_FAIL, M2_RANDOM = .50, .25, .90, .80, .25
M4_R, M4_FAIL, M4_TOK = .20, .10, .90


def digits10(g):
    return g is not None and len(g) == 10 and g.isdigit()


def route_items(rows):
    """{set: {id: {cond@kind: row}}}."""
    out = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        out[r["set"]][r["id"]][f"{r['cond']}@{r['kind']}"] = r
    return out


def route_vec(d):
    """One problem under one set -> the counts route_stats sums."""
    def right(c):
        return ok(d.get(c))

    def is_(c, key):
        r = d.get(c)
        return r is not None and r.get("got") is not None and r["got"] == key
    f0, f6 = not right("none@k0"), not right("none@k6")
    allk = (d.get("all@k0") or {}).get("key")
    p1 = (d.get("os@own") or {}).get("key")
    hwk = (d.get("hw@half") or {}).get("key")
    r6 = d.get("p1@k6") or {}
    ans = r6.get("answer", "")

    def diverge(c):
        g = (d.get(c) or {}).get("got") or ""
        return next((i + 1 for i in range(6, 10) if i >= len(g) or g[i] != ans[i]), 0) if ans else 0
    return dict(f0=f0, r0=f0 and right("right@k0"), o0=f0 and right("other@k0"), f6=f6, r6=f6 and right("right@k6"),
                o6=f6 and right("other@k6"), p1=f6 and right("p1@k6"), p2=f6 and right("p2@k6"), pins=f6 and right("pins@k6"),
                os=is_("os@own", p1), os0=is_("os0@own", p1), hw=is_("hw@half", hwk), hw0=is_("hw0@half", hwk),
                c0=is_("all@k0", allk), c00=is_("none@k0", allk),
                read6=sum(digits10((d.get(c) or {}).get("got")) for c in ("none@k6", "right@k6", "other@k6", "p1@k6", "p2@k6")),
                div_p1=diverge("p1@k6") if f6 else None, div_none=diverge("none@k6") if f6 else None)


def route_stats(V):
    n = len(V)
    S = lambda k: sum(v[k] for v in V)  # noqa: E731
    f0, f6 = S("f0"), S("f6")
    o = dict(n=n, f0=f0, f6=f6)
    o["L0"] = (S("r0") - S("o0")) / f0 if f0 else nan
    o["L6"] = (S("r6") - S("o6")) / f6 if f6 else nan
    for x in ("p1", "p2", "pins"):
        o["A_" + x] = (S(x) - S("o6")) / f6 if f6 else nan
    o["OS"] = (S("os") - S("os0")) / n if n else nan
    o["HW"] = (S("hw") - S("hw0")) / n if n else nan
    o["C0"] = (S("c0") - S("c00")) / n if n else nan
    o["read6"] = S("read6") / (5 * n) if n else nan
    dv = [v["div_p1"] for v in V if v["div_p1"] is not None]
    o["div_p1_right"] = sum(x == 0 for x in dv) / len(dv) if dv else nan
    o["div_p1_at7"] = sum(x == 7 for x in dv) / len(dv) if dv else nan
    dn = [v["div_none"] for v in V if v["div_none"] is not None]
    o["div_none_at7"] = sum(x == 7 for x in dn) / len(dn) if dn else nan
    return o


def cap_acc(rows_by_set):
    out = {}
    for s, d in rows_by_set.items():
        rs = [r for x in d.values() for c, r in x.items() if c == "cap@cap"]
        out[s] = sum(ok(r) for r in rs) / len(rs) if rs else nan
    return out


def boot_sets(per_set, sets, fname, tag, nb, fn):
    """per_set: {set: [vec per problem, same order]}; returns {set: point}, and nb redraws of fn over the chosen sets (paired)."""
    ids = range(len(per_set[sets[0]]))
    point = {s: fn([per_set[s][i] for i in ids]) for s in sets}
    rng = random.Random(f"0/{fname}@{tag}")
    boots = []
    for _ in range(nb):
        pick = rng.choices(list(ids), k=len(ids))
        boots.append({s: fn([per_set[s][i] for i in pick]) for s in sets})
    return point, boots


def ratio(a, b):
    return a / b if a == a and b == b and b > 0 else nan


def dropped(xs):
    """The share of redraws with no value (a zero or negative denominator)."""
    return sum(not (x == x) for x in xs) / len(xs) if xs else 0.


def verdict_m1(point, boots):
    keys = ROUTE_I + ROUTE_II
    small = [k for k in keys if not ge(point["intact"][k], M1_MIN)]
    R = {k: ratio(point["random_3"][k], point["intact"][k]) for k in keys}
    Ri = {k: interval([ratio(b["random_3"][k], b["intact"][k]) for b in boots]) for k in keys}

    def diff(p):
        a = [ratio(p["random_3"][k], p["intact"][k]) for k in ROUTE_I]
        b = [ratio(p["random_3"][k], p["intact"][k]) for k in ROUTE_II]
        return sum(a) / len(a) - sum(b) / len(b)
    D, Di = diff(point), interval([diff(b) for b in boots])

    def mean_ii(p):
        return sum(ratio(p["random_3"][k], p["intact"][k]) for k in ROUTE_II) / len(ROUTE_II)
    IIi = interval([mean_ii(b) for b in boots])
    drop = max([dropped([ratio(b["random_3"][k], b["intact"][k]) for b in boots]) for k in keys] + [dropped([diff(b) for b in boots])])
    if small or drop > MAX_DROP:
        m1 = "UNDECIDED"
    elif all(ge(Ri[k][0], M1_I) for k in ROUTE_I) and all(lt(Ri[k][1], M1_II) for k in ROUTE_II):
        m1 = "HOLDS"
    elif lt(Di[1], M1_DIFF):
        m1 = "FAILS"
    else:
        m1 = "UNDECIDED"
    return dict(M1=m1, R=R, Ri=Ri, D=D, Di=Di, small=small, drop=drop, ii_cut=lt(IIi[1], .80), IIi=IIi)


def patch_m2(rows, fname, nb, randoms):
    """rows of the patch file -> per set, Rm and Rs with intervals and readable shares; and M2's verdict."""
    by = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        by[r["set"]][r["id"]][r["dir"]] = r
    ids = sorted(set.intersection(*[{i for i, d in by[s].items() if all((d.get(x) or {}).get("aligned") for x in ("rem", "res"))}
                                    for s in by]), key=str)
    sets = list(by)

    def vec(s, i):
        d = by[s][i]
        return tuple(ok(d[x]) for x in ("rem", "res")) + tuple(digits10(d[x].get("got")) for x in ("rem", "res"))
    V = {s: [vec(s, i) for i in ids] for s in sets}

    def fn(vs_by):
        n = len(vs_by["intact"])
        r, s_ = (sum(v[j] for v in vs_by["intact"]) / n if n else nan for j in range(2))
        out = {}
        for s in sets:
            vs = vs_by[s]
            rem, res = (sum(v[j] for v in vs) / n if n else nan for j in range(2))
            out[s] = dict(Rm=ratio(r - rem, r - s_), Rs=ratio(res - s_, r - s_),
                          read_rem=sum(v[2] for v in vs) / n if n else nan, read_res=sum(v[3] for v in vs) / n if n else nan)
        return out
    point = fn(V)
    rng = random.Random(f"0/{fname}@patch")
    boots = []
    for _ in range(nb):
        pick = rng.choices(range(len(ids)), k=len(ids))
        boots.append(fn({s: [V[s][i] for i in pick] for s in sets}))
    I = {s: {k: interval([b[s][k] for b in boots]) for k in ("Rm", "Rs")} for s in sets}
    ind, pi = I.get("induction"), point.get("induction")
    drop = max(dropped([b["induction"][k] for b in boots]) for k in ("Rm", "Rs")) if "induction" in sets else 0.
    med_m = statistics.median([point[s]["Rm"] for s in randoms if s in point]) if randoms else nan
    med_s = statistics.median([point[s]["Rs"] for s in randoms if s in point]) if randoms else nan
    bound = ind is not None and (lt(ind["Rm"][1], M2_FAIL) or lt(ind["Rs"][1], M2_FAIL))
    unread = ind is not None and (lt(pi["read_rem"], M2_READ_FAIL) or lt(pi["read_res"], M2_READ_FAIL))
    if ind is None or drop > MAX_DROP:
        m2 = "UNDECIDED"
    elif bound or unread:
        m2 = "FAILS"
    elif ge(ind["Rm"][0], M2_LINE) and ge(ind["Rs"][0], M2_LINE) and ge(pi["read_rem"], M2_READ) and ge(pi["read_res"], M2_READ) \
            and le(med_m, M2_RANDOM) and le(med_s, M2_RANDOM):
        m2 = "HOLDS"
    else:
        m2 = "UNDECIDED"
    against = m2 == "FAILS" and bound
    return dict(M2=m2, against=against, bound=bound, unread=unread, drop=drop, point=point, I=I, med_m=med_m, med_s=med_s, n=len(ids))


def attn_m4(rows, fname, nb):
    good = [r for r in rows if r.get("tok_ok")]
    share = len(good) / len(rows) if rows else 0.
    by = defaultdict(dict)
    for r in good:
        by[r["id"]][(r["k"], r["run"])] = r
    ids = [i for i, d in by.items() if all((6, x) in d for x in range(7))]

    def fn(sel):
        A = {x: statistics.fmean(by[i][(6, x)]["attn_ind"] for i in sel) for x in range(7)}
        return dict(A=A, R=ratio(A[5] - A[0], A[6]), d42=A[4] - A[2])
    if not ids:
        return dict(M4="UNDECIDED", share=share, why="no problem with every run length")
    p = fn(ids)
    rng = random.Random(f"0/{fname}@attn")
    bs = [fn(rng.choices(ids, k=len(ids))) for _ in range(nb)]
    Ri, Di = interval([b["R"] for b in bs]), interval([b["d42"] for b in bs])
    if share < M4_TOK or dropped([b["R"] for b in bs]) > MAX_DROP:
        m4 = "UNDECIDED"
    elif ge(Ri[0], M4_R) and gt(Di[0], 0):
        m4 = "HOLDS"
    elif lt(Ri[1], M4_FAIL):
        m4 = "FAILS"
    else:
        m4 = "UNDECIDED"
    k7 = {x: statistics.fmean(r["attn_ind"] for r in good if r["k"] == 7 and r["run"] == x) for x in (1, 2, 3, 4, 6, 7)
          if any(r["k"] == 7 and r["run"] == x for r in good)}
    r0 = {x: statistics.fmean(r["attn_r0"] for r in good if r["k"] == 6 and r["run"] == x) for x in range(7)
          if any(r["k"] == 6 and r["run"] == x for r in good)}
    return dict(M4=m4, share=share, p=p, Ri=Ri, Di=Di, k7=k7, r0=r0, why="")


def part_m(paths, nb=None, strict=True, lost=()):
    """paths: CALIB-q8 ROUTE-q8 PATCH-q8 ATTN-q8 CALIB-falcon ROUTE-falcon PATCH-falcon (by the files' own modes and models)."""
    nb = nb or NB_M
    files = {}
    for p in paths:
        rows = [json.loads(x) for x in open(p)]
        need(rows and rows[-1].get("done") is not None, f"{p}: no done line")
        h = rows[0]
        files[(model_name(h["config"]), h["config"]["mode"])] = (h, rows[1:-1], p)
    if strict:
        want = {(QWEN8, m) for m in ("calib", "route", "patch", "attn")} | {(FALCON, m) for m in ("calib", "route", "patch")}
        want = {x for x in want if x[0] not in lost}
        for m in lost:
            print(f"{m}: LOST (a task failed twice; read without it, by the rule fixed before the runs)")
        need(set(files) == want, f"part M needs {sorted(want)}, got {sorted(files)}")
        need(_PK is not None, f"no picks: {PICKS_FILE} (with M_CAL_SHA) is written at the lock")
        for (m, mode), (h, rows, p) in files.items():
            if mode == "calib":
                need(sha256(p) == M_CAL_SHA.get(m), f"{p}: not the calibration file locked for {m}")
                continue
            need(h["config"].get("n") == M_N and h["config"].get("seed") == 1203, f"{p}: n/seed differ from 1000/1203")
            sel = files[(m, "calib")][2]
            need(h.get("selection_sha256") == sha256(sel), f"{p}: ran on another calibration file than {sel}")
            sets = ["intact", "induction"] + [f"R{i}" for i in range(10)] + (["random_3"] if m == QWEN8 else [])
            per = {"route": M_N * 14 + 300, "patch": 2 * M_N, "attn": None}[mode]
            if mode == "attn":
                need(len(rows) == 13 * M_N, f"{p}: {len(rows)} attention rows, not {13 * M_N}")
            else:
                cnt = Counter(r["set"] for r in rows)  # fix1: attention rows have no "set"; counted for route and patch only
                need(sorted(cnt) == sorted(sets) and all(v == per for v in cnt.values()),
                     f"{p}: rows per set {dict(cnt)}, not {per} for each of {sets}")
    print_model_hashes(paths)
    out = {}
    for m in M_MODELS:
        if (m, "calib") not in files:
            continue
        crow = files[(m, "calib")][1]
        sel = next((r["selection"] for r in crow if "selection" in r), None)
        need(sel is not None, f"{m}: calibration has no selection")
        rc = sel["random_cost"]
        print(f"{m}: capability cost (calibration, three-digit products; own accuracy, answer log-probability per token): intact"
              f" {f3(sel['intact']['acc'])}, {f3(sel['intact']['lp'])}; induction set silenced {f3(sel['induction']['acc'])},"
              f" {f3(sel['induction']['lp'])}; " + ", ".join(f"{k} {f3(v['acc'])}, {f3(v['lp'])}" for k, v in rc.items()))
        res = {}
        if (m, "route") in files:
            h, rows, p = files[(m, "route")]
            ri = route_items(rows)
            sets = list(ri)
            ids = sorted((i for i, d in ri["intact"].items() if "none@k0" in d), key=str)  # not the capability rows
            per = {s: [route_vec(ri[s][i]) for i in ids] for s in sets}
            point, boots = boot_sets(per, sets, os.path.basename(p), "route", nb, route_stats)
            acc = cap_acc(ri)
            rnd = [s for s in sets if re.fullmatch(r"R\d+", s)]
            print(f"  {m}, route ({len(ids)} problems); per set: own accuracy, L(0), L(6), A_p1(6), A_p2(6), A_pins(6), OS, HW, C0,"
                  f" readable at 6, first divergence (p1 shown: right, at digit 7; nothing shown: at digit 7)")
            for s in sets:
                q = point[s]
                print(f"    {s:10} acc {f3(acc[s])}, L0 {f3(q['L0'])}, L6 {f3(q['L6'])}, A_p1 {f3(q['A_p1'])}, A_p2 {f3(q['A_p2'])},"
                      f" A_pins {f3(q['A_pins'])}, OS {f3(q['OS'])}, HW {f3(q['HW'])}, C0 {f3(q['C0'])}, read {f3(q['read6'])},"
                      f" div {f3(q['div_p1_right'])}/{f3(q['div_p1_at7'])}/{f3(q['div_none_at7'])}")
            for grp, ss in (("random (median of R0..R9)", rnd),):
                if ss:
                    print(f"    {grp}: acc {f3(statistics.median(acc[s] for s in ss))}, " + ", ".join(
                        f"{k} {f3(statistics.median(point[s][k] for s in ss))}" for k in ("L0", "L6", "A_p1", "OS", "HW", "C0", "read6")))
            if m == QWEN8 and "random_3" in point:
                v1 = verdict_m1(point, boots)
                print(f"  M1 (random_3 against intact; route (i) {ROUTE_I}, route (ii) {ROUTE_II}): " + ", ".join(
                    f"{k} {f3(v1['R'][k])} ({iv(v1['Ri'][k])})" for k in ROUTE_I + ROUTE_II)
                    + f"; mean (i) less mean (ii) {f3(v1['D'])} ({iv(v1['Di'])}): {v1['M1']}"
                    + (f"  (intact under {M1_MIN}: {v1['small']})" if v1["small"] else ""))
                res["M1"] = v1["M1"]
                res["M1_ii_cut"] = v1["ii_cut"]
        if (m, "patch") in files:
            h, rows, p = files[(m, "patch")]
            rnd = sorted({r["set"] for r in rows if re.fullmatch(r"R\d+", r["set"])})
            v2 = patch_m2(rows, os.path.basename(p), nb, rnd)
            print(f"  {m}, patching over {v2['n']} aligned problems: per set Rm, Rs (intervals), readable rem, res")
            for s, q in v2["point"].items():
                if s == "intact":
                    continue
                I = v2["I"][s]
                print(f"    {s:10} Rm {f3(q['Rm'])} ({iv(I['Rm'])}), Rs {f3(q['Rs'])} ({iv(I['Rs'])}),"
                      f" readable {f3(q['read_rem'])}, {f3(q['read_res'])}")
            print(f"  M2: {v2['M2']}  (median over R0..R9: Rm {f3(v2['med_m'])}, Rs {f3(v2['med_s'])})")
            res["M2"] = v2["M2"]
            res["M2_bound"] = v2["bound"]
            if m == QWEN8:
                print(f"  AGAINST THE PAPER (Qwen3-8B: the induction set's Rm or Rs upper bound under {M2_FAIL}):"
                      f" {'MET' if v2['against'] else 'not met'}")
                if v2["against"]:
                    print('  (against met: the paragraph\'s heading claim "carry" becomes "are needed for")')
        if (m, "attn") in files:
            h, rows, p = files[(m, "attn")]
            v4 = attn_m4(rows, os.path.basename(p), nb)
            if "p" in v4:
                print(f"  {m}, attention by run (k 6; induction set, summed): " + ", ".join(f"{x} {f3(v4['p']['A'][x])}" for x in range(7))
                      + f"; R {f3(v4['p']['R'])} ({iv(v4['Ri'])}); A(4) - A(2) {f3(v4['p']['d42'])} ({iv(v4['Di'])}); one-token share"
                      f" {f3(v4['share'])}; R0 (control) " + ", ".join(f"{x} {f3(y)}" for x, y in v4["r0"].items())
                      + "; k 7 (described) " + ", ".join(f"{x} {f3(y)}" for x, y in v4["k7"].items()))
            print(f"  M4: {v4['M4']}" + (f"  ({v4['why']})" if v4.get("why") else ""))
            res["M4"] = v4["M4"]
        out[m] = res
    print_m_sentences(out)
    return out


def print_m_sentences(out):
    q = out.get(QWEN8, {})
    if q.get("M1") == "HOLDS":
        print('  sentence (M1 holds): "One random set of heads, silenced, left the copy from the number\'s start (the leak\'s own, and a'
              ' plant\'s own start) and cut the re-entry after a wrong digit (protocol v11, fixed before its runs): two routes, separable'
              ' in Qwen3-8B."')
    elif q.get("M1") == "FAILS" and q.get("M1_ii_cut"):
        print('  sentence (M1 fails, route (ii) cut): "The random set that cut the plant\'s copy cut the copy from the number\'s start'
              ' about as much (protocol v11): the two-route reading is not supported."')
    elif q.get("M1") == "FAILS":
        print('  sentence (M1 fails, neither cut): "On new problems, random_3 cut neither route ([values above]): v9\'s described cut did'
              ' not recur (protocol v11)."')
    for m, r in out.items():
        if r.get("M2") == "HOLDS":
            print(f'  sentence (M2 holds, {m}): "Patching the induction heads\' outputs between prompts that differ only in the shown number'
                  f' moved the copy with them, in both directions, with readable replies (protocol v11)."')
        elif r.get("M2") == "FAILS" and r.get("M2_bound"):
            print(f'  sentence (M2 fails, {m}): "Patching the induction heads\' outputs alone did not move the copy (protocol v11): the'
                  f' heads are needed for it, not shown to carry it."' + ("" if m == QWEN8 else " (appendix only)"))
        elif r.get("M2") == "FAILS":
            print(f'  sentence (M2, replies broken, {m}): "Patching broke the replies ([readable shares above]); the test is not decided'
                  f' (protocol v11)." (appendix only; "carry" is unchanged)')
    if q.get("M4") == "HOLDS":
        print('  sentence (M4 holds): "The induction heads\' attention to the line\'s next digit rose with the run of agreeing digits'
              ' written since the wrong one, as the copy did (protocol v11; at six written digits, run and place go together)."')
    elif q.get("M4") == "FAILS":
        print('  sentence (M4 fails): "Their attention to the line\'s next digit did not rise with the run (R [value above]; protocol v11;'
              ' at six written digits, run and place go together)."')
    if q.get("M2") == "FAILS" and q.get("M2_bound"):
        print('  AGAINST MET (Qwen3-8B): "carry" becomes "are needed for" in the paper\'s own prose (content.tex: "in Qwen3-8B induction'
              ' heads carry it", the paragraph heading "In Qwen3-8B, induction heads carry both copies."; appendix.tex: "So these heads'
              ' carry copying"); v9\'s fixed sentence stays verbatim in App. v9 with its gloss ("carry" there means that silencing them'
              ' removed the copy). The clause "which heads hold the gate is still unknown" stays.')
    print("  placement: the M1 and M2 sentences (Qwen3-8B) go before the clause \"which heads hold the gate is still unknown\", which"
          " stays in every outcome; Falcon3-7B-Instruct and M4: appendix only")
    if any(v == "UNDECIDED" for r in out.values() for k, v in r.items() if k in ("M1", "M2", "M4")):
        print("  undecided: the values above; not decided by the rule fixed before the runs")
        print('  sentence (undecided, Limitations): "Protocol v11 part M was not decided by its rule on [statements]; its values are in'
              ' Appendix [app:v11]."')


def sha256(path):
    import hashlib
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


# ============================================================================================================ tests
def test():
    import tempfile
    tmp = tempfile.mkdtemp()
    sys.path.insert(0, os.path.join(HERE, "..", "jobs"))
    import popqa11
    import think_v11
    assert think_v11.CONDS == F_CONDS
    for s, names in (("The France.", ["France"]), ("Paris, France", ["Paris"]), ("parisian", ["Paris"]), ("São Paulo", ["Sao Paulo"])):
        assert popqa11.match(s, names) == e_match(s, names), s
    assert e_match("Paris, France", ["Paris"]) and not e_match("parisian", ["Paris"])
    assert think_v11.g_number("Explanation: ...\nFinal Answer:\n\n\\boxed{204}") == "204"
    assert think_v11.g_number("so 12\n\n37") == "37"
    print("-- conditions, match and the AIME reader agree with the jobs'")

    # F verdicts
    def fc(judged=True, use=.3, first=(.1, .3), T=(.8, .95), drop=0.):
        return dict(judged=judged, use=use, first=dict(first_i=first), matched=dict(Ti=T, drop=drop))
    for why, c, want in (("F1, F2 hold", {"Granite": fc(), "Qwen": fc(first=(.6, .8))}, ("HOLDS", "HOLDS", False)),
                         ("F1 fails, against met", {"Granite": fc(first=(.85, .9)), "Qwen": fc(first=(.8, .95))}, ("FAILS", "HOLDS", True)),
                         ("one family only: F1 holds, F2 undecided", {"Granite": fc(), "Qwen": None}, ("HOLDS", "UNDECIDED", False)),
                         ("F2 fails", {"Granite": fc(T=(.5, .7)), "Qwen": fc()}, ("HOLDS", "FAILS", False)),
                         ("use under 0.10: does not qualify", {"Granite": fc(use=.08), "Qwen": fc(first=(.6, .8))},
                          ("UNDECIDED", "HOLDS", False))):
        v = verdicts_f(c)
        assert (v["F1"], v["F2"], v["against"]) == want, (why, v)
        print(f"-- {why}")

    # G verdicts
    def gc(first=(0, .1), late=(.6, .8), matched=(.6, .8), judged=True):
        return dict(judged=judged, first=dict(first_i=first), late=dict(first_i=late), matched=dict(first_i=matched))
    P = ("a", "b")
    for why, c, want in (("G1, G2 hold", {"a": gc(), "b": gc(matched=(nan, nan))}, ("HOLDS", "HOLDS", False)),
                         ("G1 fails", {"a": gc(first=(.3, .5)), "b": gc(first=(.25, .4))}, ("FAILS", "HOLDS", True)),
                         ("G2 fails", {"a": gc(late=(.1, .3), matched=(.2, .4)), "b": gc(late=(.1, .4), matched=(nan, nan))},
                          ("HOLDS", "FAILS", True)),
                         ("one not judged", {"a": gc(), "b": gc(judged=False)}, ("UNDECIDED", "UNDECIDED", False))):
        v = verdicts_g(c, P)
        assert (v["G1"], v["G2"], v["against"]) == want, (why, v)
        print(f"-- {why}")

    # E verdicts
    def ec(judged=True, near=(.6, .8), far=(0, .05), fn=(-.7, -.5)):
        return dict(judged=judged, near=near, far=far, far_near=fn)
    for why, fam, want in (("E1, E2 hold", {m: ec() for m in "abcd"}, ("HOLDS", "HOLDS", False)),
                           ("E2 fails, against", {"a": ec(far=(.4, .6), fn=(-.05, .1)), "b": ec(far=(.3, .6), fn=(0, .1)), "c": ec(),
                                                  "d": ec()}, ("HOLDS", "FAILS", True)),
                           ("two judged: undecided", {"a": ec(), "b": ec(), "c": ec(judged=False)}, ("UNDECIDED", "UNDECIDED", False))):
        v = verdicts_e(fam)
        assert (v["E1"], v["E2"], v["against"]) == want, (why, v)
        print(f"-- {why}")

    v = verdicts_e({m: dict(ec(), n_both=10) for m in "abcd"})
    assert (v["E1"], v["E2"]) == ("UNDECIDED", "UNDECIDED"), v
    print("-- E: families with fewer than 50 rescued with both plants are not read")
    v = verdicts_f({"Granite": fc(), "Qwen": fc(first=(.85, .95))})
    assert v["F1"] == "HOLDS" and v["per"] == {"Granite": "HOLDS", "Qwen": "FAILS"} and v["one_against"] == ["Qwen"], v
    print("-- F1 per family, one family at least 0.80")

    # E on made-up files
    def fake_e(name, model, pnear, pfar, use=.6, n=E_N, seedr=1):
        rng = random.Random(seedr)
        lines = [{"config": {"model": f"/m/{model}", "name": model, "pool": "judged", "seed": E_SEED}, "conds": list(E_CONDS), "items": n}]
        for i in range(n):
            fails, takes = rng.random() < .7, rng.random() < use
            keys = {"none": None, "right": ["Ans"], "other": ["Oth"], "near": ["Nea"], "far": ["Fa"]}
            for c in E_CONDS:
                if not fails:
                    rep = "Ans"
                elif c in ("none", "other"):
                    rep = "zz"
                elif c == "right":
                    rep = "Ans" if takes else "zz"
                else:
                    rep = keys[c][0] if takes and rng.random() < (pnear if c == "near" else pfar) else "Ans" if takes else "zz"
                lines.append({"id": f"q{i}", "prop": "country", "cond": c, "key": keys[c], "answers": ["Ans"], "reply": rep,
                              "right": rep == "Ans", "back": c not in ("none", "right") and rep == keys[c][0]})
        lines.append({"done": len(lines) - 1})
        p = os.path.join(tmp, name)
        open(p, "w").write("\n".join(json.dumps(x) for x in lines) + "\n")
        return p
    ms = (QWEN8, LLAMA, FALCON, GRANITE)
    v = part_e([fake_e(f"e{i}.jsonl", m, .8, .02, seedr=i) for i, m in enumerate(ms)], nb=100, judged=ms)
    assert (v["E1"], v["E2"]) == ("HOLDS", "HOLDS"), v
    v = part_e([fake_e(f"e2{i}.jsonl", m, .8, .75, seedr=10 + i) for i, m in enumerate(ms)], nb=100, judged=ms)
    assert v["E2"] == "FAILS" and v["against"], v
    print("-- part E on made-up files")

    # M verdicts on made-up route vectors
    def rv(**kw):
        base = dict(f0=1, r0=1, o0=0, f6=1, r6=1, o6=0, p1=1, p2=1, pins=1, os=1, os0=0, hw=1, hw0=0, c0=0, c00=0, read6=5, div_p1=0,
                    div_none=7)
        base.update(kw)
        return base
    n = 300
    intact = [rv() for _ in range(n)]
    r3 = [rv(p1=0, p2=0, pins=0) if i % 10 else rv() for i in range(n)]
    per = {"intact": intact, "random_3": r3, "induction": [rv(r0=0, r6=0, p1=0, p2=0, pins=0, os=0, hw=0) for _ in range(n)]}
    point, boots = boot_sets(per, list(per), "t", "route", 100, route_stats)
    assert verdict_m1(point, boots)["M1"] == "HOLDS"
    per["random_3"] = [rv(r0=0, p1=0, p2=0, pins=0, os=0, hw=0) if i % 10 else rv() for i in range(n)]
    point, boots = boot_sets(per, list(per), "t", "route", 100, route_stats)
    assert verdict_m1(point, boots)["M1"] == "FAILS"
    print("-- M1 on made-up vectors")
    rr = []
    for i in range(10):
        for cond, kind in (("none", "k0"), ("right", "k0"), ("other", "k0"), ("none", "k6"), ("right", "k6"), ("other", "k6")):
            got = "1234567891" if cond == "right" or (cond == "none" and i < 2) else "1"
            rr.append({"set": "intact", "id": f"m{i}", "cond": cond, "kind": kind, "answer": "1234567891", "got": got})
    for j in range(30):
        rr.append({"set": "intact", "id": f"c{j}", "cond": "cap", "kind": "cap", "answer": "1", "got": "1"})
    ri = route_items(rr)
    ids = sorted((i for i, d in ri["intact"].items() if "none@k0" in d), key=str)
    st = route_stats([route_vec(ri["intact"][i]) for i in ids])
    assert len(ids) == 10 and st["f0"] == 8 and abs(st["L0"] - 1.0) < 1e-9, (len(ids), st)
    assert cap_acc(ri)["intact"] == 1.0
    print("-- part M's route ids leave out the capability rows (L(0) by hand: 8 failed, 8 rescued, 0 with another's)")

    def prow(s, d, i, got):
        return {"set": s, "dir": d, "id": i, "aligned": True, "answer": "1234567891", "got": got}
    A, W = "1234567891", "1234560000"
    rows = []
    for i in range(200):
        rows += [prow("intact", "rem", i, A), prow("intact", "res", i, W)]
        rows += [prow("induction", "rem", i, W), prow("induction", "res", i, A)]
        for k in range(10):
            rows += [prow(f"R{k}", "rem", i, A), prow(f"R{k}", "res", i, W)]
    v2 = patch_m2(rows, "t", 100, [f"R{k}" for k in range(10)])
    assert v2["M2"] == "HOLDS", v2["M2"]
    rows2 = [dict(r, got=A if r["dir"] == "rem" else W) if r["set"] == "induction" else r for r in rows]
    assert patch_m2(rows2, "t", 100, [f"R{k}" for k in range(10)])["M2"] == "FAILS"
    print("-- M2 on made-up patch rows")
    arow = [{"id": f"i{i}", "k": 6, "run": x, "tok_ok": True, "attn_ind": .1 + .1 * x + .01 * (i % 3), "attn_r0": .05} for i in range(100)
            for x in range(7)]
    assert attn_m4(arow, "t", 100)["M4"] == "HOLDS"
    flat = [dict(r, attn_ind=.5 + .001 * (hash(r["id"]) % 3)) for r in arow]
    assert attn_m4(flat, "t", 100)["M4"] == "FAILS"
    print("-- M4 on made-up attention rows")
    print("ALL TESTS PASS")


def main(a):
    if a == ["--test"]:
        return test()
    parts = {"screen_f": screen_f, "part_f": part_f, "screen_g": screen_g, "part_g": part_g, "screen_e": screen_e, "part_e": part_e,
             "part_m": part_m}
    if not a or a[0] not in parts:
        raise SystemExit(__doc__)
    smoke = "--smoke" in a[1:]
    rest, lost, i = [], [], 1
    while i < len(a):
        if a[i] == "--lost":  # a model whose task failed twice: its family (or part) is read as not run, the reason printed
            lost.append(a[i + 1])
            i += 2
            continue
        if a[i] != "--smoke":
            rest.append(a[i])
        i += 1
    if not rest:
        raise SystemExit(__doc__)
    print(f"{os.path.basename(__file__)} sha256 {sha256(os.path.abspath(__file__))}; picks file {PICKS_FILE}: "
          + (sha256(PICKS_FILE) if os.path.exists(PICKS_FILE) else "absent"))
    if smoke:
        print("SMOKE: any n, seed and models; format only, not judged\n")
    if lost:
        print(f"LOST (read by hand without them, by the rule fixed before the runs): {lost}\n")
    f = parts[a[0]]
    f(rest, strict=not smoke, **({"lost": tuple(lost)} if a[0].startswith("part_") else {}))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refuse as e:
        print(f"REFUSED: {e}")
        sys.exit(2)
