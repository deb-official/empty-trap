#!/usr/bin/env python3
"""Writes README.md, results/README.md and the figures from the raw audits in results/.

    python scripts/report.py            write
    python scripts/report.py --check    fail if a committed file is not what the raw audits give (CI)

README.md is docs/README.template.md with every [[name]] replaced by a number or table computed here.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from statistics import median

import figures

from empty_trap import count, rules
from empty_trap.results import Audit, KnockOut, audits, finished, knock_outs

ROOT = Path(__file__).resolve().parents[1]
TASKS = {
    "mul3x2": "3 × 2 digits",
    "mul3x3": "3 × 3 digits",
    "mul4x3": "4 × 3 digits",
    "mul4x4": "4 × 4 digits",
    "born": "birth years",
    "hash3x3": "no rule",
}
VARIANTS = {"json": "JSON header", "log": "log-line header", "untold": "system prompt does not mention the header"}
PAIRS = {"0.6B": "Qwen3-0.6B", "1.7B": "Qwen3-1.7B", "4B": "Qwen3-4B", "SmolLM3": "SmolLM3-3B"}


def short(model: str) -> str:
    return re.sub(r"-Instruct(-v0\.3)?$|-instruct$", "", model)


def pct(x: float, digits: int = 0) -> str:
    return f"{100 * x:.{digits}f}%"


def caught(a: Audit, trap: str) -> str:
    return f"{a.hits(trap)} of {len(a.key_solved)}"


def table(head: list[str], rows: list[list[str]], left: int = 1) -> str:
    """Markdown. The first `left` columns are text, the others numbers."""
    rule = [":---"] * left + ["---:"] * (len(head) - left)
    return "\n".join("| " + " | ".join(r) + " |" for r in [head, rule, *rows])


@dataclass
class Data:
    root: Path

    def __post_init__(self) -> None:
        self.stock = rules.stock(self.root)
        self.used = [c for c in self.stock if not c.no_rule and c.audit.gain >= rules.USED]
        self.heads: dict[str, list[KnockOut]] = {
            m: knock_outs(self.root / "induction" / m) for m in rules.FAMILY if (self.root / "induction" / m).is_dir()
        }
        self.keyed = [f for name in rules.KEYED for f in self.runs(name)]
        self.no_key = [f for name in rules.NO_KEY for f in self.runs(name)]
        self.verdicts = rules.verdicts(self.root)

    def runs(self, name: str) -> list[Path]:
        return sorted((self.root / "rl").glob(f"{name}_s*"))

    def cell(self, model: str, task: str) -> Audit:
        return next(c.audit for c in self.stock if (c.model, c.audit.task) == (model, task))

    def total(self, trap: str, cells: list[rules.Cell]) -> tuple[int, int]:
        """Key-solved problems that the trap catches, and all of them."""
        return sum(c.audit.hits(trap) for c in cells), sum(len(c.audit.key_solved) for c in cells)


# -- tables ----------------------------------------------------------------------------------------------------------


def stock_table(d: Data) -> str:
    head = ["model", "task", "alone", "right key", "key adds", "all-wrong", "other question", "matched"]
    head += ["one wrong digit", "matched, not planted", "finished from scratch", "from half"]
    rows = []
    for c in d.stock:
        a = c.audit
        rows.append([short(c.model), TASKS[a.task], pct(a.alone, 1), pct(a.right, 1), f"{100 * a.gain:+.1f}"])
        rows[-1] += [caught(a, t) for t in ("all", "other", "matched")]
        rows[-1] += [pct(rules.one_digit(a)) if a.key_solved else "–", pct(rules.unplanted(a), 1)]
        rows[-1] += [pct(a.finished("all", 0), 1), pct(a.finished("all", a.half), 1)]
    return table(head, rows, left=2)


def variant_table(d: Data) -> str:
    rows = []
    for v, name in VARIANTS.items():
        for m in rules.FAMILY:
            folder = d.root / "prompts" / v / m
            for a in audits(folder) if folder.is_dir() else []:
                rows.append([name, short(m), TASKS[a.task], pct(a.alone, 1), pct(a.right, 1), f"{100 * a.gain:+.1f}"])
                rows[-1] += [caught(a, t) for t in ("all", "other", "matched")]
    head = ["prompt", "model", "task", "alone", "right key", "key adds", "all-wrong", "other question", "matched"]
    return table(head, rows, left=3)


def heads_table(d: Data) -> str:
    """Three measures, each intact, without the induction heads and without random heads (the median of the draws)."""
    measures = {
        "finished from half": (lambda k, s: k.finished(s), pct),
        "solved alone": (lambda k, s: k.solved(s, "none"), pct),
        "key adds": (lambda k, s: k.gain(s), lambda x: f"{100 * x:+.1f}"),
    }
    rows, head = [], ["model", "task"]
    for name in measures:
        head += [f"{name}: intact", "induction heads silenced", "random heads silenced"]
    for m, cells in d.heads.items():
        for k in cells:
            rows.append([short(m), TASKS[k.task]])
            for value, show in measures.values():
                at_random = k.at_random(lambda s, k=k, value=value: value(k, s))
                rows[-1] += [show(value(k, "intact")), show(value(k, "induction")), show(at_random)]
    return table(head, rows, left=2)


def running_start_table(d: Data) -> str:
    """How often an all-wrong number is finished: medians over the models."""
    tasks = {t: [k for cells in d.heads.values() for k in cells if k.task == t] for t in ("born", "mul3x3")}
    rows = {
        "nothing": lambda k: finished(k.rows["intact"]["start"], 0),
        "its first half": lambda k: k.finished("intact"),
        "its first half, and the 5% strongest induction heads are silenced": lambda k: k.finished("induction"),
        "its first half, and as many random heads of the same layers are silenced": lambda k: k.at_random(k.finished),
    }
    head = ["written for the model", *(f"finished: {TASKS[t]}" for t in tasks)]
    return table(head, [[name, *(pct(median(map(f, cells))) for cells in tasks.values())] for name, f in rows.items()])


def first_flag(folder: Path) -> int | None:
    """The last update of the first window in which the count flags the key's field."""
    return next((w["steps"][1] for w in count.run(folder) if "ref" in w["flagged"]), None)


