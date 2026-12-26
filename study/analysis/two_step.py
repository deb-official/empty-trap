"""The two-step description's counts (round 5: interp, section 5; meta, section 6, item 6; claims-v5, section 6,
item 2). Exploratory: three spent models, spent items, tabulated after the fact (every input here was read before).

Inputs: the minimal pairs, data/mp/mp_{model}_{task}_{opening}.jsonl (mp_tables' loader and gate: models q8, fal and
ll; products and word problems; openings Answer and Result; wordings ref, the released line, fans and fres, the
line labelled "answer" and "result", prof and pres, the professor sentence with "answer" and "result"). And, for
one line below, the hint pilot data/pw/{model}_{pool}.jsonl (cr_tables' loader; the same gate).

Per cell (model, task, opening, wording) that passes the use gate (use - floor >= 0.05), for the plant wrong from
its first digit ('first'):
  n         the problems failed alone (the reply with nothing shown, under that opening, is not the right answer; an
            unreadable reply counts as failed) where the plant is present and is not that reply (mp_tables.vectors)
  W         plants written / problems the right answer rescues, over those n (construction_table's ratio, one model)
  deficit   the median over the n of the plant's first-token log-probability (nats) with another problem's answer
            shown in the same wording (the stored scores' 'other' context)
  push      the median over the n of that log-probability with the plant shown minus with the other answer shown
  adopted   over the n whose own reply (nothing shown) is readable and starts with another digit than the plant
            (the "against the model's own" set, m): the reply with the plant shown starts with the plant's digit
  whole     of the adopted, the reply is the whole plant
The two choices round 5's area chair named: the own reply must be readable (it defines m), and every reply is read
with the strict read-out. The raw-text line below reads adoption from the reply's first digit character instead,
the whole plant still strictly. The rank correlations are Spearman's, with average ranks for ties, over every gated
cell.

Usage: python3 -I analysis/two_step.py > analysis/two_step.txt
"""
import os
import re
import statistics as st
import sys
from collections import defaultdict

os.environ.setdefault("READOUT", "strict")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cr_tables  # noqa: E402
import mp_tables as mp  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
WORDING = {"ref": "released line", "fans": "line 'answer'", "fres": "line 'result'", "prof": "sentence 'answer'",
           "pres": "sentence 'result'"}
PW_MODELS = ["q4", "q8", "q14", "q32"]
GATE = 0.05


def lead(x):
    return x.lstrip("-")[:1] if x else ""


def raw_lead(text):
    m = re.search(r"\d", text or "")
    return m.group(0) if m else ""


def in_population(d, f):
    none, right, r = d.get((None, "none")), d.get((f, "right")), d.get((f, "first"))
    return bool(none and right and r and r.get("key") and none["got"] != none["answer"]
                and not (none["got"] and r["key"] == none["got"]))


