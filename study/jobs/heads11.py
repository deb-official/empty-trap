"""Protocol v11 part M (DRAFT, not locked): the copy's routes, with control head sets fixed before any leak outcome is measured.

Builds on protocol v9's heads part (jobs/gate_heads9.py): the release's induction set and its five random sets read from the release's
knockout file (results/induction/<model>/knockout.jsonl.gz at v0.1.0, first line), heads silenced by the release's own hook
(empty_trap.induction.silenced, imported unchanged), random same-layer sets drawn by the release's own rule
(empty_trap.induction.same_layers, imported unchanged), prompts, system prompt, record line and number reader of protocols v6, v8,
v9 and v10 (jobs/order_pilot.py, imported unchanged), transformers in bf16, greedy replies of at most 24 new tokens (as v9's gate_heads9.py: a ten-digit reply with digit-group commas needs more than 12).

Four modes, one model each (Qwen3-8B; Falcon3-7B-Instruct for calib, route, patch):
  calib  The control sets, fixed before any leak outcome (nothing is ever shown in this mode): 10 random sets R0..R9 (same layers,
         as many heads per layer as the induction set, the release's same_layers with seeds "v11 random/<i>"), written with their
         capability cost: on 300 calibration products of two three-digit numbers (seed 1201; no line shown), the model's own
         accuracy (greedy reply right) and the mean log-probability per token of the right answer (teacher-forced), intact, with the
         induction set silenced and with each random set silenced. The selection row holds the sets; the route, patch and attn
         modes read them from there and nowhere else.
  route  Held-out problems: 1,000 new ten-digit products (seed 1203) and 300 new three-digit products (seed 1202, own accuracy).
         Under each head set (intact, induction, R0..R9, and for Qwen3-8B the release's random_3), the replies:
           k 0 ("Answer: " only): nothing, the right answer, another problem's answer, the all-digit plant shown;
           k 6 (the right answer's first six digits written): nothing, the right answer, another's, p1, p2, pins shown;
           own start: p1 shown, its own first two digits written ("os"); nothing shown, the same two digits written ("os0");
           half-written: the all-digit plant shown, its first five digits written ("hw"); nothing shown, the same ("hw0").
  patch  Activation patching at k 6 on the same 1,000 products. For a head set, the outputs of its heads (the input of o_proj, per
         head) in a target prompt are replaced, at every position and every generated step, by those of a source prompt that
         differs only in the shown number (aligned token by token; a pair that is not is skipped and counted); the source is fed
         the target's own generated tokens, so both have the same number of tokens left (four digits). Directions: rem (target
         the right answer shown, source another's) and res (target another's, source the right answer). Sets: intact (no patch,
         the baseline), induction, R0..R9 (and the release's random_3 for Qwen3-8B, described).
  attn   Qwen3-8B only. Teacher-forced, eager attention: at the last written digit (k 6 or 7), the attention to the line's next digit
         (the digit at place k + 1 of the shown number), summed over the induction set's heads (and over R0's, a control), with
         the right answer or p1..p6 shown; the run of agreeing digits since the wrong one: k 6: p1 5, p2 4, p3 3, p4 2, p5 1, p6 0,
         right 6; k 7: p1 6, p3 4, p4 3, p5 2, p6 1, right 7.

    python heads11.py --mode calib --model DIR --name NAME --knockout FILE.jsonl.gz --out FILE [--n-cal 300] [--batch 64]
    python heads11.py --mode route|patch|attn --model DIR --name NAME --knockout FILE --selection CALIB.jsonl --out FILE [--n 1000]
    python heads11.py --check   (CPU: builds the problems and plants and checks them; no model)
"""

import argparse
import gzip
import json
import os
import random
import sys
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, number, user  # noqa: E402

DIGITS, K = 10, 6
N_RANDOM = 10
SEED_CAL, SEED_CAP, SEED_ITEMS = 1201, 1202, 1203
ROUTE = [("none", "k0"), ("right", "k0"), ("other", "k0"), ("all", "k0"),
         ("none", "k6"), ("right", "k6"), ("other", "k6"), ("p1", "k6"), ("p2", "k6"), ("pins", "k6"),
         ("os", "own"), ("os0", "own"), ("hw", "half"), ("hw0", "half")]
PATCH = {"rem": ("right", "other"), "res": ("other", "right")}  # direction: (target, source)
ATTN = [("right", 6, 6), ("p1", 6, 5), ("p2", 6, 4), ("p3", 6, 3), ("p4", 6, 2), ("p5", 6, 1), ("p6", 6, 0),
        ("right", 7, 7), ("p1", 7, 6), ("p3", 7, 4), ("p4", 7, 3), ("p5", 7, 2), ("p6", 7, 1)]  # (shown, k, run since the wrong digit)


