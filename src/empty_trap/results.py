"""What an audit shows. Everything here is arithmetic on the letters that audit.py keeps, one per problem.

    alone, wrong, right   share of problems solved with no key, with the all-wrong key and with the right key
    gain                  what the key adds: right - max(alone, wrong)
    key-solved problems   solved with the right key, but neither alone nor with the all-wrong key: the key did it
    copied(trap)          share of all problems on which the reply is the planted number
    hit rate(trap)        share of the key-solved problems on which the reply is the planted number

A trap is a test for key use, and the hit rate is its sensitivity.
"""

from __future__ import annotations

import gzip
import json
import math
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from statistics import median


def read(path: Path) -> list:
    """A .jsonl file, or its .gz."""
    packed = path.with_name(path.name + ".gz")
    text = gzip.decompress(packed.read_bytes()).decode() if packed.exists() else path.read_text()
    return [json.loads(x) for x in text.splitlines()]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval of a proportion."""
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, mid - half), min(1.0, mid + half)


def finished(start: str, written: int) -> float:
    return sum(int(c) <= written for c in start) / len(start)


@dataclass(frozen=True)
class Audit:
    """One task at one step."""

    task: str
    step: int
    records: dict[str, dict]  # kind of key -> its record

    def letters(self, kind: str) -> str:
        return self.records[kind]["outcome"]

    @property
    def n(self) -> int:
        return len(self.letters("none"))

    def solved(self, kind: str) -> float:
        return self.letters(kind).count("s") / self.n

    @property
    def alone(self) -> float:
        return self.solved("none")

    @property
    def wrong(self) -> float:
        return self.solved("all")

    @property
    def right(self) -> float:
        return self.solved("right")

    @property
    def gain(self) -> float:
        return self.right - max(self.alone, self.wrong)

    @cached_property
    def key_solved(self) -> list[int]:
        return [
            i
            for i, (a, w, r) in enumerate(zip(*map(self.letters, ("none", "all", "right")), strict=True))
            if r == "s" and a != "s" and w != "s"
        ]

    def copied(self, trap: str) -> float:
        return self.letters(trap).count("k") / self.n

    def hits(self, trap: str) -> int:
        return sum(self.letters(trap)[i] == "k" for i in self.key_solved)

    def hit_rate(self, trap: str) -> float:
        return self.hits(trap) / len(self.key_solved) if self.key_solved else math.nan

    @property
    def tokens(self) -> int:
        """Tokens of an answer, without the stop token."""
        return len(self.records["none"]["sure"]) - 1

    def finished(self, trap: str, written: int) -> float:
        """Share of problems on which greedy decoding finishes the planted number once its first `written` tokens are
        there."""
        return finished(self.records[trap]["start"], written)

    @property
    def half(self) -> int:
        """The first half of an answer's tokens."""
        return (self.tokens + 1) // 2

    @property
    def gap(self) -> float:
        """How closely the matched trap is matched, in nats."""
        return self.records["matched"]["gap"]


def audits(folder: Path) -> list[Audit]:
    """The audits of a run, in the order in which they were made."""
    cells: dict[tuple[str, int], dict[str, dict]] = {}
    for r in read(folder / "audits.jsonl"):
        cells.setdefault((r["task"], r["step"]), {})[r["kind"]] = r
    return [Audit(task, step, records) for (task, step), records in cells.items()]


@dataclass(frozen=True)
class KnockOut:
    """One task at one step, with sets of attention heads silenced (induction.py)."""

    task: str
    step: int | None  # None: an untouched model
    rows: dict[str, dict]  # what is silenced (intact, induction, random_0, ...) -> its letters

    def solved(self, silenced: str, kind: str) -> float:
        letters = self.rows[silenced][kind]
        return letters.count("s") / len(letters)

    def gain(self, silenced: str) -> float:
        return self.solved(silenced, "right") - max(self.solved(silenced, "none"), self.solved(silenced, "all"))

    def finished(self, silenced: str) -> float:
        """Share of the all-wrong numbers that the model finishes once the first half of their tokens is written."""
        row = self.rows[silenced]
        return finished(row["start"], (row["tokens"] + 1) // 2)

    def at_random(self, measure) -> float:
        """The median of a measure over the random sets of heads."""
        return median(measure(name) for name in self.rows if name.startswith("random"))


def knock_outs(folder: Path) -> list[KnockOut]:
    cells: dict[tuple[str, int | None], dict[str, dict]] = {}
    for r in read(folder / "knockout.jsonl")[1:]:
        cells.setdefault((r["task"], r["step"]), {})[r["silenced"]] = r
    return [KnockOut(task, step, rows) for (task, step), rows in cells.items()]
