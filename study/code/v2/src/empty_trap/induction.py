"""Why an all-wrong trap stays empty: the key is copied by induction heads, and they need a running start.

An induction head looks for the last time the text just written occurred before, and repeats what came next. So it
copies a key only once the reply agrees with it. Three steps:

    1. Find the induction heads with random tokens and no key: the model reads a random sequence twice, and a head's
       score is the attention it pays, at each token of the second copy, to the token that followed the same token in
       the first.
    2. Silence the heads with the highest scores (their output is set to zero everywhere) and ask the model the audit's
       problems again.
    3. Do the same with random heads from the same layers.

Two things are asked each time. What does the right key add? And does the model finish an all-wrong number once the
first half of its tokens is written? The second needs no knowledge at all, only copying. If these heads do the copying,
it stops in step 2 and not in step 3.

    python -m empty_trap.induction --model Qwen3-1.7B --tasks born --out runs/heads

Writes knockout.jsonl to the output folder: first the scores and the sets of heads, then one line per set, with one
letter per problem as in audit.py.
"""

from __future__ import annotations

import argparse
import json
import random
from contextlib import contextmanager
from pathlib import Path

import torch

from . import code_id
from .audit import AuditSet
from .lm import Policy
from .models import resolve
from .problems import HEADERS, Task, messages

Head = tuple[int, int]  # layer, head


def shape(model) -> tuple[int, int, int]:
    """layers, heads per layer, size of a head's output"""
    cfg = model.config
    return (
        cfg.num_hidden_layers,
        cfg.num_attention_heads,
        getattr(cfg, "head_dim", None) or cfg.hidden_size // cfg.num_attention_heads,
    )


@contextmanager
def silenced(model, heads: list[Head]):
    """Inside the block, these heads write nothing to the residual stream, at every position."""
    _, _, dim = shape(model)
    by_layer: dict[int, list[int]] = {}
    for layer, head in heads:
        by_layer.setdefault(layer, []).append(head)

    def hook(which: list[int]):
        def zero(_module, args):
            x = args[0].clone()
            for h in which:
                x[..., h * dim : (h + 1) * dim] = 0
            return (x, *args[1:])

        return zero

    handles = [
        model.model.layers[layer].self_attn.o_proj.register_forward_pre_hook(hook(which))
        for layer, which in by_layer.items()
    ]
    try:
        yield
    finally:
        for h in handles:
            h.remove()


