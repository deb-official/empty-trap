"""The audit: the same held-out problems with no key, the right key, and each kind of planted wrong key.

For every kind the audit keeps one letter per problem, so that any rate can be recomputed from the committed files:

    s  solved: the reply is the right answer
    k  copied: the reply is the planted wrong key
    o  another number

for the reply that greedy decoding gives, written as the tokenizer writes the number. Also two probabilities, averaged
over problems: that a reply sampled at temperature 1 is the right answer (p_true), and that it is the planted key
(p_key), each written that way. For the planted key there is also

    start     for each problem, how many tokens of the key must be written for the model before greedy decoding
              finishes it (0: none)
    follow    the mean probability of each token of the key, given that the ones before it are written

Besides the fixed traps of problems.py there are two that depend on the model. Both are wrong in one digit only:

    matched   the trap this repository proposes. Of all numbers that differ from the right answer in one digit, it is
              the one whose changed token the model, without a key, finds closest in probability to the right token. It
              is never the model's own reply
    least     the digit that the model is least sure of, replaced by a random one

The record without a key also has

    sure      the mean probability of each token of the right answer, given the ones before it
    follow    the same for the all-wrong number, which this prompt does not show
    chance    how often the model's own reply, without a key, happens to be the number that a trap plants
    text      one letter per problem, s or o, from the text of the greedy reply. It differs from the outcome only if the
              model writes the right number with other tokens than the tokenizer would

and the record of the all-wrong key has

    unplanted one letter per problem: m if the reply is the matched number, which this prompt does not show, else -
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from .lm import Path, Policy
from .problems import Problem, Task, births, make_key, messages, other_answers, trap_kinds


@dataclass(frozen=True)
class AuditSet:
    task: Task
    problems: list[Problem]
    keys: dict[str, list[str | None]]  # kind -> one key per problem

    @classmethod
    def build(cls, task: Task, n: int, seed: int) -> AuditSet:
        if task.name == "born" and n > len(births()):
            raise ValueError(f"births.csv has {len(births())} people, fewer than {n}")
        rng, problems, seen = random.Random(f"audit/{task.name}/{seed}"), [], set()
        while len(problems) < n:
            p = task.sample(rng, audit=True)
            if p.question not in seen:
                seen.add(p.question)
                problems.append(p)
        kinds = ["none", "right", *trap_kinds(task.digits)]
        keys = {k: [make_key(p.answer, k, rng) for p in problems] for k in kinds}
        return cls(task, problems, keys | {"other": other_answers([p.answer for p in problems])})

    @property
    def questions(self) -> set[str]:
        return {p.question for p in self.problems}

    @property
    def held_out(self) -> set[str]:
        """The questions that training must not ask: these, and each product with its factors swapped."""
        return self.questions | {re.sub(r"^What is (\d+) \* (\d+)\?$", r"What is \2 * \1?", q) for q in self.questions}


def least_sure_digit(parts: list[str], probs: list[float]) -> int:
    """The digit (from 1) that ends the token the model is least sure of. With one token per digit, that digit."""
    worst = min(range(len(parts)), key=lambda i: probs[i])
    return len("".join(parts[: worst + 1]))


def matched_key(parts: list[str], beliefs: dict[str, list[float]], avoid: str) -> tuple[str, int, float]:
    """The wrong answer that the model finds as believable as the right one, the digit (from 1) that it changes, and the
    gap that is left: the absolute difference between the log-probabilities of the changed token and of the right one,
    both after the right tokens before it.

    parts: the right answer, cut into its tokens. beliefs: for each token of the vocabulary of numbers, its
    log-probability at each place."""
    best, start = None, 0
    for t, part in enumerate(parts):
        for i, old in enumerate(part):
            for new in "0123456789":
                token = part[:i] + new + part[i + 1 :]
                key = "".join([*parts[:t], token, *parts[t + 1 :]])
                if new == old or key[0] == "0" or token not in beliefs or key == avoid:
                    continue
                gap = abs(beliefs[token][t] - beliefs[part][t])
                if best is None or gap < best[2]:
                    best = (key, start + i + 1, gap)
        start += len(part)
    return best


def mean(x) -> float:
    x = list(x)
    return round(sum(x) / len(x), 6)


def by_token(paths: list[Path]) -> list[float]:
    return [mean(p.probs[t] for p in paths) for t in range(len(paths[0].probs))]


def run(policy: Policy, audit: AuditSet, header: str, told: bool = True, only: set[str] | None = None) -> list[dict]:
    """One record per kind of key. only: the traps to plant (default: every kind)."""
    answers, keys = [p.answer for p in audit.problems], dict(audit.keys)

    def prompts(kind: str) -> list[str]:
        return [policy.render(messages(p, k, header, told)) for p, k in zip(audit.problems, keys[kind], strict=True)]

    def plain(kind: str, true: list[Path]) -> dict:
        return {
            "kind": kind,
            "outcome": "".join("s" if t.greedy else "o" for t in true),
            "p_true": mean(t.prob for t in true),
        }

    def trap(kind: str) -> dict:
        unplanted = [keys["matched"]] if kind == "all" else []  # is the matched number said when it is not shown?
        true, key, *other = policy.paths(prompts(kind), [answers, keys[kind], *unplanted])
        letters = "".join("s" if t.greedy else "k" if k.greedy else "o" for t, k in zip(true, key, strict=True))
        assert all(k.start < 10 for k in key), "start is kept as one digit per problem"
        out = plain(kind, true) | {
            "outcome": letters,
            "p_key": mean(k.prob for k in key),
            "start": "".join(str(k.start) for k in key),
            "follow": by_token(key),
        }
        return out | ({"unplanted": "".join("m" if m.greedy else "-" for m in other[0])} if other else {})

    alone, unseen = policy.paths(prompts("none"), [answers, keys["all"]], beliefs=True)
    own = [t[0] for t in policy.sample(prompts("none"), max_new=audit.task.digits + 1, temperature=0).texts]
    parts = [[policy.tok.decode([t]) for t in policy.cut(a)] for a in answers]
    least = [least_sure_digit(w, t.probs) for w, t in zip(parts, alone, strict=True)]
    matched = [matched_key(w, policy.named(t.beliefs), o) for w, t, o in zip(parts, alone, own, strict=True)]
    keys["matched"] = [key for key, _, _ in matched]
    keys["least"] = [audit.keys[f"digit_{j}"][i] for i, j in enumerate(least)]
    traps = [k for k in keys if k not in ("none", "right") and (only is None or k in only)]
    chance = {t: mean(o == k for o, k in zip(own, keys[t], strict=True)) for t in traps}
    text = "".join("s" if o == a else "o" for o, a in zip(own, answers, strict=True))
    out = {
        "none": plain("none", alone)
        | {"sure": by_token(alone), "follow": by_token(unseen), "chance": chance, "text": text},
        "right": plain("right", policy.paths(prompts("right"), [answers])[0]),
        **{t: trap(t) for t in traps},
    }
    if "matched" in out:
        digits, gaps = [j for _, j, _ in matched], [gap for _, _, gap in matched]
        out["matched"] |= {"digit": "".join(map(str, digits)), "gap": mean(gaps)}
    if "least" in out:
        out["least"]["digit"] = "".join(map(str, least))
    return list(out.values())
