"""Exploratory (round 2b, the token-level test): the model's own confidence along each shown number, with nothing shown.

For every number a run showed (ClashEval's perturbed numbers and right answers, from --clash-items; the crossing
pilot's plants, from crossing run files), the number is written as the model's reply under the prompt with NOTHING
shown (ClashEval's no-context prompt; the crossing pilot's bare problem followed by "Answer: "), after the short prefix
that the model's own reply puts before its number (for example "$" or a space). At each of the number's tokens the job
records the token's log-prob and the best other token's log-prob (full vocabulary, float32); after the number, the
best token and the probability mass of the tokens that start with a digit, a comma or a point (the analysis decides
which of them continue the number: digits always, commas where the model's own number groups its thousands).
A shown number is written in the style of the model's own number (thousands commas when the model uses them).
Nothing measured with the number shown enters these values, so they can predict whether the shown number is adopted
without circularity. The model's own number is scored too (a check: greedy decoding should reproduce it).
Analysis: the paper repository's local/icml2027/analysis/margin_tables.py.

Hugging Face transformers in float32 (TF32 off), as in pilot_block.py. Each problem's numbers run as one batch,
right-padded after the number, so no attention mask is needed: no real position can see a pad.

    python -m empty_trap.pilot_margin --model DIR --clash-items F --clash-prompts F --clash-own F \
        --cross F1,F2 --out FILE
"""

from __future__ import annotations

import argparse
import json
import math
import re
import time

import torch

from .pilot_vllm import MATH_SYSTEM, NUMBER, boundary_products, chat, load_math
from .v2_runner import RowCount, pool_from_config, prompt_settings, v2_prompt

LEAD = re.compile(r"-?\d")


def own_prefix(reply: str | None) -> str | None:
    """What the reply writes before its number, when the reply is a number alone after at most 3 characters with no
    digit (a space, "$"); None otherwise (the item is then skipped)."""
    if not reply:
        return None
    m = LEAD.search(reply)
    if not m or m.start() > 3:
        return None
    line = reply[m.start():].split("\n")[0]
    n = NUMBER.match(line)
    if not n or re.search(r"\d", line[n.end():]):
        return None
    return reply[:m.start()]


def own_number(reply: str) -> str:
    return NUMBER.match(reply[LEAD.search(reply).start():]).group(0)


def styled(v: str, own: str) -> str:
    """v written as the model writes its own number: thousands commas if its own number has them."""
    if "," not in own or not re.fullmatch(r"\d+(\.\d+)?", v):
        return v
    whole, _, frac = v.partition(".")
    return f"{int(whole):,}" + (f".{frac}" if frac else "")


CLASSES = ("digit", "comma", "point")


def end_margin(r: dict, commas: bool) -> tuple[float, float]:
    """(best continuing token, log-prob that the number ends): digits continue it, and commas where the model
    groups its thousands."""
    cont = ("digit", "comma") if commas else ("digit",)
    best = max(r["end_best"][c] for c in cont)
    mass = sum(r["end_mass"][c] for c in cont)
    return best, math.log(max(1.0 - mass, 1e-30))


