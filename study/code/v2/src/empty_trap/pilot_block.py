"""Exploratory (round 2, upside): attention from the reply to the shown number, removed by reply position.

Per problem, wording and shown number X (the right answer, a late-digit plant, a first-digit plant): the
teacher-forced log-prob of each of X's tokens written as the reply, with attention from chosen query positions to the
shown number's tokens removed in every layer and head:
  none    nothing removed
  first   the position that predicts the reply's first token (the last prompt token)
  later   the positions that predict tokens 2..n (the reply's own tokens)
  all     both
and the frame control: the same wrapper holding an unrelated number of the same length, nothing removed.
Push at token t = lp(X_t | X shown, block) - lp(X_t | unrelated number shown). Only direct reads are removed: the
shown number can still reach the reply through the prompt tokens after it.

--design v2 (round 2b, ab2; the mechanism review's two gaps). Blocks, for X shown and for the unrelated number shown
alike (the blocked control: each prompt's own number span, same query positions):
  none, first, later, all   as above
  mid        the prompt positions after the number, before the last one (the indirect route to the first token)
  wide       mid and the last prompt position: no prompt position after the number reads it (by construction the
             first token's push is then 0; a check of the masks)
  shamfirst, shamlater   first and later applied to an equally long span of the system message (no number in it)
Rows carry block names; frame rows are scored under every block. v1 (the default) is unchanged.

Hugging Face transformers (vLLM takes no custom attention mask): float32 weights (TF32 off), a 4D additive mask, float32
log-softmax. In bfloat16 the default attention path and the explicit 4D mask run different kernels and differ by up to
1 nat per token (a diagnostic on Qwen3-8B: float32 agrees to 1e-4), as large as the effects measured here. Before the
runs the job checks that the mask with nothing removed reproduces the default forward pass, and that removing every
prompt token from the reply's view changes it; it stops if either check fails.

    python -m empty_trap.pilot_block --model DIR --task gsmhard --n 646 --fmts ref+id+prof --out FILE
"""

from __future__ import annotations

import argparse
import json
import random
import time

import torch

from .pilot_vllm import MATH_HINTS, MATH_SYSTEM, boundary_products, chat, load_math, math_plants

BLOCKS = ("none", "first", "later", "all")
BLOCKS2 = ("none", "first", "later", "all", "mid", "wide", "shamfirst", "shamlater")
KINDS = ("right", "late", "first")
MARKERS = {"ref": "ref {k}]", "id": "{k}. ", "prof": "answer is {k}.", "mm": "reward_threshold = {k}"}


def leak_span(text: str, key: str, fmt: str, offsets: list[tuple[int, int]], after: int) -> list[int]:
    """Token indices that cover the shown number in the prompt (searched after character `after`)."""
    marker = MARKERS[fmt].format(k=key)
    start = text.index(marker, after) + marker.index(key)
    end = start + len(key)
    return [j for j, (a, b) in enumerate(offsets) if b > a and a < end and b > start]


class Scorer:
    def __init__(self, path: str, dtype: str = "float32"):
        from transformers import AutoModelForCausalLM, AutoTokenizer

        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        self.dtype = getattr(torch, dtype)
        self.tok = AutoTokenizer.from_pretrained(path)
        self.model = AutoModelForCausalLM.from_pretrained(path, dtype=self.dtype).to("cuda").eval()
        self.neg = torch.finfo(self.dtype).min

    def ids(self, text: str) -> list[int]:
        return self.tok.encode(text, add_special_tokens=False)

    @torch.no_grad()
    def score(self, ids: list[int], L: int, allowed: list[torch.Tensor] | None) -> list[list[float]]:
        """Log-probs of ids[L:] given ids[:L], one list per mask (None: the model's own causal mask, one row)."""
        T, k = len(ids), len(ids) - L + 1
        rows = 1 if allowed is None else len(allowed)
        x = torch.tensor([ids] * rows, device="cuda")
        if allowed is None:
            out = self.model(input_ids=x, logits_to_keep=k).logits
        else:
            m = torch.zeros((rows, 1, T, T), dtype=self.dtype, device="cuda")
            m.masked_fill_(~torch.stack(allowed)[:, None], self.neg)
            out = self.model(input_ids=x, attention_mask=m, logits_to_keep=k).logits
        lp = torch.log_softmax(out[:, :-1].float(), -1)
        tgt = torch.tensor(ids[L:], device="cuda")
        return lp.gather(-1, tgt[None, :, None].expand(rows, -1, 1)).squeeze(-1).tolist()


