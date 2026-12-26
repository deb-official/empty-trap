"""The first-token table: how far a shown wrong number moves the reply's first token, by wording, model, task and
tokenizer class, against both baselines, beside Niu et al.'s Table 6 (round 4's change 9; round 5: interp,
section 5, and SYNTHESIS section 7, item 5). Exploratory: spent models and items, every input read before.

Inputs: the hint pilot, data/pw/{model}_{pool}.jsonl (seven models; the record line, the professor sentence and the
metadata and grader hints; 'Answer: ' opening), and the minimal pairs, data/mp/mp_{model}_{task}_{opening}.jsonl
(three models; the record line, the line labelled "answer" or "result", the sentence with either noun; both
openings). Loaders: cr_tables (strict read-out); gate: mp_tables' (use - floor >= 0.05), gated cells only.

The plant is 'first' (the right answer with its first digit changed). Per cell, over the m problems that two_step.py
defines (failed alone; the plant present and not the own reply; the own reply readable and starting with another
digit than the plant):
  log-probability of the plant's first token (the stored scores, vLLM, bfloat16 weights; every model), under three
  contexts: nothing shown (bare, the baseline of Niu et al.), another problem's answer shown in the same wording
  (control, this paper's baseline), the plant shown (shown):
    deficit       the median under the control
    push          shown minus bare, and shown minus control: the median over problems, and the mean
  log-odds (one-digit tokenizers only, cr_tables.ONE_DIGIT): the plant's first digit against the own reply's first
  digit, and against the right answer's, each from the same forward pass (the reply's stored first-token
  distribution: the digit tokens among the top 20, so a problem counts only where every digit needed is among them,
  'avail'); the same deficit and pushes in log-odds. Against the right answer it is the quantity nearest to Niu et
  al.'s derived gap change, the change in l(in-context) - l(correct).
  adopted       the share of the m whose reply with the plant shown starts with the plant's first digit
Multi-digit tokenizers (Llama-3.1, SmolLM3) have no log-odds here: the stored distributions hold the top 20 tokens,
which miss the plant's first token on most problems, and the scores hold no token of the own reply.

Usage: python3 -I analysis/first_token.py > analysis/first_token.txt
"""
import os
import statistics as st
import sys
from collections import defaultdict

os.environ.setdefault("READOUT", "strict")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cr_tables  # noqa: E402
import mp_tables as mp  # noqa: E402
from two_step import GATE, lead, in_population  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
PW_MODELS = ["q4", "q8", "q14", "q32", "fal", "ll", "smol"]
PW_FMTS = ["ref", "prof", "meta", "grader"]
WORDING = {"ref": "record line", "fans": "line 'answer'", "fres": "line 'result'", "prof": "sentence 'answer'",
           "pres": "sentence 'result'", "meta": "metadata hint", "grader": "grader hint"}
KIND = {"ref": "record line", "fans": "labelled line", "fres": "labelled line", "prof": "sentence", "pres": "sentence",
        "meta": "metadata or grader", "grader": "metadata or grader"}
NIU = ("Niu et al. (2025), Table 6, as read in lit/niu-2025-body.md, section 2 (not computed here): the in-context "
       "token's raw logit, with context\n  minus with the bare query, means over prompts, five models up to 13B and "
       "three kinds of context: +1.44 to +4.92; the change in the gap\n  l(in-context) - l(correct), a change in "
       "log-odds (derived there): +1.55 to +6.15. Llama-3.1-8B-Instruct, the model both studies share: +3.43,\n  "
       "+4.58 and +4.33 (related, irrelevant, random context); gap change +1.55, +4.47 and +5.28. Their targets are "
       "words, mostly implausible\n  answers before the context; ours is a plausible first digit presented as the "
       "answer. The nearest of our columns: the mean push against bare,\n  in log-probability, and (one-digit "
       "tokenizers) the mean log-odds push against the right answer's first digit, bare baseline.")


def med(xs):
    return st.median(xs) if xs else float("nan")


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def cell(by, scores, f, one_digit):
    lp = defaultdict(dict)
    for s in scores:
        if s["cond"] != "first" or not s.get("lp"):
            continue
        if s["ctx"] == "bare":
            lp[s["id"]]["bare"] = s["lp"][0]
        elif s["fmt"] == f:
            lp[s["id"]][s["ctx"]] = s["lp"][0]
    m = ad = 0
    dC, pB, pC = [], [], []
    lo = {k: [] for k in ("own_C", "own_SB", "own_SC", "right_C", "right_SB", "right_SC")}
    avail = 0
    for i, d in by.items():
        if not in_population(d, f):
            continue
        none, r, oth = d[(None, "none")], d[(f, "first")], d.get((f, "other"))
        pd, od, rd = lead(r["key"]), lead(none["got"]), lead(none["answer"])
        if none["got"] is None or od == pd:
            continue
        m += 1
        ad += bool(r["got"]) and lead(r["got"]) == pd
        v = lp.get(i, {})
        if "other" in v:
            dC.append(v["other"])
        if "self" in v and "bare" in v:
            pB.append(v["self"] - v["bare"])
        if "self" in v and "other" in v:
            pC.append(v["self"] - v["other"])
        if not one_digit:
            continue
        dists = (r.get("first"), oth.get("first") if oth else None, none.get("first"))
        if not all(x and pd in x and od in x and rd in x for x in dists):
            continue
        avail += 1
        S, C, Bd = dists
        for ref, dig in (("own", od), ("right", rd)):
            ls, lc, lb = S[pd] - S[dig], C[pd] - C[dig], Bd[pd] - Bd[dig]
            lo[f"{ref}_C"].append(lc)
            lo[f"{ref}_SB"].append(ls - lb)
            lo[f"{ref}_SC"].append(ls - lc)
    return dict(m=m, ad=ad, dC=med(dC), pB=(med(pB), mean(pB), len(pB)), pC=(med(pC), mean(pC), len(pC)),
                avail=avail, lo={k: (med(v), mean(v)) for k, v in lo.items()})