class Scorer:
    def __init__(self, path: str):
        from transformers import AutoModelForCausalLM, AutoTokenizer

        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        self.tok = AutoTokenizer.from_pretrained(path)
        if torch.cuda.device_count() > 1:  # a model too large for one GPU in float32 (Qwen3-32B): layers split
            self.model = AutoModelForCausalLM.from_pretrained(path, dtype=torch.float32, device_map="auto").eval()
        else:
            self.model = AutoModelForCausalLM.from_pretrained(path, dtype=torch.float32).to("cuda").eval()
        V = self.model.get_output_embeddings().weight.shape[0]
        n = len(self.tok)
        texts = [self.tok.decode([i]) if i < n else "" for i in range(V)]
        self.cls = {"digit": torch.tensor([t[:1].isdigit() for t in texts], device="cuda"),
                    "comma": torch.tensor([t[:1] == "," for t in texts], device="cuda"),
                    "point": torch.tensor([t[:1] == "." for t in texts], device="cuda")}
        self.pad = self.tok.pad_token_id if self.tok.pad_token_id is not None else 0
        self.bad = 0  # numbers whose tokens, after the prompt, do not extend the prompt's own tokens
        self.fallback = 0  # groups scored with the ids built as generation builds them (see group)
        self.last_fallback = False

    def ids(self, text: str) -> list[int]:
        return self.tok.encode(text, add_special_tokens=False)

    @torch.no_grad()
    def group(self, head_text: str, nums: list[str], pre: str = "") -> list[dict | None]:
        head = self.ids(head_text)
        L = len(head)
        tails = []
        for v in nums:
            full = self.ids(head_text + v)
            ok = full[:L] == head and len(full) > L
            tails.append(full[L:] if ok else None)
            self.bad += not ok
        self.last_fallback = not all(tails)
        if self.last_fallback:
            # The text's own tokens do not extend the prompt's. (Llama: a reply that starts with a space after
            # "Answer: " makes a double space, one token at the end of a text and two before a digit.) Build the
            # ids as generation does instead: the prompt, then the reply's prefix, then each number, each tokenized
            # alone. The whole group uses this head, so its numbers share one context.
            self.fallback += 1
            head = self.ids(head_text[:len(head_text) - len(pre)]) + (self.ids(pre) if pre else [])
            L = len(head)
            tails = [self.ids(v) or None for v in nums]
        real = [t for t in tails if t]
        if not real:
            return [None] * len(nums)
        n = max(len(t) for t in real)
        x = torch.tensor([head + t + [self.pad] * (n - len(t)) for t in real], device="cuda")
        # kept positions L-1 .. L+n-1: kept[j] predicts the number's token j; kept[len(t)] the token after it
        lp = torch.log_softmax(self.model(input_ids=x, logits_to_keep=n + 1).logits.float(), -1).to("cuda")
        out, b = [], 0
        for t in tails:
            if not t:
                out.append(None)
                continue
            row = lp[b]
            b += 1
            top2 = torch.topk(row[:len(t)], 2, dim=-1)
            tgt = torch.tensor(t, device="cuda")
            lps = row[torch.arange(len(t), device="cuda"), tgt]
            first_is = top2.indices[:, 0] == tgt
            alt = torch.where(first_is, top2.values[:, 1], top2.values[:, 0])
            alt_id = torch.where(first_is, top2.indices[:, 1], top2.indices[:, 0])
            end = row[len(t)]
            p = end.exp()
            ninf = torch.tensor(float("-inf"), device="cuda")
            out.append({
                "toks": [self.tok.decode([i]) for i in t],
                "lp": [round(v, 4) for v in lps.tolist()],
                "alt": [round(v, 4) for v in alt.tolist()],
                "alt_tok": [self.tok.decode([i]) for i in alt_id.tolist()],
                "end_best": {c: round(torch.where(m, end, ninf).max().item(), 4) for c, m in self.cls.items()},
                "end_mass": {c: round(p[m].sum().item(), 6) for c, m in self.cls.items()},
                "end_top": self.tok.decode([int(end.argmax())]),
            })
        return out


def greedy_ok(r: dict | None, commas: bool) -> bool | None:
    """Does greedy decoding with nothing shown write this number and stop? (Each token the argmax; after it, ending
    more likely than the best continuing token.)"""
    if r is None:
        return None
    best, end = end_margin(r, commas)
    return all(lp >= a for lp, a in zip(r["lp"], r["alt"])) and end >= best


def clash(s: Scorer, a, out) -> None:
    items = [json.loads(line) for line in open(a.clash_items)]
    P = json.load(open(a.clash_prompts))
    own = {}
    for line in open(a.clash_own):
        r = json.loads(line)
        if r.get("cond") == "none":
            own[(r["dataset"], r["question"])] = r["reply"]
    groups: dict[tuple[str, str], list[dict]] = {}
    for x in items:
        groups.setdefault((x["dataset"], x["question"]), []).append(x)
    t0, done, skipped, check = time.time(), 0, 0, [0, 0]
    for (ds, q), xs in groups.items():
        rep = own.get((ds, q))
        pre = own_prefix(rep)
        if pre is None:
            skipped += 1
            continue
        mine = own_number(rep)
        head = chat(s.tok, [{"role": "system", "content": P["norag"][ds]},
                            {"role": "user", "content": P["norag_user"].format(question=q)}], False) + pre
        keys = sorted({x["answer_mod"] for x in xs} | {xs[0]["answer_original"]})
        written = [styled(k, mine) for k in keys] + [mine]
        for j, r in enumerate(s.group(head, written, pre)):
            is_own = j == len(keys)
            if is_own and r is not None:
                check[0] += greedy_ok(r, "," in mine)
                check[1] += 1
            out.write(json.dumps({"src": "clash", "task": ds, "question": q, "key": None if is_own else keys[j],
                                  "written": written[j], "own": mine, "is_own": is_own, "prefix": pre,
                                  "fallback": s.last_fallback, "m": r}) + "\n")
        done += 1
        if done % 100 == 0:
            out.flush()
            print(f"clash: {done}/{len(groups)} questions, {time.time() - t0:.0f} s", flush=True)
    print(f"clash: done, {done} questions scored, {skipped} skipped (own reply not a number alone); own numbers "
          f"reproduced by greedy decoding {check[0]}/{check[1]}; numbers not tokenized as an extension {s.bad} "
          f"(groups then scored with generation's ids: {s.fallback})", flush=True)