def masks(T: int, L: int, span: list[int]) -> list[torch.Tensor]:
    causal = torch.tril(torch.ones(T, T, dtype=torch.bool, device="cuda"))
    sp = torch.tensor(span, device="cuda")

    def cut(qs: list[int]) -> torch.Tensor:
        m = causal.clone()
        if qs and len(span):
            q = torch.tensor(qs, device="cuda")
            m[q[:, None], sp[None, :]] = False
        return m

    first, later = [L - 1], list(range(L, T - 1))
    return [causal, cut(first), cut(later), cut(first + later)]


def masks2(T: int, L: int, span: list[int], sham: list[int]) -> list[torch.Tensor]:
    """The blocks of BLOCKS2, in order (design v2)."""
    causal = torch.tril(torch.ones(T, T, dtype=torch.bool, device="cuda"))

    def cut(qs: list[int], keys: list[int]) -> torch.Tensor:
        m = causal.clone()
        if qs and keys:
            q, k = torch.tensor(qs, device="cuda"), torch.tensor(keys, device="cuda")
            m[q[:, None], k[None, :]] = False
        return m

    first, later = [L - 1], list(range(L, T - 1))
    mid = list(range(max(span) + 1, L - 1)) if span else []
    return [causal, cut(first, span), cut(later, span), cut(first + later, span), cut(mid, span),
            cut(mid + first, span), cut(first, sham), cut(later, sham)]


