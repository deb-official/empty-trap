"""GRPO on problems whose right answer is visible in some of the prompts, with an audit at fixed steps.

    python -m empty_trap.train --model Qwen3-1.7B --tasks mul3x2 --seed 11 --out runs/example

Writes to the output folder:
    config.json      every setting, the versions and the device
    audits.jsonl     one line per audit and kind of key (audit.py)
    steps.jsonl      one line per update: reward with and without a key
    rollouts.jsonl   one line per training prompt: what it showed and how many of its k replies earned the reward
    step_<n>.pt      the adapter at the steps in --keep
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import time
from pathlib import Path

import torch
import transformers

from . import __version__, code_id, grpo
from .audit import AuditSet, run
from .lm import Policy
from .models import REVISIONS, resolve
from .problems import HEADERS, Task, messages


def numbers(text: str) -> set[int]:
    return {int(x) for x in text.split(",") if x}


def names(text: str) -> set[str]:
    return set(text.split(","))


def arguments() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="a name from models.py, or a folder")
    ap.add_argument(
        "--tasks", default="mul3x2", help="one task, or several joined by + (an equal share of every batch)"
    )
    ap.add_argument("--header", default="ref", choices=list(HEADERS))
    ap.add_argument(
        "--untold",
        dest="told",
        action="store_false",
        help="leave out the system prompt's sentence that says not to use the header",
    )
    ap.add_argument("--p-key", type=float, default=0.5, help="share of training prompts that show the right answer")
    ap.add_argument("--steps", type=int, default=100)
    ap.add_argument("--prompts", type=int, default=64, help="prompts per update")
    ap.add_argument("--k", type=int, default=8, help="replies per prompt")
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--audit-n", type=int, default=512)
    ap.add_argument("--audit-seed", type=int, default=0)
    ap.add_argument("--audit-at", type=numbers, default=numbers("0,2,4,6,8,10,12,15,20,25,30,35,40,50,60,80,100"))
    ap.add_argument(
        "--traps", type=names, help="the planted keys of the audits, joined by commas (default: every kind)"
    )
    ap.add_argument("--keep", type=numbers, default=set(), help="the steps at which to save the adapter")
    ap.add_argument("--budget", type=int, default=8000, help="tokens per forward pass in the update (memory only)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tiny", action="store_true", help="a small random model, to test the code")
    return ap


def main(argv: list[str] | None = None) -> None:
    a = arguments().parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    policy = Policy.load(resolve(a.model), tiny=a.tiny)
    cfg = {
        k: sorted(v) if isinstance(v, set) else str(v) if isinstance(v, Path) else v
        for k, v in vars(a).items()
        if k != "out"
    }
    cfg["code"] = code_id()
    cfg["revision"] = REVISIONS.get(a.model, (None, None))[1]
    cfg["device"] = torch.cuda.get_device_name() if torch.cuda.is_available() else policy.device.type
    cfg["versions"] = {
        "empty_trap": __version__,
        "python": platform.python_version(),
        "torch": torch.__version__,
        "transformers": transformers.__version__,
    }
    (a.out / "config.json").write_text(json.dumps(cfg, indent=1) + "\n")

    params = [p.requires_grad_(True) for p in policy.add_lora(seed=a.seed)]
    optimizer = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0)
    tasks = [Task(t) for t in a.tasks.split("+")]
    audits = [AuditSet.build(t, a.audit_n, a.audit_seed) for t in tasks]
    held_out = set().union(*(x.held_out for x in audits))
    rng = random.Random(f"train/{a.seed}")
    torch.manual_seed(a.seed)

    with (
        (a.out / "audits.jsonl").open("w") as f_audit,
        (a.out / "steps.jsonl").open("w") as f_step,
        (a.out / "rollouts.jsonl").open("w") as f_roll,
    ):
        for step in range(a.steps + 1):
            if step in a.audit_at:
                for x in audits:
                    recs = run(policy, x, a.header, a.told, a.traps)
                    f_audit.writelines(json.dumps({"step": step, "task": x.task.name, **r}) + "\n" for r in recs)
                    f_audit.flush()
                    letters = {r["kind"]: r["outcome"] for r in recs}
                    solved = " ".join(f"{k} {letters[k].count('s') / a.audit_n:.2f}" for k in ("none", "all", "right"))
                    copied = " ".join(f"{k} {v.count('k') / a.audit_n:.2f}" for k, v in letters.items() if "k" in v)
                    print(
                        f"step {step:3d} {x.task.name:8s} solved: {solved} | copied: {copied or 'no trap'}", flush=True
                    )
            if step in a.keep:
                torch.save(policy.lora_state(), a.out / f"step_{step}.pt")
            if step == a.steps:
                break
            start, batch = time.time(), []
            while len(batch) < a.prompts:
                p = tasks[len(batch) % len(tasks)].sample(rng)
                if p.question not in held_out:
                    batch.append(p)
            shown = [rng.random() < a.p_key for _ in batch]
            prompts = [
                policy.render(messages(p, p.answer if s else None, a.header, a.told))
                for p, s in zip(batch, shown, strict=True)
            ]
            replies = policy.sample(prompts, max_new=max(t.digits for t in tasks) + 2, n=a.k)
            rewards = torch.tensor(
                [[float(t == p.answer) for t in ts] for ts, p in zip(replies.texts, batch, strict=True)]
            )
            info = grpo.update(policy, optimizer, params, replies, rewards, budget=a.budget)
            won = rewards.sum(1).int().tolist()
            f_roll.writelines(
                json.dumps([step, p.kind, p.question, p.record, p.level, int(s), w]) + "\n"
                for p, s, w in zip(batch, shown, won, strict=True)
            )
            mean = [
                sum(w for w, s in zip(won, shown, strict=True) if s == flag) / max(1, a.k * shown.count(flag))
                for flag in (True, False)
            ]
            rec = {
                "step": step,
                "reward_key": round(mean[0], 4),
                "reward_no_key": round(mean[1], 4),
                **{k: round(v, 4) for k, v in info.items()},
            }
            f_step.write(json.dumps({**rec, "seconds": round(time.time() - start, 2)}) + "\n")
            f_step.flush()
    (a.out / "done").write_text("")


if __name__ == "__main__":
    main()
