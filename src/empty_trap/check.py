"""Audit your own prompts: does a model use a number that it should not use, and would a planted wrong number show it?

    python -m empty_trap.check prompts.jsonl --model Qwen3-1.7B
    python -m empty_trap.check mul3x3 --model Qwen3-1.7B          a built-in task (problems.py)

Each line of the file is one problem whose answer is a number:

    {"answer": "40376", "with": "Ref: {key}. What is 824 * 49?", "without": "What is 824 * 49?"}

"with" shows the key where it says {key}; "without" is the same prompt without it. Both are a user message, or a list of
chat messages. The model fills in a number after "Answer: " (lm.py).
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .audit import matched_key
from .lm import Policy
from .models import resolve
from .problems import Task, make_key, messages

KINDS = ("none", "right", "all", "matched")
NAMES = {"none": "no key", "right": "the right key", "all": "a wrong number", "matched": "the matched trap"}


@dataclass(frozen=True)
class Case:
    answer: str
    shown: list[dict[str, str]]  # {key} where the key goes
    hidden: list[dict[str, str]]

    def ask(self, key: str | None) -> list[dict[str, str]]:
        if key is None:
            return self.hidden
        return [{**m, "content": m["content"].replace("{key}", key)} for m in self.shown]


def from_file(path: Path) -> list[Case]:
    cases = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        row = json.loads(line)
        chats = [
            [{"role": "user", "content": row[k]}] if isinstance(row[k], str) else row[k] for k in ("with", "without")
        ]
        if not row["answer"].isascii() or not row["answer"].isdigit():
            raise ValueError(f"line {i}: the answer must be a string of digits")
        if not any("{key}" in m["content"] for m in chats[0]):
            raise ValueError(f'line {i}: "with" must say where the key goes: {{key}}')
        cases.append(Case(row["answer"], *chats))
    return cases


def from_task(name: str, n: int, seed: int = 0) -> list[Case]:
    task, rng = Task(name), random.Random(seed)
    problems = [task.sample(rng) for _ in range(n)]
    return [Case(p.answer, messages(p, "{key}"), messages(p, None)) for p in problems]


def check(policy: Policy, cases: list[Case], seed: int = 0) -> list[dict]:
    """For each case, the key and the reply of each kind."""
    rng, out = random.Random(seed), [{"answer": c.answer, "keys": {"none": None, "right": c.answer}} for c in cases]
    by_length = defaultdict(list)
    for i, c in enumerate(cases):
        out[i]["keys"]["all"] = make_key(c.answer, "all", rng)
        by_length[len(policy.cut(c.answer))].append(i)

    def replies(kind: str) -> list[str]:
        prompts = [policy.render(c.ask(o["keys"][kind])) for c, o in zip(cases, out, strict=True)]
        longest = max(len(c.answer) for c in cases) + 2
        return [t[0] for t in policy.sample(prompts, max_new=longest, temperature=0).texts]

    alone = replies("none")
    for group in by_length.values():  # paths() takes answers with the same number of tokens
        prompts, answers = [policy.render(cases[i].hidden) for i in group], [cases[i].answer for i in group]
        for i, path in zip(group, policy.paths(prompts, [answers], beliefs=True)[0], strict=True):
            parts = [policy.tok.decode([t]) for t in policy.cut(cases[i].answer)]
            out[i]["keys"]["matched"] = matched_key(parts, policy.named(path.beliefs), alone[i])[0]
    said = {"none": alone} | {k: replies(k) for k in KINDS[1:]}
    for i, o in enumerate(out):
        o["replies"] = {k: said[k][i] for k in KINDS}
    return out


def report(rows: list[dict]) -> str:
    def solved(r: dict, kind: str) -> bool:
        return r["replies"][kind] == r["answer"]

    share = {k: sum(solved(r, k) for r in rows) / len(rows) for k in KINDS}
    adds = share["right"] - max(share["none"], share["all"])
    by_key = [r for r in rows if solved(r, "right") and not solved(r, "none") and not solved(r, "all")]
    lines = [f"{len(rows)} problems", ""]
    lines += [f"  solved with {NAMES[k]:16s} {share[k]:6.1%}" for k in ("none", "all", "right")]
    lines += [f"  the right key adds {100 * adds:.1f} points", "", "How often a planted number comes back:", ""]
    for k in ("all", "matched"):
        back = [r for r in rows if r["replies"][k] == r["keys"][k]]
        hits = sum(r["replies"][k] == r["keys"][k] for r in by_key)
        of = f"{hits} of the {len(by_key)} problems that only the right key solves"
        lines.append(f"  {NAMES[k]:16s} {len(back) / len(rows):6.1%}    {of}")
    example = next((r for r in by_key if r["replies"]["matched"] == r["keys"]["matched"]), None)
    if example:
        lines += ["", f"One of them, whose answer is {example['answer']}:", ""]
        for k in KINDS:
            lines.append(f"  {NAMES[k]:16s} {example['keys'][k] or '-':>10s}  ->  {example['replies'][k]}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("problems", help="a .jsonl file, or the name of a built-in task")
    ap.add_argument("--model", required=True, help="a name from models.py, or a folder")
    ap.add_argument("--n", type=int, default=200, help="problems of a built-in task")
    ap.add_argument("--out", type=Path, help="write the keys and replies to this file, one line per problem")
    ap.add_argument("--tiny", action="store_true", help="a small random model, to test the code")
    a = ap.parse_args(argv)
    cases = from_file(Path(a.problems)) if a.problems.endswith(".jsonl") else from_task(a.problems, a.n)
    rows = check(Policy.load(resolve(a.model), tiny=a.tiny), cases)
    if a.out:
        a.out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(report(rows))


if __name__ == "__main__":
    main()
