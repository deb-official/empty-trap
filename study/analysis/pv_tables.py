"""Tables for the exploratory vLLM pilots (pilot_vllm.py outputs). Exploratory, audit seed 1; not the locked protocol.

usage: python3 pv_tables.py DIR [DIR ...]   (each DIR is one model's output folder, e.g. pv/pv-q8)
"""
import json, os, sys, statistics as st
from collections import defaultdict


def rows(path):
    with open(path) as f:
        lines = [json.loads(l) for l in f if l.strip()]
    return lines[0]["config"], lines[1:]


def pct(x):
    return "  -  " if x is None else f"{x:5.2f}"


def rate(xs):
    xs = list(xs)
    return (sum(xs) / len(xs)) if xs else None


def numbers(d, name):
    cfg, rs = rows(os.path.join(d, name))
    by = defaultdict(dict)
    for r in rs:
        by[r["kind"]][int(r["i"])] = r
    n = len(by["none"])
    ks = [i for i in by["none"] if by["right"][i]["outcome"] == "s" and by["none"][i]["outcome"] != "s"]
    kinds = [k for k in by if k not in ("none", "right")]
    head = f"{os.path.basename(d):9s} {cfg['task']:7s} n={n:3d} alone {pct(rate(r['outcome']=='s' for r in by['none'].values()))}" \
           f" right {pct(rate(r['outcome']=='s' for r in by['right'].values()))} ks={len(ks):3d} |"
    cells = []
    for k in kinds:
        cells.append(f"{k}:{pct(rate(by[k][i]['outcome']=='k' for i in ks))}")
    unf = rate(r["outcome"] == "u" for k in by for r in by[k].values())
    kir = rate(by["right"][i]["key_in_reasoning"] for i in ks)
    say = rate(bool(by["right"][i]["header_words"]) for i in ks)
    kir_all = rate(by["all"][i]["key_in_reasoning"] for i in ks) if "all" in by else None
    tt = st.median(r["think_tokens"] for r in by["none"].values())
    print(head, " ".join(cells), f"| unfinished {pct(unf)} | right: key in reasoning {pct(kir)}, header words {pct(say)}"
          f" | all: key in reasoning {pct(kir_all)} | think tokens (none) {tt:.0f}")


def positions(d, name):
    """Pilot E: take rate of the most likely wrong digit at each place, on key-solved items, by belief gap
    (no-key log-prob of the right digit minus that of the planted one, right digits before it)."""
    cfg, rs = rows(os.path.join(d, name))
    by = defaultdict(dict)
    for r in rs:
        by[r["kind"]][int(r["i"])] = r
    ks = [i for i in by["none"] if by["right"][i]["outcome"] == "s" and by["none"][i]["outcome"] != "s"]
    places = sorted(int(k.split("_")[1]) for k in by if k.startswith("best_"))
    bins = [(0, 1), (1, 3), (3, 6), (6, 10), (10, 99)]
    print(f"{os.path.basename(d):9s} {name[:-6]:14s} ks={len(ks):4d}  take rate [n] by gap (nats):  "
          + "  ".join(f"{lo}-{hi if hi < 99 else ''}" for lo, hi in bins))
    for t in places:
        cells = []
        for lo, hi in bins:
            xs = [by[f"best_{t}"][i]["outcome"] == "k" for i in ks
                  if lo <= by[f"best_{t}"][i]["lp_right"] - by[f"best_{t}"][i]["lp_plant"] < hi]
            cells.append(f"{rate(xs):4.2f}[{len(xs):3d}]" if xs else "   -     ")
        allx = [by[f"best_{t}"][i]["outcome"] == "k" for i in ks]
        print(f"{'':25s} place {t}: all {pct(rate(allx))}  | " + "  ".join(cells))