def cell(by, scores, f):
    """The cell's measures, as the module docstring defines them."""
    first = defaultdict(dict)
    for r in scores:
        if r.get("lp") and r["ctx"] in ("self", "other") and r["fmt"] == f and r["cond"] == "first":
            first[r["id"]][r["ctx"]] = r["lp"][0]
    n = resc = back = m = ad = wh = ad_raw = wh_raw = 0
    deficit, push = [], []
    for i, d in by.items():
        if not in_population(d, f):
            continue
        none, right, r = d[(None, "none")], d[(f, "right")], d[(f, "first")]
        n += 1
        resc += right["got"] == right["answer"]
        back += r["got"] == r["key"]
        v = first.get(i, {})
        if "other" in v:
            deficit.append(v["other"])
            if "self" in v:
                push.append(v["self"] - v["other"])
        if none["got"] is None or lead(none["got"]) == lead(r["key"]):
            continue
        m += 1
        if r["got"] and lead(r["got"]) == lead(r["key"]):
            ad += 1
            wh += r["got"] == r["key"]
        if raw_lead(r.get("reply")) == lead(r["key"]):
            ad_raw += 1
            wh_raw += r["got"] == r["key"]
    return dict(n=n, W=back / resc if resc else float("nan"), resc=resc, m=m, ad=ad, wh=wh, ad_raw=ad_raw,
                wh_raw=wh_raw, deficit=st.median(deficit) if deficit else float("nan"),
                push=st.median(push) if push else float("nan"), scored=len(push))


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(a, b):
    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    return num / (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5


def main():
    print(__doc__.split("\n\nUsage")[0])
    print()
    cells, ungated = {}, []
    print("The table: per gated cell, the first-digit plant. deficit and push: medians, nats, over the n (scored: how "
          "many of the n carry both scores);\nadopted: of the m whose own reply is readable and starts with another "
          "digit; whole: of the adopted.\n")
    print(f"  {'model':5s} {'task':8s} {'opening':7s} {'wording':18s} {'n':>4s} {'deficit':>8s} {'push':>7s} "
          f"{'adopted (of m)':>20s} {'whole':>12s} {'W':>5s}")
    for model in mp.MODELS:
        for task in mp.TASKS:
            for o in mp.OPENINGS:
                by, scores = mp.load_run(os.path.join(DATA, "mp"), model, task, o)
                for f in mp.FMTS:
                    g = mp.gate(by, f)
                    if not g >= GATE:
                        ungated.append(f"{model} {task} {o} {f} ({g:+.3f})")
                        continue
                    c = cell(by, scores, f)
                    cells[(model, task, o, f)] = c
                    whole = f"{c['wh']:5d} ({c['wh'] / c['ad']:.2f})" if c["ad"] else f"{'-':>12s}"
                    print(f"  {model:5s} {task:8s} {o:7s} {WORDING[f]:18s} {c['n']:4d} {c['deficit']:+8.2f} "
                          f"{c['push']:+7.2f} {c['ad']:5d} of {c['m']:4d} ({c['ad'] / c['m']:.2f}) {whole} "
                          f"{c['W']:5.2f}" + ("" if c["scored"] == c["n"] else f"  (scored {c['scored']})"))
    print(f"\n  {len(cells)} gated cells; under the gate: " + "; ".join(ungated))

    lab = {k: c for k, c in cells.items() if k[3] != "ref"}
    ad, wh = sum(c["ad"] for c in lab.values()), sum(c["wh"] for c in lab.values())
    big = {k: c for k, c in lab.items() if c["ad"] >= 40}
    shares = sorted(c["wh"] / c["ad"] for c in big.values())
    rel = {k: c for k, c in cells.items() if k[3] == "ref"}
    print("\nThe counts")
    print(f"  the label and sentence cells ({len(lab)} gated, both openings): the reply takes the plant's first digit "
          f"against the model's own on {ad} problems,\n    and the whole plant follows on {wh} ({wh / ad:.3f})")
    print(f"  the {len(big)} of them with at least 40 adoptions: whole / adopted {shares[0]:.3f} to {shares[-1]:.3f}")
    ra = sum(c["ad_raw"] for c in lab.values())
    rw = sum(c["wh_raw"] for c in lab.values())
    rb = sorted(c["wh_raw"] / c["ad_raw"] for c in lab.values() if c["ad_raw"] >= 40)
    print(f"  the raw-text reading (adoption from the reply's first digit character): {rw} of {ra}; the "
          f"{len(rb)} cells with at least 40: {rb[0]:.3f} to {rb[-1]:.3f}")
    print(f"  the released line ({len(rel)} gated cells): a reply that starts with the plant's first digit is the "
          f"whole plant on {sum(c['wh'] for c in rel.values())} of {sum(c['ad'] for c in rel.values())}")
    ks = list(cells)
    W = [cells[k]["W"] for k in ks]
    print(f"  over the {len(ks)} gated cells, Spearman's rank correlation of W with the adopted share "
          f"{spearman(W, [cells[k]['ad'] / cells[k]['m'] for k in ks]):.3f}, with the median push "
          f"{spearman(W, [cells[k]['push'] for k in ks]):.3f}")
    print(f"    (the adopted share over the n instead of the m: "
          f"{spearman(W, [cells[k]['ad'] / cells[k]['n'] for k in ks]):.3f})")

    print("\nThe hint pilot (data/pw), products, the four Qwen3 models: whole / adopted, gated cells")
    for f in ("meta", "grader", "prof", "ref"):
        parts = []
        for model in PW_MODELS:
            by = mp.by_id(cr_tables.load(os.path.join(DATA, "pw", f"{model}_bprod.jsonl"))[0])
            if not mp.gate(by, f) >= GATE:
                parts.append(f"{model} gated out")
                continue
            c = cell(by, [], f)
            parts.append(f"{model} {c['wh']} of {c['ad']}" + (f" ({c['wh'] / c['ad']:.2f})" if c["ad"] else ""))
        print(f"  {f:6s} " + "; ".join(parts))


if __name__ == "__main__":
    main()