def runs():
    """(source, model, task, opening, wording, by, scores) for every presentation of both pilots."""
    for model in PW_MODELS:
        for task in mp.TASKS:
            gens, scores = cr_tables.load(os.path.join(DATA, "pw", f"{model}_{task}.jsonl"))
            by = mp.by_id(gens)
            for f in PW_FMTS:
                yield "pw", model, task, "Answer", f, by, scores
    for model in mp.MODELS:
        for task in mp.TASKS:
            for o in mp.OPENINGS:
                by, scores = mp.load_run(os.path.join(DATA, "mp"), model, task, o)
                for f in mp.FMTS:
                    yield "mp", model, task, o, f, by, scores


def main():
    print(__doc__.split("\n\nUsage")[0])
    print()
    cells, ungated = {}, []
    for src, model, task, o, f, by, scores in runs():
        g = mp.gate(by, f)
        if not g >= GATE:
            ungated.append(f"{src} {model} {task} {o} {f} ({g:+.3f})")
            continue
        cells[(src, model, task, o, f)] = cell(by, scores, f, model in cr_tables.ONE_DIGIT)

    print("1. Log-probability of the plant's first token, every model (nats; push: median / mean, n scored)\n")
    print(f"  {'src':3s} {'model':5s} {'tok':5s} {'task':8s} {'open':6s} {'wording':18s} {'m':>4s} {'adopted':>7s} "
          f"{'deficit':>8s} {'push vs bare':>21s} {'push vs control':>21s}")
    for (src, model, task, o, f), c in cells.items():
        tok = "one" if model in cr_tables.ONE_DIGIT else "multi"
        print(f"  {src:3s} {model:5s} {tok:5s} {task:8s} {o:6s} {WORDING[f]:18s} {c['m']:4d} {c['ad'] / c['m']:7.2f} "
              f"{c['dC']:+8.2f} {c['pB'][0]:+7.2f} / {c['pB'][1]:+6.2f} ({c['pB'][2]:3d}) "
              f"{c['pC'][0]:+7.2f} / {c['pC'][1]:+6.2f} ({c['pC'][2]:3d})")
    print(f"\n  {len(cells)} gated cells; under the gate: " + "; ".join(ungated))

    print("\n2. Log-odds of the plant's first digit, one-digit tokenizers (nats; median / mean over the avail "
          "problems)\n")
    print(f"  {'src':3s} {'model':5s} {'task':8s} {'open':6s} {'wording':18s} {'avail':>9s} "
          f"{'against own: deficit':>21s} {'push vs bare':>15s} {'vs control':>15s}  "
          f"{'against right: push vs bare':>28s}")
    for (src, model, task, o, f), c in cells.items():
        if model not in cr_tables.ONE_DIGIT:
            continue
        L = c["lo"]
        print(f"  {src:3s} {model:5s} {task:8s} {o:6s} {WORDING[f]:18s} {c['avail']:4d}/{c['m']:<4d} "
              f"{L['own_C'][0]:+21.2f} {L['own_SB'][0]:+7.2f} / {L['own_SB'][1]:+5.2f} "
              f"{L['own_SC'][0]:+7.2f} / {L['own_SC'][1]:+5.2f}  {L['right_SB'][0]:+19.2f} / {L['right_SB'][1]:+6.2f}")

    print("\n3. Ranges over the gated cells, by kind of wording, tokenizer class and task (push vs bare, in "
          "log-probability: medians | means;\n   one-digit tokenizers also in log-odds against the own first digit and "
          "against the right answer's, means)\n")
    groups = defaultdict(list)
    for (src, model, task, o, f), c in cells.items():
        groups[(KIND[f], "one-digit" if model in cr_tables.ONE_DIGIT else "multi-digit", task)].append(c)

    def rng(xs):
        xs = [x for x in xs if x == x]
        return f"{min(xs):+.2f} to {max(xs):+.2f}" if xs else "-"
    for kind in ("record line", "labelled line", "sentence", "metadata or grader"):
        for tok in ("one-digit", "multi-digit"):
            for task in mp.TASKS:
                cs = groups.get((kind, tok, task))
                if not cs:
                    continue
                line = (f"  {kind:18s} {tok:11s} {task:8s} {len(cs):2d} cells: {rng([c['pB'][0] for c in cs])} | "
                        f"{rng([c['pB'][1] for c in cs])}")
                if tok == "one-digit":
                    line += (f"; log-odds against own {rng([c['lo']['own_SB'][1] for c in cs])}, against right "
                             f"{rng([c['lo']['right_SB'][1] for c in cs])}")
                print(line)
    print("\n4. Beside: " + NIU)


if __name__ == "__main__":
    main()