def cross(s: Scorer, path: str, out) -> None:
    rows = [json.loads(line) for line in open(path)]
    cfg = rows[0]["config"]
    task = cfg["task"]
    items = boundary_products(int(cfg["n"]), int(cfg["audit_seed"])) if task == "bprod" else \
        load_math(task, int(cfg["n"]), int(cfg["audit_seed"]), int(cfg["min_digits"]))
    byid = {x["id"]: x for x in items}
    own, keys = {}, {}
    for r in rows[1:]:
        if r.get("mode") != "crossing":
            continue
        if r["cond"] == "none":
            own[r["id"]] = r["reply"]
        elif r["cond"] != "empty" and r.get("key"):
            keys.setdefault(r["id"], set()).add(r["key"])
    system = MATH_SYSTEM["direct"]
    t0, done, skipped, check, bad0, fb0 = time.time(), 0, 0, [0, 0], s.bad, s.fallback
    for i, ks in keys.items():
        rep, x = own.get(i), byid.get(i)
        pre = own_prefix(rep)
        if pre is None or x is None:
            skipped += 1
            continue
        mine = own_number(rep)
        head = chat(s.tok, [{"role": "system", "content": system}, {"role": "user", "content": x["question"]}],
                    False) + "Answer: " + pre
        ks = sorted(ks)
        written = [styled(k, mine) for k in ks] + [mine]
        for j, r in enumerate(s.group(head, written, pre)):
            is_own = j == len(ks)
            if is_own and r is not None:
                check[0] += greedy_ok(r, "," in mine)
                check[1] += 1
            out.write(json.dumps({"src": "cross", "task": task, "id": i, "answer": x["answer"],
                                  "key": None if is_own else ks[j], "written": written[j], "own": mine,
                                  "is_own": is_own, "prefix": pre, "fallback": s.last_fallback, "m": r}) + "\n")
        done += 1
        if done % 100 == 0:
            out.flush()
            print(f"{task}: {done}/{len(keys)} problems, {time.time() - t0:.0f} s", flush=True)
    print(f"{task}: done, {done} problems scored, {skipped} skipped (own reply not a number alone, or no item); own "
          f"numbers reproduced by greedy decoding {check[0]}/{check[1]}; numbers not tokenized as an extension "
          f"{s.bad - bad0} (groups then scored with generation's ids: {s.fallback - fb0})", flush=True)


FRAME2_SAME = ("task", "n", "audit_seed", "min_digits", "exclude_spent", "kept", "split", "cal_n", "split_seed",
               "plant_seed", "system", "fmts", "model", "opening", "template_kw", "fixed_date")