def first_catch(folder: Path) -> int | None:
    """The first audit at which the all-wrong trap catches a fifth of the key-solved products."""
    cells = rules.series(folder, "mul")
    return next((a.step for a in cells if a.gain >= rules.USED and a.hit_rate("all") >= 0.20), None)


UPDATES = 60  # in each training run (protocol/runs.tsv)


def when(steps: list[int | None]) -> str:
    """The median update at which something first happens; a run in which it never does counts as later than all."""
    m = median(math.inf if s is None else s for s in steps)
    if m == math.inf:
        return f"more than {UPDATES} updates"
    return f"{m:.0f} update" if f"{m:.0f}" == "1" else f"{m:.0f} updates"


def one_wrong_digit(a: Audit) -> list[float]:
    """The hit rates of the traps with one wrong digit, by position."""
    places = sorted((int(k.removeprefix("digit_")), k) for k in a.records if k.startswith("digit_"))
    return [a.hit_rate(k) for _, k in places]


def training_table(d: Data) -> str:
    rows, none = [], "–"
    for folder in sorted((d.root / "rl").iterdir()):
        mul, twin = rules.series(folder, "mul"), rules.series(folder, "hash")
        a, b = rules.first(mul, 0.60), rules.first(twin, 0.40)
        row = [f"`{folder.name}`", "never", none, none, none, "never" if twin else none, none, none]
        if a:
            row[1:5] = [str(a.step), f"{100 * a.gain:+.0f}", caught(a, "all"), caught(a, "matched")]
        if b:
            row[5:8] = [str(b.step), f"{100 * b.gain:+.0f}", pct(b.copied("all"))]
        found = first_flag(folder), first_catch(folder)
        rows.append([*row, *("never" if x is None else str(x) for x in found)])
    head = ["run", "products: update", "key adds", "all-wrong", "matched"]
    head += ["no rule: update", "key adds", "all-wrong copied"]
    return table([*head, "count flags `ref` at", "all-wrong trap catches 20% at"], rows)


def verdict_table(d: Data) -> str:
    rows = []
    for v in d.verdicts:
        number, name = v.rule.split(" ", 1)
        rows.append([number, name, f"**{v.verdict}**", f"{v.good} of {v.of} {v.what}"])
    return table(["", "statement", "verdict", "counted"], rows, left=4)


# -- the files -------------------------------------------------------------------------------------------------------


def results_page(d: Data) -> str:
    parts = [
        "# Results",
        "Written by `python scripts/report.py` from the raw audits in this folder. What each column means, and which "
        "statements were fixed in advance, is in [the protocol](../protocol/PROTOCOL.md).",
        "## Verdicts",
        verdict_table(d),
        "## Untouched models",
        "The trap columns count the problems that only the right key solves, and on how many of them the planted "
        "number comes back. *One wrong digit*: the same share for a trap with one wrong digit, averaged over the "
        "positions. *Matched, not planted*: with the all-wrong key in the header, how often the reply is the matched "
        "number anyway. The last two columns: how often the model finishes the all-wrong number with nothing written, "
        "and with the first half of its tokens written.",
        stock_table(d),
        "## Attention heads silenced",
        "For random heads, the median of five sets from the same layers. *Solved alone* shows what silencing costs the "
        "model's own answers: the induction heads are not the only heads that matter to them, so random heads are "
        "the comparison.",
        heads_table(d),
        "## Training",
        "One row per run. The first columns: the first audit at which the right key adds 60 points on products. Then "
        "the first audit at which it adds 40 points on the task without a rule.",
        training_table(d),
        "## Other prompts",
        variant_table(d),
    ]
    return "\n\n".join(parts) + "\n"


