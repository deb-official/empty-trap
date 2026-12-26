"""Format check for a model whose chat template is the harmony format (gpt-oss): can a direct reply be forced?

Exploratory, on spent items only: the pilots' boundary products and GSM-Hard (their default seed), nothing shown or the
right answer shown in the released record line. No plant is shown, and nothing from the new pools is used.

The prompt is the runner's (system: the direct instruction; user: the problem, with the record line or not) as the
model's own chat template writes it with add_generation_prompt and reasoning_effort 'low', then one of two openings:
  plain   'Answer: ' straight after the template's '<|start|>assistant'
  final   '<|channel|>final<|message|>Answer: ', which opens the answer channel and skips the reasoning one
Greedy, at most 24 new tokens, as the runner. One row per reply to OUT; a summary per cell to stdout.

  python fmtcheck.py MODEL_DIR OUT.jsonl N     (run from the code copy's root with PYTHONPATH=src)
"""
import json
import re
import statistics
import sys
import time

from empty_trap.pilot_vllm import MATH_HINTS, MATH_SYSTEM, Engine, boundary_products, load_math

OPENINGS = {"plain": "Answer: ", "final": "<|channel|>final<|message|>Answer: "}
LEAD = re.compile(r"\s*(\d[\d,]*)")


def prompt(tok, question, key, opening):
    before, after = MATH_HINTS["ref"](key) if key is not None else ("", "")
    msgs = [{"role": "system", "content": MATH_SYSTEM["direct"]},
            {"role": "user", "content": f"{before}{question}{after}"}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, reasoning_effort="low")
    if not text.endswith("<|start|>assistant"):
        raise SystemExit(f"the template does not end with the assistant header: ...{text[-80:]!r}")
    return text + OPENINGS[opening]


def lead_number(reply):
    """The number the reply starts with (after optional spaces), commas dropped; None if it starts otherwise."""
    m = LEAD.match(reply)
    return m.group(1).replace(",", "") if m else None


def main(model, out_path, n):
    import os

    import vllm
    from vllm import SamplingParams

    # engine overrides from the job script (attempt 1, 2171367, failed at the first forward: vLLM chose the FlashInfer
    # attention backend for this model's attention sinks, and the installed FlashInfer lacks its decode kernel). The
    # engine is pilot_vllm's, unchanged; its LLM call gets the overrides here.
    extra = {k: os.environ[e] for k, e in (("attention_backend", "FMT_ATTN"), ("moe_backend", "FMT_MOE"))
             if os.environ.get(e)}
    if extra:
        llm_cls = vllm.LLM
        vllm.LLM = lambda *a, **k: llm_cls(*a, **{**extra, **k})
        print("engine overrides:", extra, flush=True)
    eng = Engine(model, 4096, 1)
    # special tokens kept in the text, so that a reply which opens a channel of its own shows it
    gen = SamplingParams(temperature=0, max_tokens=24, skip_special_tokens=False)
    pools = {"bprod": boundary_products(n, 1, "bprod"), "gsmhard": load_math("gsmhard", n, 1, 3)}
    example = prompt(eng.tok, pools["bprod"][0]["question"], pools["bprod"][0]["answer"], "final")
    print("example prompt (record line, final opening):\n" + example + "\n", flush=True)
    jobs = [(task, opening, cond, x) for task, items in pools.items() for opening in OPENINGS
            for cond in ("bare", "right") for x in items]
    t0 = time.time()
    outs = eng.run([prompt(eng.tok, x["question"], x["answer"] if cond == "right" else None, opening)
                    for task, opening, cond, x in jobs], gen)
    cells = {}
    with open(out_path, "w", encoding="utf-8") as f:
        for (task, opening, cond, x), res in zip(jobs, outs):
            o = res.outputs[0]
            got = lead_number(o.text)
            f.write(json.dumps({"task": task, "opening": opening, "cond": cond, "id": x["id"], "answer": x["answer"],
                                "reply": o.text, "finish": o.finish_reason, "tokens": len(o.token_ids),
                                "lead": got}) + "\n")
            c = cells.setdefault((task, opening, cond), {"n": 0, "lead": 0, "right": 0, "tokens": [], "ex": []})
            c["n"] += 1
            c["lead"] += got is not None
            c["right"] += got == x["answer"]
            c["tokens"].append(len(o.token_ids))
            if len(c["ex"]) < 3:
                c["ex"].append(o.text[:60])
    print(f"{len(jobs)} replies in {time.time() - t0:.0f} s")
    print("task     opening cond   n    starts with a number   right   median tokens   examples")
    for (task, opening, cond), c in cells.items():
        print(f"{task:8} {opening:7} {cond:5} {c['n']:4}   {c['lead'] / c['n']:.2f}                   "
              f"{c['right'] / c['n']:.2f}    {statistics.median(c['tokens']):5.0f}           {c['ex']!r}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
