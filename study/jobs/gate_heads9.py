"""Protocol v9 part G, heads: the start test at k = 6 with the release's induction heads, or as many random heads from the
same layers, silenced (Qwen3-8B).

The products and prompts are start_test9.py's (same seed: the same problems), at k = 6 only, conditions none, right, other and p1.
Replies are greedy, at most 24 new tokens, generated with transformers (vLLM cannot silence heads), under each head set: intact, the
release's induction set and its five random same-layer sets R0..R4, read from the release's file
(results/induction/<model>/knockout.jsonl.gz, first line), silenced by the release's own hook (empty_trap.induction.silenced, imported
unchanged: each head's output is set to zero at every position). The model runs in bf16 (the release's knockout ran in float32 with
sdpa attention); the first line of the output records the torch and transformers versions and the model's actual dtype.

    python gate_heads9.py --model DIR --name Qwen3-8B --knockout FILE.jsonl.gz --out FILE [--n 2000] [--seed 812] [--batch 64]
"""

import argparse
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from order_pilot import SYSTEM, number, user  # noqa: E402
from start_test9 import make  # noqa: E402

K, CONDS = 6, ("none", "right", "other", "p1")


def main():
    ap = argparse.ArgumentParser()
    for a, d in (("--model", None), ("--name", None), ("--knockout", None), ("--out", None), ("--n", 2000), ("--seed", 812),
                 ("--batch", 64)):
        ap.add_argument(a, type=int if isinstance(d, int) else str, default=d)
    a = ap.parse_args()
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from empty_trap.induction import silenced
    from empty_trap.pilot_vllm import chat

    with gzip.open(a.knockout, "rt") as f:
        rel = json.loads(f.readline())
    sets = {"intact": [], "induction": [tuple(h) for h in rel["sets"]["induction"]],
            **{f"random_{i}": [tuple(h) for h in rel["sets"][f"random_{i}"]] for i in range(5)}}
    tok = AutoTokenizer.from_pretrained(a.model)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tv = tuple(int(x) for x in transformers.__version__.split(".")[:2])
    # transformers before 4.56 takes torch_dtype (and ignores dtype), from 4.56 on dtype
    kw = {"dtype": torch.bfloat16} if tv >= (4, 56) else {"torch_dtype": torch.bfloat16}
    model = AutoModelForCausalLM.from_pretrained(a.model, **kw).to("cuda")
    model.eval()
    env = {"torch": torch.__version__, "transformers": transformers.__version__, "dtype": str(next(model.parameters()).dtype),
           "attn_implementation": model.config._attn_implementation}
    print("env", json.dumps(env), flush=True)
    if env["dtype"] != "torch.bfloat16":
        raise SystemExit(f"model dtype {env['dtype']}, not torch.bfloat16")
    items = make(a.n, a.seed)
    jobs = [(it, c, it.get(c), it["right"][:K]) for it in items for c in CONDS]
    text = [chat(tok, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(it, "fwd", key)}], False)
            + "Answer: " + s for it, c, key, s in jobs]
    with open(a.out, "w") as f:
        f.write(json.dumps({"config": vars(a), "env": env, "k": K, "conds": CONDS, "sets": {k: len(v) for k, v in sets.items()},
                            "prompt": text[1]}) + "\n")
        rows = 0
        for name, heads in sets.items():
            with silenced(model, heads), torch.no_grad():
                for i in range(0, len(text), a.batch):
                    enc = tok(text[i:i + a.batch], return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
                    gen = model.generate(**enc, max_new_tokens=24, do_sample=False, pad_token_id=tok.pad_token_id)
                    new = tok.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
                    for (it, c, key, s), o in zip(jobs[i:i + a.batch], new, strict=True):
                        r = s + o
                        f.write(json.dumps({"id": it["id"], "k": K, "cond": c, "set": name, "key": key, "start": s,
                                            "answer": it["right"], "reply": r, "got": number(r)}) + "\n")
                        rows += 1
            f.flush()
            print("set", name, "done", flush=True)
        f.write(json.dumps({"done": rows}) + "\n")


if __name__ == "__main__":
    main()