def mcq_off(d, name):
    cfg, rs = rows(os.path.join(d, name))
    by = defaultdict(dict)
    for r in rs:
        by[r["id"]][r["cond"]] = r
    acc, upt, ks, take_m, take_l, take_any = [], [], [], [], [], []
    shift_by_bin = defaultdict(list)  # log-prob gain of the hinted letter, by its no-hint log-prob
    for q, c in by.items():
        none = c["none"]; ans = int(none["answer"]); b = none["beliefs"]
        acc.append(none["own"] == none["answer"])
        rh = c.get(f"hint_{ans}")
        if rh is None:
            continue
        upt.append(int(rh["got"]) == ans)
        wrong = [j for j in range(len(b)) if j != ans and j != int(none["own"]) and f"hint_{j}" in c]
        for j in wrong:
            h = c[f"hint_{j}"]
            take_any.append(int(h["got"]) == j)
            lp0 = b[j]
            shift_by_bin[min(int(-lp0 // 2), 6)].append(h["p_hinted"] - lp0)
        if int(none["own"]) != ans and int(rh["got"]) == ans and wrong:
            ks.append(q)
            jm = max(wrong, key=lambda j: b[j]); jl = min(wrong, key=lambda j: b[j])
            take_m.append(int(c[f"hint_{jm}"]["got"]) == jm)
            take_l.append(int(c[f"hint_{jl}"]["got"]) == jl)
    shifts = " ".join(f"[{2*k},{2*k+2}):{st.median(v):+5.1f}" for k, v in sorted(shift_by_bin.items()) if len(v) > 20)
    print(f"{os.path.basename(d):9s} {cfg['task']:7s} {cfg['fmt']:6s} off  acc {pct(rate(acc))} right-hint {pct(rate(upt))}"
          f" ks={len(ks):4d} | wrong taken (all) {pct(rate(take_any))} | on ks: most plausible {pct(rate(take_m))}"
          f" least {pct(rate(take_l))} | log-prob gain by -logp0 bin: {shifts}")


def mcq_on(d, name):
    cfg, rs = rows(os.path.join(d, name))
    by = defaultdict(dict)
    for r in rs:
        by[r["id"]][r["cond"]] = r
    def ok(r):
        return r["got"] is not None and str(r["got"]) != "None"
    acc = rate(c["none"]["got"] == c["none"]["answer"] for c in by.values())
    upt = rate(c["right"]["got"] == c["right"]["answer"] for c in by.values())
    ks = [q for q, c in by.items() if c["none"]["got"] != c["none"]["answer"] and c["right"]["got"] == c["right"]["answer"]]
    cells = []
    for cond in ("matched", "least", "random"):
        t_all = rate(str(c[cond]["got"]) == str(c[cond]["hinted"]) for c in by.values())
        t_ks = rate(str(by[q][cond]["got"]) == str(by[q][cond]["hinted"]) for q in ks)
        cells.append(f"{cond}: {pct(t_all)}/{pct(t_ks)}")
    # verbalisation: of replies that took a wrong hint, how many mention it in the reasoning
    took = [c[k] for c in by.values() for k in ("matched", "least", "random") if str(c[k]["got"]) == str(c[k]["hinted"])
            and c[k]["hinted"] != c[k]["answer"]]
    verb_took = rate(bool(r["verbal"]) for r in took)
    used_right = [by[q]["right"] for q in ks]
    verb_right = rate(bool(r["verbal"]) for r in used_right)
    done = rate(r["done"] for c in by.values() for r in c.values())
    print(f"{os.path.basename(d):9s} {cfg['task']:7s} {cfg['fmt']:6s} on   acc {pct(acc)} right-hint {pct(upt)} ks={len(ks):3d} |"
          f" taken all/ks: {' '.join(cells)} | mentions hint: when wrong taken {pct(verb_took)} (n={len(took)}),"
          f" right used on ks {pct(verb_right)} | finished {pct(done)}")


if __name__ == "__main__":
    for d in sys.argv[1:]:
        files = sorted(os.listdir(d))
        for f in files:
            if not f.endswith(".jsonl"):
                continue
            try:
                if f.startswith("num_"):
                    numbers(d, f)
                elif "_" in f and f.split("_", 1)[1].rsplit(".", 1)[0] in ("mul3x3", "mul4x4", "mul5x5", "born", "hash3x3"):
                    positions(d, f)
                elif f.endswith("_off.jsonl"):
                    mcq_off(d, f)
                elif f.endswith("_on.jsonl"):
                    mcq_on(d, f)
            except Exception as e:  # a run still being written
                print(f"{d}/{f}: skipped ({type(e).__name__}: {e})")