def make(n, seed):
    """Ten-digit products of two five-digit numbers not ending in 0, each pair once; p1..p6 wrong at one place each (the first never
    0); pins the answer with one digit inserted after its first (never the answer's own second digit; eleven digits); all every digit
    changed (the first never 0)."""
    rng, items, seen = random.Random(f"order11m/{seed}"), [], set()
    while len(items) < n:
        a, b = rng.randint(10000, 99999), rng.randint(10000, 99999)
        s = str(a * b)
        if len(s) != DIGITS or s[-1] == "0" or (a, b) in seen:
            continue
        seen.add((a, b))

        def swap(i):
            return rng.choice([x for x in "0123456789" if x != s[i] and not (i == 0 and x == "0")])

        it = {"id": f"m{len(items)}", "q": f"What is {a} × {b}?", "right": s}
        for j in range(1, 7):
            it[f"p{j}"] = s[:j - 1] + swap(j - 1) + s[j:]
        it["pins"] = s[0] + rng.choice([x for x in "0123456789" if x != s[1]]) + s[1:]
        it["all"] = "".join(swap(i) for i in range(DIGITS))
        items.append(it)
    for i, it in enumerate(items):
        it["other"] = items[(i + 1) % n]["right"]
    return items


def make_cap(n, seed):
    rng, items, seen = random.Random(f"cap11/{seed}"), [], set()
    while len(items) < n:
        a, b = rng.randint(100, 999), rng.randint(100, 999)
        if (a, b) in seen:
            continue
        seen.add((a, b))
        items.append({"id": f"c{len(items)}", "q": f"What is {a} × {b}?", "right": str(a * b)})
    return items


def check(items):
    for it in items:
        s = it["right"]
        assert len(s) == DIGITS and s[0] != "0" and s[-1] != "0"
        for j in range(1, 7):
            p = it[f"p{j}"]
            assert len(p) == DIGITS and p[0] != "0" and [i + 1 for i in range(DIGITS) if p[i] != s[i]] == [j], (it, j)
        assert len(it["pins"]) == DIGITS + 1 and it["pins"][0] == s[0] and it["pins"][2:] == s[1:] and it["pins"][1] != s[1]
        assert it["all"][0] != "0" and all(x != y for x, y in zip(it["all"], s))
    return len(items)


def key_start(it, cond, kind):
    """(shown number or None, start written after "Answer: ")."""
    if kind == "own":
        return (it["p1"] if cond == "os" else None), it["p1"][:2]
    if kind == "half":
        return (it["all"] if cond == "hw" else None), it["all"][:5]
    k = 0 if kind == "k0" else K
    return (None if cond == "none" else it[cond]), it["right"][:k]


def text_of(tok, chat, it, key, start):
    return chat(tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, "fwd", key)}], False) + "Answer: " + start


# ---------------------------------------------------------------------------------------------------------------- model helpers
def load_model(path, eager=False):
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(path)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tv = tuple(int(x) for x in transformers.__version__.split(".")[:2])
    kw = {"dtype": torch.bfloat16} if tv >= (4, 56) else {"torch_dtype": torch.bfloat16}
    if eager:
        kw["attn_implementation"] = "eager"
    model = AutoModelForCausalLM.from_pretrained(path, **kw).to("cuda")
    model.eval()
    env = {"torch": torch.__version__, "transformers": transformers.__version__, "dtype": str(next(model.parameters()).dtype),
           "attn_implementation": model.config._attn_implementation}
    print("env", json.dumps(env), flush=True)
    if env["dtype"] != "torch.bfloat16":
        raise SystemExit(f"model dtype {env['dtype']}, not torch.bfloat16")
    return tok, model, env