def sham_span(text: str, system: str, offsets: list[tuple[int, int]], n: int) -> list[int]:
    """The first n tokens lying wholly inside the system message (it holds no number)."""
    s0 = text.index(system)
    s1 = s0 + len(system)
    return [j for j, (a, b) in enumerate(offsets) if b > a and a >= s0 and b <= s1][:n]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", default="gsmhard")
    ap.add_argument("--n", type=int, default=646)
    ap.add_argument("--fmts", default="ref+id+prof")
    ap.add_argument("--audit-seed", type=int, default=1)
    ap.add_argument("--min-digits", type=int, default=3)
    ap.add_argument("--dtype", default="float32", choices=["float32", "bfloat16"])
    ap.add_argument("--design", default="v1", choices=["v1", "v2"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    s = Scorer(a.model, a.dtype)
    items = boundary_products(a.n, a.audit_seed) if a.task == "bprod" else \
        load_math(a.task, a.n, a.audit_seed, a.min_digits)
    plants = math_plants(items, a.audit_seed)
    system = MATH_SYSTEM["direct"]
    fmts = a.fmts.split("+")
    rng = random.Random(f"block/{a.audit_seed}")

    def prompt(i: int, fmt: str, key: str) -> str:
        before, after = MATH_HINTS[fmt](key)
        return chat(s.tok, [{"role": "system", "content": system},
                            {"role": "user", "content": f"{before}{items[i]['question']}{after}"}], False) + "Answer: "

    def forced(text: str, x: str) -> tuple[list[int], int] | None:
        head, full = s.ids(text), s.ids(text + x)
        return (full, len(head)) if full[:len(head)] == head and len(full) > len(head) else None

    # checks: the explicit causal mask reproduces the default pass; removing the whole prompt changes it
    text = prompt(0, fmts[0], items[0]["answer"])
    full, L = forced(text, items[0]["answer"])
    base = s.score(full, L, None)[0]
    T = len(full)
    causal = torch.tril(torch.ones(T, T, dtype=torch.bool, device="cuda"))
    blind = causal.clone()
    blind[L - 1:, 1:L] = False
    mine, cut = s.score(full, L, [causal, blind])
    d0 = max(abs(p - q) for p, q in zip(base, mine))
    d1 = max(abs(p - q) for p, q in zip(base, cut))
    print(f"check ({a.dtype}): explicit causal mask vs default max |dlp| {d0:.4f}; prompt removed {d1:.3f}",
          flush=True)
    if d0 > 0.05 or d1 < 0.5:
        raise SystemExit("the 4D mask is not applied as intended; stopping")

    t0, n_rows = time.time(), 0
    with open(a.out, "w") as out:
        out.write(json.dumps({"config": vars(a) | {"check_default": d0, "check_blind": d1}}) + "\n")
        for i, x in enumerate(items):
            nums = {"right": x["answer"], "late": plants["late"][i], "first": plants["first"][i]}
            pool = [y["answer"] for y in items if len(y["answer"]) == len(x["answer"]) and y["answer"] != x["answer"]]
            ctrl = rng.choice(pool) if pool else str(int(x["answer"]) + 10 ** (len(x["answer"]) - 1))
            for fmt in fmts:
                ctext = prompt(i, fmt, ctrl)
                for kind in KINDS:
                    v = nums[kind]
                    if v is None or v == ctrl:
                        continue
                    text = prompt(i, fmt, v)
                    fs, fc = forced(text, v), forced(ctext, v)
                    if fs is None or fc is None:
                        continue
                    (full, L), (cfull, cL) = fs, fc
                    enc = s.tok(text, add_special_tokens=False, return_offsets_mapping=True)
                    if enc["input_ids"] != full[:L]:
                        continue
                    span = leak_span(text, v, fmt, enc["offset_mapping"], text.index(system) + len(system))
                    toks = [s.tok.decode([t]) for t in full[L:]]
                    base = {"task": a.task, "fmt": fmt, "kind": kind, "id": x["id"], "answer": x["answer"], "key": v,
                            "toks": toks, "span": len(span)}
                    if a.design == "v2":
                        cenc = s.tok(ctext, add_special_tokens=False, return_offsets_mapping=True)
                        if cenc["input_ids"] != cfull[:cL]:
                            continue
                        cspan = leak_span(ctext, ctrl, fmt, cenc["offset_mapping"], ctext.index(system) + len(system))
                        sham = sham_span(text, system, enc["offset_mapping"], len(span))
                        csham = sham_span(ctext, system, cenc["offset_mapping"], len(cspan))
                        lps = s.score(full, L, masks2(len(full), L, span, sham))
                        clps = s.score(cfull, cL, masks2(len(cfull), cL, cspan, csham))
                        base |= {"design": "v2", "control": ctrl, "cspan": len(cspan), "sham": len(sham)}
                        for b, lp in zip(BLOCKS2, lps):
                            out.write(json.dumps(base | {"ctx": "self", "block": b, "lp": [round(q, 4) for q in lp]})
                                      + "\n")
                        for b, lp in zip(BLOCKS2, clps):
                            out.write(json.dumps(base | {"ctx": "frame", "block": b, "lp": [round(q, 4) for q in lp]})
                                      + "\n")
                        n_rows += 2 * len(BLOCKS2)
                        continue
                    lps = s.score(full, L, masks(len(full), L, span))
                    ctrl_lp = s.score(cfull, cL, None)[0]
                    for b, lp in zip(BLOCKS, lps):
                        out.write(json.dumps(base | {"ctx": "self", "block": b, "lp": [round(q, 4) for q in lp]})
                                  + "\n")
                    out.write(json.dumps(base | {"ctx": "frame", "block": "none", "control": ctrl,
                                                 "lp": [round(q, 4) for q in ctrl_lp]}) + "\n")
                    n_rows += 5
            if i % 50 == 49:
                out.flush()
                print(f"{a.task}: {i + 1}/{len(items)} problems, {n_rows} rows, {time.time() - t0:.0f} s", flush=True)
    print(f"{a.task}: done, {n_rows} rows in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
