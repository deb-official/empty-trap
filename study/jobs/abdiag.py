"""Diagnostic, not a result: why pilot_block's mask check fails for Qwen3-8B (max |dlp| 0.09 and 0.25 against 0.05).

The check compares the default forward pass with an explicit causal 4D mask. Both should give the same log-probs up to
numerical noise. This compares them three ways on the first five items of each task (item 0 is the job's own check):
  bf16       logits in bfloat16, as pilot_block computes them (rounded before the float32 log-softmax)
  fp32-head  bfloat16 layers, the final projection to the vocabulary in float32
  fp32       the whole model in float32
If the failure is bfloat16 rounding of large logits (a step of 0.25 between 32 and 64), bf16 shows it, fp32-head
shrinks it, and fp32 removes it. If the mask were misapplied, all three would show differences of nats.

    PYTHONPATH=src python abdiag.py MODEL_DIR
"""

import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from empty_trap.pilot_vllm import MATH_HINTS, MATH_SYSTEM, boundary_products, chat, load_math

path = sys.argv[1]
tok = AutoTokenizer.from_pretrained(path)


def prompt(item, fmt="ref"):
    before, after = MATH_HINTS[fmt](item["answer"])
    return chat(tok, [{"role": "system", "content": MATH_SYSTEM["direct"]},
                      {"role": "user", "content": f"{before}{item['question']}{after}"}], False) + "Answer: "


cases = []
for task, items in (("gsmhard", load_math("gsmhard", 646, 1, 3)), ("bprod", boundary_products(600, 1))):
    for i in range(5):
        text = prompt(items[i])
        head = tok.encode(text, add_special_tokens=False)
        full = tok.encode(text + items[i]["answer"], add_special_tokens=False)
        if full[:len(head)] == head and len(full) > len(head):
            cases.append((task, i, full, len(head)))


@torch.no_grad()
def run(model, mode):
    dt = next(model.parameters()).dtype
    for task, i, full, L in cases:
        T, k = len(full), len(full) - L + 1
        x = torch.tensor([full], device="cuda")
        causal = torch.tril(torch.ones(T, T, dtype=torch.bool, device="cuda"))
        m = torch.zeros((1, 1, T, T), dtype=dt, device="cuda")
        m.masked_fill_(~causal[None, None], torch.finfo(dt).min)
        tgt = torch.tensor(full[L:], device="cuda")
        lps, top = [], 0.0
        for am in (None, m):
            if mode == "fp32-head":
                h = model.model(input_ids=x, attention_mask=am).last_hidden_state[:, -k:]
                logits = h.float() @ model.lm_head.weight.float().T
            else:
                logits = model(input_ids=x, attention_mask=am, logits_to_keep=k).logits
            lp = torch.log_softmax(logits[0, :-1].float(), -1)
            lps.append(lp.gather(-1, tgt[:, None]).squeeze(-1))
            top = max(top, logits[0, :-1].float().max().item())
        d = (lps[0] - lps[1]).abs()
        print(f"{mode:9s} {task:7s} item {i}: max |dlp| {d.max().item():.4f}  mean {d.mean().item():.5f}  "
              f"largest logit {top:.1f}  tokens {len(tgt)}", flush=True)


m16 = AutoModelForCausalLM.from_pretrained(path, dtype=torch.bfloat16).to("cuda").eval()
run(m16, "bf16")
run(m16, "fp32-head")
del m16
torch.cuda.empty_cache()
m32 = AutoModelForCausalLM.from_pretrained(path, dtype=torch.float32).to("cuda").eval()
run(m32, "fp32")
print("DIAG_DONE", flush=True)