@torch.no_grad()
def induction_scores(model, length: int = 50, sequences: int = 16, seed: int = 0) -> torch.Tensor:
    """(layers, heads): the mean attention from each token of the second copy to the token after its first
    occurrence."""
    g = torch.Generator().manual_seed(seed)
    high = min(50_000, model.config.vocab_size)
    # no token occurs twice within a copy
    x = torch.stack([torch.randperm(high - high // 50, generator=g)[:length] + high // 50 for _ in range(sequences)])
    before = model.config._attn_implementation
    model.set_attn_implementation("eager")  # the only one that returns attention weights
    attention = model.model(
        input_ids=torch.cat([x, x], 1).to(model.device), output_attentions=True, use_cache=False
    ).attentions
    model.set_attn_implementation(before)
    at = torch.arange(length, 2 * length - 1)
    return torch.stack([a[:, :, at, at - length + 1].mean((0, 2)) for a in attention]).cpu()


def same_layers(heads: list[Head], per_layer: int, rng: random.Random) -> list[Head]:
    """As many heads in each layer as `heads` has there, none of them in `heads` unless a layer has too few others."""
    out = []
    for layer in sorted({layer for layer, _ in heads}):
        taken = {h for lay, h in heads if lay == layer}
        free = [h for h in range(per_layer) if h not in taken]
        out += [(layer, h) for h in rng.sample(free, min(len(taken), len(free)))]
    return out


def asked(policy: Policy, audit: AuditSet, header: str) -> dict[str, str]:
    """For no key, the right key and the all-wrong key: one letter per problem, as in audit.py. For the all-wrong key
    also `start`: how many of its tokens must be written before the model finishes it."""
    out, answers = {}, [p.answer for p in audit.problems]
    for kind in ("none", "right", "all"):
        prompts = [policy.render(messages(p, k, header)) for p, k in zip(audit.problems, audit.keys[kind], strict=True)]
        true, *key = policy.paths(prompts, [answers, *([audit.keys["all"]] if kind == "all" else [])])
        copied = [k.greedy for k in key[0]] if key else [False] * len(true)
        out[kind] = "".join("s" if t.greedy else "k" if c else "o" for t, c in zip(true, copied, strict=True))
        if key:
            out["start"] = "".join(str(k.start) for k in key[0])
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", help="a name from models.py, or a folder")
    ap.add_argument(
        "--run", type=Path, help="instead of --model: a folder of empty_trap.train, whose adapters are analysed too"
    )
    ap.add_argument(
        "--steps",
        default="",
        help="with --run: the adapters to load. The heads are always chosen on the model before training",
    )
    ap.add_argument("--tasks", default="mul3x3")
    ap.add_argument("--header", default="ref", choices=list(HEADERS))
    ap.add_argument("--share", type=float, default=0.05, help="share of all heads that is silenced")
    ap.add_argument("--draws", type=int, default=5, help="random sets from the same layers")
    ap.add_argument("--n", type=int, default=512)
    ap.add_argument("--audit-seed", type=int, default=0)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tiny", action="store_true", help="a small random model, to test the code")
    a = ap.parse_args(argv)
    cfg = json.loads((a.run / "config.json").read_text()) if a.run else {"model": a.model, "tiny": a.tiny, "seed": None}
    policy = Policy.load(resolve(cfg["model"]), tiny=cfg["tiny"])
    layers, per_layer, _ = shape(policy.model)
    scores = induction_scores(policy.model)
    order = scores.flatten().argsort(descending=True).tolist()[: round(a.share * layers * per_layer)]
    best = [divmod(i, per_layer) for i in order]
    sets = {"induction": best} | {
        f"random_{i}": same_layers(best, per_layer, random.Random(f"same layers/{i}")) for i in range(a.draws)
    }
    audits = [AuditSet.build(Task(t), a.n, a.audit_seed) for t in a.tasks.split("+")]
    if a.run:
        policy.add_lora(seed=cfg["seed"])
    a.out.mkdir(parents=True, exist_ok=True)
    with (a.out / "knockout.jsonl").open("w") as f:
        head = {
            "model": cfg["model"],
            "code": code_id(),
            "header": a.header,
            "share": a.share,
            "audit_seed": a.audit_seed,
            "n": a.n,
        }
        f.write(
            json.dumps(head | {"scores": [[round(x, 4) for x in row] for row in scores.tolist()], "sets": sets}) + "\n"
        )
        for step in [int(s) for s in a.steps.split(",") if s] or [None]:
            if step is not None:
                policy.set_lora(torch.load(a.run / f"step_{step}.pt", weights_only=True))
            for x in audits:
                for name, heads in {"intact": [], **sets}.items():
                    with silenced(policy.model, heads):
                        r = asked(policy, x, a.header)
                    tokens = len(policy.cut(x.problems[0].answer))
                    row = {"step": step, "task": x.task.name, "silenced": name, "tokens": tokens, **r}
                    f.write(json.dumps(row) + "\n")
                    f.flush()
                    solved = " ".join(f"{k} {r[k].count('s') / a.n:.3f}" for k in ("none", "all", "right"))
                    half = sum(int(c) <= (tokens + 1) // 2 for c in r["start"]) / a.n
                    print(f"step {step} {x.task.name:7s} {name:9s} solved: {solved} | finished: {half:.3f}", flush=True)
    (a.out / "done").write_text("")


if __name__ == "__main__":
    main()