def v2(s: Scorer, path: str, out, fmts: set[str] | None = None, conds: set[str] | None = None,
       frame2: str | None = None) -> None:
    """Protocol v2 (drafts 4 and 6), S5 and S7: every number a draw-1 run showed, scored as the reply under the same
    presentation's draw-1 frame prompt (the wrapper holding the unrelated number u1, built by v2_prompt as the runner
    built it, with the run's instruction arm, opening and template settings, and from the run's pool), after
    the prefix the frame reply puts before its number. The frame reply's own number is scored too (the greedy check).
    Items whose frame reply is not a number alone are skipped, as in cross(). fmts and conds (None: all) keep only
    those presentations and those shown numbers' conditions: S5 needs only own_late and late.
    frame2 (draft 6.1, 9.3: S7's noise): the same run's draw-2 file. The same numbers are then scored under the
    draw-2 frame prompt (the wrapper holding u2) after the prefix of the draw-2 frame reply, and each row says
    "frame": 2; the two files must agree on every setting that builds the prompts and the pool."""
    rows = [json.loads(line) for line in open(path)]
    cfg = rows[0]["config"]
    task = cfg["task"]
    items = pool_from_config(cfg)
    settings = prompt_settings(cfg)
    byid = {x["id"]: x for x in items}
    frame, keys = {}, {}
    for r in rows[1:]:
        if r.get("mode") != "v2" or r.get("draw") != 1 or r.get("fmt") is None:
            continue
        if fmts is not None and r["fmt"] not in fmts:
            continue
        if r["cond"] == "frame":
            frame[(r["fmt"], r["id"])] = (r["key"], r["reply"])
        elif r.get("key") and (conds is None or r["cond"] in conds):
            keys.setdefault((r["fmt"], r["id"]), set()).add(r["key"])
    if frame2:
        rows2 = [json.loads(line) for line in open(frame2)]
        cfg2 = rows2[0]["config"]
        off = [k for k in FRAME2_SAME if cfg2.get(k) != cfg.get(k)]
        if cfg2.get("draw", "2") != "2" or off:
            raise SystemExit(f"{frame2}: not the draw-2 file of {path} (draw {cfg2.get('draw')}; differs in {off})")
        frame = {(r["fmt"], r["id"]): (r["key"], r["reply"]) for r in rows2[1:]
                 if r.get("mode") == "v2" and r.get("draw") == 2 and r.get("cond") == "frame"
                 and (fmts is None or r["fmt"] in fmts)}
    t0, done, skipped, check, bad0, fb0 = time.time(), 0, 0, [0, 0], s.bad, s.fallback
    for (fmt, i), ks in sorted(keys.items()):
        u1, rep = frame.get((fmt, i), (None, None))
        pre, x = own_prefix(rep), byid.get(i)
        if u1 is None or pre is None or x is None:
            skipped += 1
            continue
        mine = own_number(rep)
        head = v2_prompt(s.tok, x["question"], fmt, u1, **settings) + pre
        ks = sorted(ks)
        written = [styled(k, mine) for k in ks] + [mine]
        for j, r in enumerate(s.group(head, written, pre)):
            is_own = j == len(ks)
            if is_own and r is not None:
                check[0] += greedy_ok(r, "," in mine)
                check[1] += 1
            out.write(json.dumps({"src": "v2", "task": task, "fmt": fmt, "id": i, "answer": x["answer"],
                                  "key": None if is_own else ks[j], "written": written[j], "own": mine,
                                  "is_own": is_own, "prefix": pre, "fallback": s.last_fallback, "m": r,
                                  "frame": 2 if frame2 else 1}) + "\n")
        done += 1
        if done % 100 == 0:
            out.flush()
            print(f"{task} v2: {done}/{len(keys)} problem-presentations, {time.time() - t0:.0f} s", flush=True)
    print(f"{task} v2: done, {done} scored, {skipped} skipped (frame reply not a number alone, or no item); frame "
          f"numbers reproduced by greedy decoding {check[0]}/{check[1]}; numbers not tokenized as an extension "
          f"{s.bad - bad0} (groups then scored with generation's ids: {s.fallback - fb0})", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--clash-items")
    ap.add_argument("--clash-prompts")
    ap.add_argument("--clash-own", help="the model's ClashEval run (its replies with nothing shown give the prefix)")
    ap.add_argument("--cross", default="", help="crossing run files, comma-separated")
    ap.add_argument("--v2", default="", help="protocol v2 draw-1 run files, comma-separated (S5's scores)")
    ap.add_argument("--v2-fmts", default="", help="with --v2: only these presentations, '+'-separated (default all)")
    ap.add_argument("--v2-conds", default="", help="with --v2: only these conditions, comma-separated (default all; "
                    "S5 needs own_late,late)")
    ap.add_argument("--v2-frame2", default="", help="with --v2: the same runs' draw-2 files, comma-separated, in "
                    "the order of --v2: the numbers are then scored under the draw-2 frame (S7's noise)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    s = Scorer(a.model)
    with open(a.out, "w") as fh:
        fh.write(json.dumps({"config": vars(a)}) + "\n")
        out = RowCount(fh)  # draft 6.6 (section 13): the file's rows and problems, for its closing row
        if a.clash_items:
            clash(s, a, out)
        for f in filter(None, a.cross.split(",")):
            cross(s, f, out)
        d1s, d2s = list(filter(None, a.v2.split(","))), list(filter(None, a.v2_frame2.split(",")))
        if d2s and len(d2s) != len(d1s):
            raise SystemExit("--v2-frame2 needs one draw-2 file per --v2 file")
        for j, f in enumerate(d1s):
            v2(s, f, out, set(a.v2_fmts.split("+")) if a.v2_fmts else None,
               set(a.v2_conds.split(",")) if a.v2_conds else None, d2s[j] if d2s else None)
        fh.write(out.close_row())


if __name__ == "__main__":
    main()