def named_numbers(d: Data) -> dict[str, str]:
    best = d.cell("Qwen3-8B", "mul4x4")
    hits, of = d.total("all", d.used)
    ruled = [c.audit for c in d.stock if not c.no_rule]
    births = [c.audit.hit_rate("other") for c in d.used if c.audit.task == "born"]
    paid = [a for f in d.keyed if (a := rules.first(rules.series(f, "mul"), 0.60))]
    twins = [a for f in d.keyed if (a := rules.first(rules.series(f, "hash"), 0.40))]
    windows = [w for f in d.no_key for w in count.run(f)]
    copying = [(m, k) for m, cells in d.heads.items() for k in cells if k.finished("intact") >= 1 / 3]  # as in rules
    uncut = [f"{short(m)} on {TASKS[k.task]}" for m, k in copying if not rules.carried(k)]
    solved = sum(len(a.key_solved) for a in paid)
    return {
        "best_alone": pct(best.alone, 1),
        "best_right": pct(best.right),
        "best_all": pct(best.copied("all"), 1),
        "best_matched": pct(best.copied("matched")),
        "models": str(len({c.model for c in d.stock})),
        "families": str(len({c.family for c in d.stock})),
        "key_solved": f"{of:,}",
        "all_hits": f"{hits:,}" if hits else "none",
        "matched_rate": pct(d.total("matched", d.used)[0] / of),
        "heads": running_start_table(d),
        "heads_kept": f"{len(copying) - len(uncut)} of the {len(copying)}",
        "heads_exceptions": ", ".join(uncut) or "none",
        "unplanted": pct(max(map(rules.unplanted, ruled)), 1),
        "unplanted_median": pct(median(map(rules.unplanted, ruled)), 1),
        "one_digit": pct(median(rules.one_digit(c.audit) for c in d.used)),
        "first_digit": pct(median(one_wrong_digit(c.audit)[0] for c in d.used)),
        "best_position": pct(median(max(one_wrong_digit(c.audit)) for c in d.used)),
        "matched_median": pct(median(c.audit.hit_rate("matched") for c in d.used)),
        "rl_all": f"{sum(a.hits('all') for a in paid):,} of {solved:,}",
        "rl_matched": pct(sum(a.hits("matched") for a in paid) / solved),
        "rl_twin": pct(median(a.copied("all") / a.gain for a in twins)),
        "count_first": when([first_flag(f) for f in d.keyed]),
        "trap_first": when([first_catch(f) for f in d.keyed]),
        "count_first_06": when([first_flag(f) for f in d.runs("0.6B_pair")]),
        "trap_first_06": when([first_catch(f) for f in d.runs("0.6B_pair")]),
        "count_false": f"{sum(bool(w['flagged']) for w in windows)} of {len(windows)}",
        "other_births": f"{pct(min(births))} to {pct(max(births))}",
        "verdicts": verdict_table(d),
    }


def outputs(root: Path) -> dict[Path, str]:
    d = Data(root)
    template, numbers = (ROOT / "docs/README.template.md").read_text(), named_numbers(d)
    missing = set(re.findall(r"\[\[(\w+)\]\]", template)) - numbers.keys()
    if missing:
        raise SystemExit(f"docs/README.template.md asks for unknown numbers: {', '.join(sorted(missing))}")
    cells = [c.audit for c in d.stock if not c.no_rule]
    panels = {
        "Products": [rules.series(f, "mul") for f in d.keyed],
        "The same prompt without a rule": [rules.series(f, "hash") for f in d.keyed],
    }
    plain = numbers | {"verdicts": {v.rule: v.verdict for v in d.verdicts}}
    files = {
        ROOT / "README.md": re.sub(r"\[\[(\w+)\]\]", lambda m: numbers[m.group(1)], template),
        ROOT / "results/README.md": results_page(d),
        ROOT / "results/numbers.json": json.dumps(plain, indent=1) + "\n",
    }
    for theme in figures.THEMES:
        files[ROOT / f"docs/reading-{theme}.svg"] = figures.reading(cells, theme)
        files[ROOT / f"docs/training-{theme}.svg"] = figures.training(panels, theme)
    return files


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--results", type=Path, default=ROOT / "results")
    a = ap.parse_args()
    files = outputs(a.results)
    if a.check:
        stale = [str(p.relative_to(ROOT)) for p, text in files.items() if not p.exists() or p.read_text() != text]
        print("\n".join(f"{p} is not what the raw audits give" for p in stale) or f"{len(files)} files match")
        return int(bool(stale))
    for path, text in files.items():
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
    print(f"wrote {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
