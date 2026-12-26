"""Protocol v2 (draft 6.2, 9.3): the runner's own whole-number log-probabilities for a sample of S7's plants.

S7 matches its plants on the float32 scorer's whole-number score (pilot_margin --v2). Draft 6.2's three noise
comparisons see the first token only; this job measures the scorer's error over the whole number, against the engine
that wrote the replies. In each presentation it samples n plant-problem pairs among the numbers the scorer scored
(S7's seven plants, built on the right answer alone; the scorer's own rows, read from its files) and scores each with
the runner's engine (vLLM, with the run's engine settings) as the reply after the same prompt and prefix:
  - the prompt log-probability of each of the number's tokens, the tokens built as the scorer built them (its row's
    'fallback' says how: pilot_margin.Scorer.group); a pair whose tokens differ from the scorer's is written with
    "m": null and counted;
  - at the position after the number, the probability mass of the tokens that start with a digit, a comma or a point
    (the scorer's classes) among the engine's top end_k, with the total mass of that top end_k kept as
    end_top_mass, so the share the top leaves out is printed.
Rows are in the scorer's format (src 'v2', frame 1), so the analysis reads them as a cell's "runner_whole"
(v2_analysis.load_cell: the whole-number score is the sum of the tokens' log-probabilities and the log-probability
that the number ends). The sample is drawn per presentation by the seed, from the pairs sorted by problem id and
number. The run's files and the scorer's must hold the same pairs: a scored number that the run did not show stops
the job.

    python -m empty_trap.v2_whole --model M --runs run1.jsonl[,more parts] --margins scored.jsonl[,more] --n 500 \
        --seed S --out whole.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import time
from pathlib import Path

from .pilot_margin import own_number, own_prefix, styled
from .v2_runner import A_PLANTS, RowCount, pool_from_config, prompt_settings, v2_prompt

S7_PLANTS = A_PLANTS  # draft 6.2, 9.3: the seven plants built on A alone
CLASSES = ("digit", "comma", "point")
# the settings that build the prompts, the pool and the engine: every part of a run must agree on them
SAME = ("task", "n", "audit_seed", "min_digits", "exclude_spent", "kept", "split", "cal_n", "split_seed",
        "plant_seed", "system", "fmts", "model", "opening", "template_kw", "fixed_date", "max_len", "tp",
        "attention_backend", "moe_backend", "draw")


def _rows(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def read_runs(paths):
    """The run's configuration row (every part's must agree) and, per (presentation, id): the frame row; per
    (presentation, id, number): the conditions that showed it."""
    cfg, frame, shown = None, {}, {}
    for p in paths:
        rows = _rows(p)
        first = next(rows, None)
        if first is None or "config" not in first:
            raise SystemExit(f"{p}: no configuration row")
        c = first["config"]
        if c.get("draw") != "1":
            raise SystemExit(f"{p}: a draw-{c.get('draw')} file; the sample is scored under the draw-1 frame")
        if cfg is None:
            cfg = c
        elif any(c.get(k, "") != cfg.get(k, "") for k in SAME):
            raise SystemExit(f"{p}: its configuration differs from {paths[0]}'s in "
                             f"{[k for k in SAME if c.get(k, '') != cfg.get(k, '')]}")
        for r in rows:
            if r.get("mode") != "v2" or r.get("draw") != 1:
                continue
            if r["cond"] == "frame":
                frame[(r["fmt"], r["id"])] = r
            elif r["cond"] != "bare" and r.get("key"):
                shown.setdefault((r["fmt"], r["id"], r["key"]), set()).add(r["cond"])
    return cfg, frame, shown


def candidates(margins, shown):
    """The scorer's frame-1 rows of S7's plants, by presentation, sorted by problem id and number. A scored number the
    run did not show stops the job (the scorer's files belong to another run)."""
    by_fmt = {}
    for p in margins:
        for r in _rows(p):
            if "config" in r or r.get("src") != "v2" or r.get("is_own") or r.get("frame", 1) != 1:
                continue
            k = (r["fmt"], r["id"], r["key"])
            if k not in shown:
                raise SystemExit(f"{p}: scored {k}, which the run did not show")
            if r.get("m") is None or not shown[k] & set(S7_PLANTS):
                continue
            by_fmt.setdefault(r["fmt"], []).append(r)
    return {f: sorted(v, key=lambda r: (r["id"], r["key"])) for f, v in by_fmt.items()}


def sample(cands, n, seed):
    """n pairs per presentation (all of them where fewer), drawn by the seed."""
    return {f: random.Random(f"v2-whole/{seed}/{f}").sample(v, min(n, len(v))) for f, v in sorted(cands.items())}


def tokens(eng, head_text, written, pre, fallback):
    """The prompt's ids and the number's, as pilot_margin.Scorer.group builds them: the number's tokens as an
    extension of the prompt's own; in a fallback group, the prompt, then the prefix, then the number, each tokenized
    alone. None where the number does not extend the prompt's tokens although its group did not fall back."""
    if fallback:
        head = eng.ids(head_text[:len(head_text) - len(pre)]) + (eng.ids(pre) if pre else [])
        tail = eng.ids(written)
    else:
        head = eng.ids(head_text)
        full = eng.ids(head_text + written)
        if full[:len(head)] != head or len(full) <= len(head):
            return None
        tail = full[len(head):]
    return (head, tail) if tail else None


class Classes:
    """The scorer's token classes (pilot_margin.Scorer): a token's text starts with a digit, a comma or a point."""

    def __init__(self, tok):
        self.tok, self.memo = tok, {}

    def of(self, tid):
        if tid not in self.memo:
            t = self.tok.decode([tid])
            self.memo[tid] = "digit" if t[:1].isdigit() else "comma" if t[:1] == "," else \
                "point" if t[:1] == "." else None
        return self.memo[tid]


def score(eng, jobs, end_k, chunk=1000):
    """jobs: (head ids, tail ids). Per job: the tail tokens' prompt log-probabilities and, after the tail, the mass of
    each class among the top end_k, and that top's total mass."""
    from vllm import SamplingParams

    params = SamplingParams(temperature=0, max_tokens=1, logprobs=end_k, prompt_logprobs=1)
    cls, out = Classes(eng.tok), []
    for c in range(0, len(jobs), chunk):
        part = jobs[c:c + chunk]
        for (head, tail), res in zip(part, eng.run([h + t for h, t in part], params)):
            pl = res.prompt_logprobs
            lps = []
            for j, t in enumerate(tail):
                d = pl[len(head) + j]
                if d is None or t not in d:
                    raise SystemExit(f"the engine gave no prompt log-probability for token {t} at {len(head) + j}")
                lps.append(round(d[t].logprob, 4))
            top = res.outputs[0].logprobs[0]
            mass = dict.fromkeys(CLASSES, 0.0)
            total = 0.0
            for tid, x in top.items():
                p = math.exp(x.logprob)
                total += p
                k = cls.of(tid)
                if k is not None:
                    mass[k] += p
            out.append({"lp": lps, "end_mass": {k: round(v, 6) for k, v in mass.items()},
                        "end_top_mass": round(total, 6), "end_k": end_k})
    return out


def whole_score(m, own):
    """The analysis' whole-number score (v2_analysis.load_cell and end_lp): the tokens' log-probabilities and the
    log-probability that the number ends, digits continuing it, and commas where the model's own number has them."""
    mass = m["end_mass"]["digit"] + (m["end_mass"]["comma"] if "," in own else 0.0)
    return sum(m["lp"]) + math.log(max(1.0 - mass, 1e-30))


def whole(eng, runs, margins, n, seed, end_k, out):
    """Samples, scores and writes the rows; returns the counts printed at the end."""
    cfg, frame, shown = read_runs(runs)
    settings = prompt_settings(cfg)
    byid = {x["id"]: x for x in pool_from_config(cfg)}
    cands = candidates(margins, shown)
    picked = sample(cands, n, seed)
    jobs, meta, counts = [], [], {}
    for fmt, rows in picked.items():
        c = counts.setdefault(fmt, {"candidates": len(cands[fmt]), "sampled": len(rows), "scored": 0,
                                    "token_mismatch": 0, "fallback": 0, "diffs": [], "end_top_mass_min": 1.0})
        for r in rows:
            fr, x = frame.get((fmt, r["id"])), byid.get(r["id"])
            pre = own_prefix(fr["reply"]) if fr else None
            if fr is None or x is None or pre is None or pre != r.get("prefix") or own_number(fr["reply"]) != r["own"]:
                raise SystemExit(f"{fmt}/{r['id']}: the scorer's row does not match the run's frame reply")
            written = styled(r["key"], r["own"])
            if written != r["written"]:
                raise SystemExit(f"{fmt}/{r['id']}/{r['key']}: written {written!r}, the scorer wrote {r['written']!r}")
            head_text = v2_prompt(eng.tok, x["question"], fmt, fr["key"], **settings) + pre
            ht = tokens(eng, head_text, written, pre, bool(r.get("fallback")))
            ok = ht is not None and [eng.tok.decode([i]) for i in ht[1]] == r["m"]["toks"]
            c["fallback"] += bool(r.get("fallback"))
            if ok:
                jobs.append(ht)
            else:
                c["token_mismatch"] += 1
            meta.append((fmt, r, x, written, ht if ok else None))
    scores = iter(score(eng, jobs, end_k))
    for fmt, r, x, written, ht in meta:
        m = None
        if ht is not None:
            m = {"toks": r["m"]["toks"], **next(scores)}
            c = counts[fmt]
            c["scored"] += 1
            c["end_top_mass_min"] = min(c["end_top_mass_min"], m["end_top_mass"])
            c["diffs"].append(whole_score(r["m"], r["own"]) - whole_score(m, r["own"]))
        out.write(json.dumps({"src": "v2", "engine": "runner", "task": cfg["task"], "fmt": fmt, "id": r["id"],
                              "answer": x["answer"], "key": r["key"], "conds": sorted(shown[(fmt, r["id"], r["key"])]),
                              "written": written, "own": r["own"], "is_own": False, "prefix": r["prefix"],
                              "fallback": bool(r.get("fallback")), "frame": 1, "m": m}) + "\n")
    return counts


def _md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def main(argv=None, engine=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="the run's model (its configuration row's)")
    ap.add_argument("--runs", required=True, help="the draw-1 run files of one cell, comma-separated")
    ap.add_argument("--margins", required=True, help="the scorer's files on those runs, comma-separated")
    ap.add_argument("--n", type=int, default=500, help="pairs per presentation")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--end-k", type=int, default=2000, help="the top tokens summed for the number's end")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    runs, margins = a.runs.split(","), a.margins.split(",")
    cfg = read_runs(runs)[0]
    if cfg.get("model") != a.model:
        raise SystemExit(f"--model {a.model} is not the run's model {cfg.get('model')}")
    if engine is None:
        from .pilot_vllm import Engine

        kw = {k: cfg[k] for k in ("attention_backend", "moe_backend") if cfg.get(k)}
        engine = Engine(a.model, int(cfg.get("max_len", "4096")), int(cfg.get("tp", "1")),
                        max_logprobs=max(20, a.end_k), **kw)
    t0 = time.time()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w") as f:
        conf = {k: str(v) for k, v in vars(a).items()}
        conf.update(runs_md5=",".join(_md5(p) for p in runs), margins_md5=",".join(_md5(p) for p in margins))
        f.write(json.dumps({"config": conf}) + "\n")
        out = RowCount(f)  # draft 6.6 (section 13): the file's rows and problems, for its closing row
        counts = whole(engine, runs, margins, a.n, a.seed, a.end_k, out)
        f.write(out.close_row())
    for fmt, c in counts.items():
        d = c.pop("diffs")
        mu = sum(d) / len(d) if d else float("nan")
        s = math.sqrt(sum((v - mu) ** 2 for v in d) / (len(d) - 1)) if len(d) > 1 else float("nan")
        print(f"{cfg['task']} {fmt}: {json.dumps(c)}; scorer less runner, whole number: mean {mu:+.4f}, SD {s:.4f}",
              flush=True)
    print(f"v2_whole: done in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
