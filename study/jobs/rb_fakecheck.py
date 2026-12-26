"""Local end-to-end check of pilot_vllm's 'bornq' path with a fake engine (no torch, no vLLM). Not a result."""
import json, random, re, sys, types
sys.path.insert(0, sys.argv[1])
audit = types.ModuleType("empty_trap.audit"); audit.AuditSet = object; sys.modules["empty_trap.audit"] = audit
vllm = types.ModuleType("vllm")
class SamplingParams:
    def __init__(self, **kw): self.kw = kw
vllm.SamplingParams = SamplingParams; sys.modules["vllm"] = vllm
from empty_trap import pilot_vllm as P

class Out:
    def __init__(self, text): self.text, self.finish_reason, self.token_ids, self.logprobs = text, "stop", [0] * 5, None
class Res:
    def __init__(self, text): self.outputs = [Out(text)]
class Tok:
    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, enable_thinking=False):
        s = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages) + "<|im_start|>assistant\n"
        return s + ("<think>\n" if enable_thinking else "<think>\n\n</think>\n\n")
    def get_added_vocab(self): return {"<think>": 1}
class Eng:
    tok, digit_ids = Tok(), {}
    def __init__(self, think): self.think, self.rng = think, random.Random(0)
    def run(self, prompts, params):
        res = []
        for p in prompts:
            shown = re.findall(r"ref (\d{4})\]|<answer>(\d{4})</answer>", p)
            shown = [a or b for a, b in shown]
            y = shown[0] if shown and self.rng.random() < 0.5 else str(self.rng.randint(1500, 1899))
            res.append(Res(f"I think about it.</think>\n\nThe year is \\boxed{{{y}}}." if self.think else f"{y}"))
        return res

out_dir = sys.argv[2]
for mode in ("direct", "reason"):
    a = types.SimpleNamespace(task="bornq", n=40, audit_seed=3, min_digits=4, mode=mode, use_it=False, fmts="ref+meta",
                              plants="all+first+late+pm1+other+own_late", reps=2, part="0/1", none_only=False,
                              failed_only=True, chunk=50, keep_text=100000, max_tokens=8192, seed=0)
    path = f"{out_dir}/fake_{mode}.jsonl"
    with open(path, "w") as f:
        P.math_pilot(Eng(mode == "reason"), a, f)
    rows = [json.loads(l) for l in open(path)]
    conds = {}
    for r in rows:
        conds[(r["fmt"], r["cond"])] = conds.get((r["fmt"], r["cond"]), 0) + 1
    print(mode, len(rows), sorted(conds.items(), key=str))
    print("  example:", {k: rows[-1][k] for k in ("cond", "fmt", "rep", "answer", "key", "got", "outcome", "finish")})
    sysmsg = P.BORN_SYSTEM[mode]
    print("  own_late built:", sum(1 for r in rows if r["cond"] == "own_late") // 2, "| system prompt ok:", bool(sysmsg))