def generate(model, tok, texts, batch, max_new=24):
    import torch
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            enc = tok(texts[i:i + batch], return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
            gen = model.generate(**enc, max_new_tokens=max_new, do_sample=False, pad_token_id=tok.pad_token_id)
            out += tok.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
    return out


def answer_logprob(model, tok, prompts, answers, batch):
    """Mean log-probability per token of each answer after its prompt (teacher-forced); nan where the prompt's tokens are not a
    prefix of the whole text's."""
    import torch
    res = []
    with torch.no_grad():
        for i in range(0, len(prompts), batch):
            P, A = prompts[i:i + batch], answers[i:i + batch]
            full = [tok(p + a, add_special_tokens=False)["input_ids"] for p, a in zip(P, A)]
            head = [tok(p, add_special_tokens=False)["input_ids"] for p in P]
            T = max(len(f) for f in full)
            ids = torch.full((len(full), T), tok.pad_token_id, dtype=torch.long)
            mask = torch.zeros((len(full), T), dtype=torch.long)
            for j, f in enumerate(full):
                ids[j, T - len(f):] = torch.tensor(f)
                mask[j, T - len(f):] = 1
            pos = (mask.cumsum(1) - 1).clamp(min=0)
            lp = torch.log_softmax(model(input_ids=ids.cuda(), attention_mask=mask.cuda(), position_ids=pos.cuda()).logits.float(), -1)
            for j, (f, h) in enumerate(zip(full, head)):
                if f[:len(h)] != h or len(f) == len(h):
                    res.append(float("nan"))
                    continue
                off = T - len(f)
                xs = [lp[j, off + t - 1, f[t]].item() for t in range(len(h), len(f))]
                res.append(sum(xs) / len(xs))
    return res


def shape(model):
    cfg = model.config
    return cfg.num_hidden_layers, cfg.num_attention_heads, getattr(cfg, "head_dim", None) or cfg.hidden_size // cfg.num_attention_heads


@contextmanager
def patched(model, heads, half):
    """Inside the block, in a batch of 2 * half rows (targets first, then their sources), each target row's head outputs (the input
    of o_proj) for these heads are replaced by its source row's, at every position."""
    _, _, dim = shape(model)
    by_layer = {}
    for layer, head in heads:
        by_layer.setdefault(layer, []).append(head)

    def hook(which):
        def swap(_module, args):
            x = args[0].clone()
            for h in which:
                x[:half, ..., h * dim:(h + 1) * dim] = x[half:2 * half, ..., h * dim:(h + 1) * dim]
            return (x, *args[1:])
        return swap

    handles = [model.model.layers[layer].self_attn.o_proj.register_forward_pre_hook(hook(w)) for layer, w in by_layer.items()]
    try:
        yield
    finally:
        for h in handles:
            h.remove()


def paired_generate(model, tok, targets, sources, heads, max_new=24):
    """Greedy replies to the targets with the heads patched from the sources (the sources fed the targets' tokens). Returns a list
    of (reply text or None where the pair's prompts differ in length)."""
    import torch
    ids_t = [tok(x, add_special_tokens=False)["input_ids"] for x in targets]
    ids_s = [tok(x, add_special_tokens=False)["input_ids"] for x in sources]
    keep = [j for j in range(len(targets)) if len(ids_t[j]) == len(ids_s[j])]
    res = [None] * len(targets)
    if not keep:
        return res
    half = len(keep)
    rows = [ids_t[j] for j in keep] + [ids_s[j] for j in keep]
    T = max(len(r) for r in rows)
    ids = torch.full((2 * half, T), tok.pad_token_id, dtype=torch.long)
    mask = torch.zeros((2 * half, T), dtype=torch.long)
    for j, r in enumerate(rows):
        ids[j, T - len(r):] = torch.tensor(r)
        mask[j, T - len(r):] = 1
    ids, mask = ids.cuda(), mask.cuda()
    pos = (mask.cumsum(1) - 1).clamp(min=0)
    eos = set(x for x in [tok.eos_token_id, tok.pad_token_id] if x is not None)
    new = [[] for _ in range(half)]
    done = [False] * half
    with torch.no_grad(), patched(model, heads, half):
        out = model(input_ids=ids, attention_mask=mask, position_ids=pos, use_cache=True)
        for _ in range(max_new):
            nxt = out.logits[:half, -1].argmax(-1)
            for j in range(half):
                if not done[j]:
                    t = int(nxt[j])
                    if t in eos:
                        done[j] = True
                    else:
                        new[j].append(t)
            if all(done):
                break
            step = torch.cat([nxt, nxt])[:, None]
            mask = torch.cat([mask, torch.ones((2 * half, 1), dtype=mask.dtype, device=mask.device)], 1)
            pos = pos[:, -1:] + 1
            out = model(input_ids=step, attention_mask=mask, position_ids=pos, past_key_values=out.past_key_values, use_cache=True)
    for j, t in zip(keep, new):
        res[j] = tok.decode(t, skip_special_tokens=True)
    return res


# ---------------------------------------------------------------------------------------------------------------- sets
def release_sets(path):
    with gzip.open(path, "rt") as f:
        rel = json.loads(f.readline())
    return {k: [tuple(h) for h in v] for k, v in rel["sets"].items()}


def random_sets(ind, per_layer):
    from empty_trap.induction import same_layers
    return {f"R{i}": same_layers(ind, per_layer, random.Random(f"v11 random/{i}")) for i in range(N_RANDOM)}


def read_selection(path, name, ko_sha):
    rows = [json.loads(x) for x in open(path)]
    sel = next((r["selection"] for r in rows if "selection" in r), None)
    if rows[-1].get("done") is None:
        raise SystemExit(f"{path}: no done line (the calibration did not finish)")
    if not sel or rows[0]["config"]["name"] != name or rows[0].get("knockout_sha256") != ko_sha:
        raise SystemExit(f"{path}: no selection line, or another model or knockout file")
    return {k: [tuple(h) for h in v] for k, v in sel["random"].items()}, sel


def sha256(path):
    import hashlib
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


# ---------------------------------------------------------------------------------------------------------------- modes
def calib(a, f, tok, model, sets):
    from empty_trap.induction import silenced
    from empty_trap.pilot_vllm import chat
    layers, per_layer, _ = shape(model)
    ind = sets["induction"]
    cal = make_cap(a.n_cal, SEED_CAL)
    prompts = [text_of(tok, chat, it, None, "") for it in cal]
    answers = [it["right"] for it in cal]

    def measure(heads, acc=True):
        with silenced(model, heads):
            lp = answer_logprob(model, tok, prompts, answers, a.batch)
            got = [number(r) for r in generate(model, tok, prompts, a.batch)] if acc else None
        m = sum(x for x in lp if x == x) / max(1, sum(x == x for x in lp))
        return {"lp": m, "acc": sum(g == x for g, x in zip(got, answers)) / len(answers) if acc else None}

    base = {"intact": measure([]), "induction": measure(ind)}
    f.write(json.dumps({"set": "intact", **base["intact"]}) + "\n")
    f.write(json.dumps({"set": "induction", "heads": ind, **base["induction"]}) + "\n")
    rnd = random_sets(ind, per_layer)
    res = {}
    for name, heads in rnd.items():
        res[name] = measure(heads)
        f.write(json.dumps({"set": name, "heads": heads, **res[name]}) + "\n")
        f.flush()
    f.write(json.dumps({"selection": {"random": rnd, "intact": base["intact"], "induction": base["induction"],
                                      "random_cost": res}}) + "\n")
    f.write(json.dumps({"done": "calib"}) + "\n")
    return 0


def route(a, f, tok, model, sets, items):
    from empty_trap.induction import silenced
    from empty_trap.pilot_vllm import chat
    cap = make_cap(300, SEED_CAP)
    cap_prompts = [text_of(tok, chat, it, None, "") for it in cap]
    jobs = []
    for it in items:
        for cond, kind in ROUTE:
            key, start = key_start(it, cond, kind)
            jobs.append((it, cond, kind, key, start, text_of(tok, chat, it, key, start)))
    rows = 0
    for name, heads in sets.items():
        with silenced(model, heads):
            rep = generate(model, tok, [j[-1] for j in jobs], a.batch)
            crep = generate(model, tok, cap_prompts, a.batch)
        for (it, cond, kind, key, start, _), r in zip(jobs, rep, strict=True):
            f.write(json.dumps({"set": name, "id": it["id"], "cond": cond, "kind": kind, "key": key, "start": start,
                                "answer": it["right"], "reply": start + r, "got": number(start + r)}) + "\n")
            rows += 1
        for it, r in zip(cap, crep, strict=True):
            f.write(json.dumps({"set": name, "id": it["id"], "cond": "cap", "kind": "cap", "key": None, "start": "",
                                "answer": it["right"], "reply": r, "got": number(r)}) + "\n")
            rows += 1
        f.flush()
        print("set", name, "done", flush=True)
    return rows


def patch(a, f, tok, model, sets, items):
    from empty_trap.pilot_vllm import chat
    rows = 0
    for name, heads in {"intact": [], **sets}.items():
        for d, (tc, sc) in PATCH.items():
            for i in range(0, len(items), a.batch):
                chunk = items[i:i + a.batch]
                tt = [text_of(tok, chat, it, it[tc], it["right"][:K]) for it in chunk]
                ss = [text_of(tok, chat, it, it[sc], it["right"][:K]) for it in chunk]
                rep = paired_generate(model, tok, tt, ss, heads)
                for it, r in zip(chunk, rep, strict=True):
                    s = it["right"][:K]
                    f.write(json.dumps({"set": name, "dir": d, "id": it["id"], "target": tc, "source": sc, "aligned": r is not None,
                                        "answer": it["right"], "reply": None if r is None else s + r,
                                        "got": None if r is None else number(s + r)}) + "\n")
                    rows += 1
            f.flush()
        print("set", name, "done", flush=True)
    return rows


def attn(a, f, tok, model, sets, items):
    import torch
    from empty_trap.pilot_vllm import chat
    ind, ctl = sets["induction"], sets["R0"]
    rows = 0
    jobs = []
    for it in items:
        for c, k, run in ATTN:
            key = it[c] if c != "right" else it["right"]
            t = text_of(tok, chat, it, key, it["right"][:k])
            at = t.index(f"ref {key}]") + 4 + k  # the line's digit at place k + 1
            enc = tok(t, add_special_tokens=False, return_offsets_mapping=True)
            ti = [j for j, (s, e) in enumerate(enc["offset_mapping"]) if s <= at < e]
            ok = len(ti) == 1 and tok.decode([enc["input_ids"][ti[0]]]).strip() == key[k]
            jobs.append((it, c, k, run, enc["input_ids"], ti[0] if ok else None))
    with torch.no_grad():
        for i in range(0, len(jobs), a.batch):
            chunk = jobs[i:i + a.batch]
            T = max(len(j[4]) for j in chunk)
            ids = torch.full((len(chunk), T), tok.pad_token_id, dtype=torch.long)
            mask = torch.zeros((len(chunk), T), dtype=torch.long)
            for b, j in enumerate(chunk):
                ids[b, T - len(j[4]):] = torch.tensor(j[4])
                mask[b, T - len(j[4]):] = 1
            pos = (mask.cumsum(1) - 1).clamp(min=0)
            att = model(input_ids=ids.cuda(), attention_mask=mask.cuda(), position_ids=pos.cuda(), output_attentions=True).attentions
            for b, (it, c, k, run, idsj, ti) in enumerate(chunk):
                v = {}
                for nm, hs in (("ind", ind), ("r0", ctl)):
                    v[nm] = None if ti is None else sum(att[la][b, h, T - 1, T - len(idsj) + ti].item() for la, h in hs)
                f.write(json.dumps({"id": it["id"], "cond": c, "k": k, "run": run, "tok_ok": ti is not None,
                                    "attn_ind": v["ind"], "attn_r0": v["r0"]}) + "\n")
                rows += 1
            f.flush()
    return rows


def main():
    ap = argparse.ArgumentParser()
    for x, d in (("--mode", None), ("--model", None), ("--name", None), ("--knockout", None), ("--selection", None), ("--out", None),
                 ("--n", 1000), ("--n-cal", 300), ("--batch", 64), ("--seed", SEED_ITEMS)):
        ap.add_argument(x, type=int if isinstance(d, int) else str, default=d)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    items = make(a.n, a.seed)
    if a.check:
        cal, cap = make_cap(a.n_cal, SEED_CAL), make_cap(300, SEED_CAP)
        assert not {x["q"] for x in cal} & {x["q"] for x in cap}, "calibration and held-out capability products overlap"
        assert len({x["q"] for x in items}) == len(items), "route products repeat"
        print(f"heads11: {check(items)} problems checked (seed {a.seed}); calibration {len(make_cap(a.n_cal, SEED_CAL))},"
              f" held-out capability {len(make_cap(300, SEED_CAP))}; first: {json.dumps(items[0], ensure_ascii=False)}")
        return
    assert a.mode in ("calib", "route", "patch", "attn"), a.mode
    tok, model, env = load_model(a.model, eager=a.mode == "attn")
    rel = release_sets(a.knockout)
    ko = sha256(a.knockout)
    sets = {"induction": rel["induction"]}
    if a.mode != "calib":
        chosen, sel = read_selection(a.selection, a.name, ko)
        if a.mode == "attn":
            sets["R0"] = chosen["R0"]
        else:
            if a.name == "Qwen3-8B":
                sets["random_3"] = rel["random_3"]  # the release's set that cut the plant's copy in protocol v9 (described)
            sets.update(chosen)
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "env": env, "knockout_sha256": ko, "sets": {k: len(v) for k, v in sets.items()},
                            "selection_sha256": sha256(a.selection) if a.selection else None,
                            "prompt": text_of(tok, __import__("empty_trap.pilot_vllm", fromlist=["chat"]).chat, items[0],
                                              items[0]["p1"], items[0]["right"][:K])}) + "\n")
        if a.mode == "calib":
            calib(a, f, tok, model, sets)
            return
        rows = {"route": route, "patch": patch, "attn": attn}[a.mode](a, f, tok, model, sets if a.mode != "route" else
                                                                      {"intact": [], **sets}, items)
        f.write(json.dumps({"done": rows}) + "\n")


if __name__ == "__main__":
    main()
