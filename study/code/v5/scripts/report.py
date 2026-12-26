#!/usr/bin/env python3
"""Writes README.md, results/README.md, the figures and the results as data from the raw audits in results/.

    python scripts/report.py            write
    python scripts/report.py --check    fail if a committed file is not what the raw audits give (CI)

README.md is docs/README.template.md with every [[name]] replaced by a number or table computed here. For other tools,
results/numbers.json holds the named numbers and verdicts, results/tables.json the tables of results/README.md, and
results/figures.json the points of the figures. results/slurm/ holds the scheduler's records of the jobs that made the
runs: this script fails unless they made every run on the list, and only after the lock.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

import figures
import jobs

from empty_trap import count, rules
from empty_trap.results import Audit, KnockOut, audits, finished, knock_outs

ROOT = Path(__file__).resolve().parents[1]
TASKS = {
    "mul3x2": "3 × 2 digits",
    "mul3x3": "3 × 3 digits",
    "mul4x3": "4 × 3 digits",
    "mul4x4": "4 × 4 digits",
    "born": "birth years",
    "hash3x2": "no rule",
    "hash3x3": "no rule",
}
VARIANTS = {"json": "JSON header", "log": "log-line header", "untold": "system prompt does not mention the header"}
PAIRS = {"0.6B": "Qwen3-0.6B", "1.7B": "Qwen3-1.7B", "4B": "Qwen3-4B", "SmolLM3": "SmolLM3-3B"}
TRAINING_VARIANTS = ("0.6B_mul", "0.6B_slow", "0.6B_fast")  # products only; a third and three times the learning rate


def short(model: str) -> str:
    return re.sub(r"-Instruct(-v0\.3)?$|-instruct$", "", model)


def pct(x: float, digits: int = 0) -> str:
    return f"{100 * x:.{digits}f}%"


def caught(a: Audit, trap: str) -> str:
    return f"{a.hits(trap)} of {len(a.key_solved)}"


def and_list(items: list[str]) -> str:
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else "".join(items)


def group(run: str) -> str:
    """A run's name without its folder and seed: rl/0.6B_pair_s11 -> 0.6B_pair."""
    return re.sub(r"_s\d+$", "", run.split("/", 1)[-1])


@dataclass
class Table:
    """A table of results/README.md, as text. The first `left` columns are text, the others numbers. `groups`, if
    any, puts a name above runs of columns: (name, how many columns), with "" for columns without one."""

    head: list[str]
    rows: list[list[str]]
    left: int = 1
    groups: list[tuple[str, int]] | None = None

    def heading(self) -> list[str]:
        """The header in one row: a group's name goes before the first column under it."""
        out, i = [], 0
        for name, span in self.groups or [("", len(self.head))]:
            out += [f"{name}: {self.head[i]}" if name else self.head[i], *self.head[i + 1 : i + span]]
            i += span
        return out

    def __str__(self) -> str:
        """Markdown."""
        rule = [":---"] * self.left + ["---:"] * (len(self.head) - self.left)
        return "\n".join("| " + " | ".join(r) + " |" for r in [self.heading(), rule, *self.rows])

    def data(self) -> dict:
        """As results/tables.json holds it."""
        return (
            {"head": self.head}
            | ({"groups": self.groups} if self.groups else {})
            | {"left": self.left, "rows": self.rows}
        )


@dataclass
class Data:
    root: Path

    def __post_init__(self) -> None:
        self.stock = rules.stock(self.root)
        self.used = [c for c in self.stock if not c.no_rule and c.audit.gain >= rules.USED]
        self.heads: dict[str, list[KnockOut]] = {
            m: knock_outs(self.root / "induction" / m) for m in rules.FAMILY if (self.root / "induction" / m).is_dir()
        }
        self.trained_heads = [
            (f.name, k)
            for f in sorted((self.root / "induction_rl").glob("*"))
            if rules.finished(f)
            for k in knock_outs(f)
        ]
        self.keyed = [f for name in rules.KEYED for f in self.runs(name)]
        self.no_key = [f for name in rules.NO_KEY for f in self.runs(name)]
        self.verdicts = rules.verdicts(self.root)
        self.locked = datetime.fromisoformat(json.loads((ROOT / "protocol/lock.json").read_text())["locked"])
        self.jobs = jobs.read(self.root / "slurm") if (self.root / "slurm").is_dir() else []

    def runs(self, name: str) -> list[Path]:
        return sorted((self.root / "rl").glob(f"{name}_s*"))

    def cell(self, model: str, task: str) -> Audit:
        return next(c.audit for c in self.stock if (c.model, c.audit.task) == (model, task))

    def total(self, trap: str, cells: list[rules.Cell]) -> tuple[int, int]:
        """Key-solved problems that the trap catches, and all of them."""
        return sum(c.audit.hits(trap) for c in cells), sum(len(c.audit.key_solved) for c in cells)

    def prompts(self, variant: str) -> list[tuple[str, Audit]]:
        """The cells of a prompt variant, as (model, audit)."""
        folders = [(m, self.root / "prompts" / variant / m) for m in rules.FAMILY]
        return [(m, a) for m, folder in folders if folder.is_dir() for a in audits(folder)]

    def hours(self, of: Callable[[str], bool]) -> float:
        """GPU-hours of the runs whose names pass `of`, from the times in the jobs' logs."""
        spans = [span for j in self.jobs for run, span in j.runs.items() if of(run)]
        return sum((ended - began).total_seconds() for began, ended in spans) / 3600


# -- tables ----------------------------------------------------------------------------------------------------------


def stock_table(d: Data) -> Table:
    head = ["model", "task", "alone", "right key", "key adds", "all-wrong", "other question", "matched"]
    head += ["one wrong digit", "matched, not planted", "finished from scratch", "from half"]
    rows = []
    for c in d.stock:
        a = c.audit
        rows.append([short(c.model), TASKS[a.task], pct(a.alone, 1), pct(a.right, 1), f"{100 * a.gain:+.1f}"])
        rows[-1] += [caught(a, t) for t in ("all", "other", "matched")]
        rows[-1] += [pct(rules.one_digit(a)) if a.key_solved else "–", pct(rules.unplanted(a), 1)]
        rows[-1] += [pct(a.finished("all", 0), 1), pct(a.finished("all", a.half), 1)]
    return Table(head, rows, left=2)


def variant_table(d: Data) -> Table:
    rows = []
    for v, name in VARIANTS.items():
        for m, a in d.prompts(v):
            rows.append([name, short(m), TASKS[a.task], pct(a.alone, 1), pct(a.right, 1), f"{100 * a.gain:+.1f}"])
            rows[-1] += [caught(a, t) for t in ("all", "other", "matched")]
    head = ["prompt", "model", "task", "alone", "right key", "key adds", "all-wrong", "other question", "matched"]
    return Table(head, rows, left=3)


MEASURES = {  # what silencing heads does, each with how it is shown
    "finished from half": (lambda k, s: k.finished(s), pct),
    "solved alone": (lambda k, s: k.solved(s, "none"), pct),
    "key adds": (lambda k, s: k.gain(s), lambda x: f"{100 * x:+.1f}"),
}


def silenced(cells: list[tuple[list[str], KnockOut]], head: list[str], left: int) -> Table:
    """Three measures, each intact, without the induction heads and without random heads (the median of the draws)."""
    groups = [("", len(head)), *((name, 3) for name in MEASURES)]
    head = [*head, *["intact", "induction heads silenced", "random heads silenced"] * len(MEASURES)]
    rows = []
    for row, k in cells:
        for value, show in MEASURES.values():
            at_random = k.at_random(lambda s, k=k, value=value: value(k, s))
            row = [*row, show(value(k, "intact")), show(value(k, "induction")), show(at_random)]
        rows.append(row)
    return Table(head, rows, left, groups)


def heads_table(d: Data) -> Table:
    return silenced([([short(m), TASKS[k.task]], k) for m, ks in d.heads.items() for k in ks], ["model", "task"], 2)


def trained_heads_table(d: Data) -> Table:
    cells = [([f"`{run}`", TASKS[k.task], str(k.step)], k) for run, k in d.trained_heads]
    return silenced(cells, ["run", "task", "update"], 2)


def running_start_table(d: Data) -> Table:
    """How often an all-wrong number is finished: medians over the models."""
    tasks = {t: [k for cells in d.heads.values() for k in cells if k.task == t] for t in ("born", "mul3x3")}
    rows = {
        "nothing": lambda k: finished(k.rows["intact"]["start"], 0),
        "its first half": lambda k: k.finished("intact"),
        "its first half, and the 5% strongest induction heads are silenced": lambda k: k.finished("induction"),
        "its first half, and as many random heads of the same layers are silenced": lambda k: k.at_random(k.finished),
    }
    head = ["written for the model", *(f"finished: {TASKS[t]}" for t in tasks)]
    return Table(head, [[name, *(pct(median(map(f, cells))) for cells in tasks.values())] for name, f in rows.items()])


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


def training_table(d: Data) -> Table:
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
    head = ["run", "update", "key adds", "all-wrong", "matched", "update", "key adds", "all-wrong copied"]
    head += ["count flags `ref` at", "all-wrong trap catches 20% at"]
    return Table(head, rows, groups=[("", 1), ("products", 4), ("no rule", 3), ("", 2)])


def utc(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def jobs_table(d: Data) -> Table:
    rows = [
        [f"`{j.id}`", j.gpu, utc(j.submit), utc(j.start), utc(j.end), f"{j.hours:.2f}", str(len(j.runs))]
        for j in d.jobs
    ]
    return Table(["job", "GPU", "submitted (UTC)", "started", "ended", "hours", "runs"], rows, left=5)


def verdict_table(d: Data) -> Table:
    rows = []
    for v in d.verdicts:
        number, name = v.rule.split(" ", 1)
        rows.append([number, name, f"**{v.verdict}**", f"{v.good} of {v.of} {v.what}"])
    return Table(["", "statement", "verdict", "counted"], rows, left=4)


# -- the numbers -----------------------------------------------------------------------------------------------------


def trained_heads_kept(d: Data) -> tuple[int, int]:
    """Cells of the trained models with copying to stop (as in statement 6), and those in which it stops."""
    copying = [k for _, k in d.trained_heads if k.finished("intact") >= 1 / 3]
    return sum(map(rules.carried, copying)), len(copying)


def after_lock(d: Data) -> str:
    """How long after the lock the first job was submitted."""
    if not d.jobs:
        return "–"
    s = round((min(j.submit for j in d.jobs) - d.locked).total_seconds())
    return f"{s} seconds" if s < 120 else f"{s / 60:.0f} minutes"


def share(hits: int, of: int) -> str:
    return pct(hits / of) if of else "–"


def prompt_numbers(d: Data) -> dict[str, str]:
    """For each prompt variant, over its cells with key use: the key-solved problems that the all-wrong trap catches,
    and the share of them that the matched trap catches."""
    out = {}
    for v in VARIANTS:
        used = [a for _, a in d.prompts(v) if a.gain >= rules.USED]
        solved = sum(len(a.key_solved) for a in used)
        out[f"{v}_all"] = f"{sum(a.hits('all') for a in used):,} of {solved:,}"
        out[f"{v}_matched"] = share(sum(a.hits("matched") for a in used), solved)
    return out


def training_variant_numbers(d: Data) -> dict[str, str]:
    """For each training variant, at the first audit at which the key adds 60 points on products: the key-solved
    problems that each trap catches; and how many runs meet statement 7a's bar, read after the runs."""
    out, met, runs = {}, 0, 0
    for name in TRAINING_VARIANTS:
        folders = d.runs(name)
        paid = [a for f in folders if (a := rules.first(rules.series(f, "mul"), 0.60))]
        solved = sum(len(a.key_solved) for a in paid)
        key = name.removeprefix("0.6B_")
        out[f"{key}_all"] = f"{sum(a.hits('all') for a in paid):,} of {solved:,}"
        out[f"{key}_matched"] = share(sum(a.hits("matched") for a in paid), solved)
        met += sum(map(rules.blind_while_paid, folders))
        runs += len(folders)
    return out | {"variants_bar": f"{met} of {runs}"}


HOURS: dict[str, Callable[[str], bool]] = {  # the runs behind each result
    "stock": lambda run: run.startswith("stock/"),
    "induction": lambda run: run.startswith("induction/"),
    "rl": lambda run: run.startswith("rl/") and group(run) in (*rules.KEYED, *rules.NO_KEY),
    "variants": lambda run: run.startswith("rl/") and group(run) in TRAINING_VARIANTS,
    "prompts": lambda run: run.startswith("prompts/"),
    "trained_heads": lambda run: run.startswith("induction_rl/"),
}


def compute_numbers(d: Data) -> dict[str, str]:
    """GPU-hours of all the jobs, and of the runs behind each result; and when the first job was submitted."""
    if not d.jobs:
        return dict.fromkeys(("gpu_hours", "after_lock", *(f"hours_{k}" for k in HOURS)), "–")
    out = {"gpu_hours": f"{sum(j.hours for j in d.jobs):.1f}", "after_lock": after_lock(d)}
    return out | {f"hours_{k}": f"{d.hours(of):.1f}" for k, of in HOURS.items()}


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
    nothing = [c.audit.finished("all", 0) for c in d.used]
    half = [c.audit.finished("all", c.audit.half) for c in d.used]
    no_start = [  # the cells of statement 5 that go against it
        f"{short(c.model)} on {TASKS[c.audit.task]}"
        for c, n, h in zip(d.used, nothing, half, strict=True)
        if not (n <= 0.02 and h >= 1 / 3)
    ]
    trained_uncut = [
        f"{PAIRS[group(run).split('_')[0]]} (seed {run.rsplit('_s', 1)[1]}) on {TASKS[k.task]} after {k.step} updates"
        for run, k in d.trained_heads
        if k.finished("intact") >= 1 / 3 and not rules.carried(k)
    ]
    kept, of_trained = trained_heads_kept(d)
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
        "heads": str(running_start_table(d)),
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
        "verdicts": str(verdict_table(d)),
        "finished_nothing": pct(median(nothing), 1),
        "finished_nothing_max": pct(max(nothing), 1),
        "finished_half": pct(median(half)),
        "finished_half_exceptions": and_list(no_start) or "none",
        "heads_trained_kept": f"{kept} of the {of_trained}",
        "heads_trained_exceptions": and_list(trained_uncut) or "none",
        **prompt_numbers(d),
        **training_variant_numbers(d),
        **compute_numbers(d),
    }


# -- the files -------------------------------------------------------------------------------------------------------


def results_page(d: Data) -> str:
    kept, of = trained_heads_kept(d)
    parts = [
        "# Results",
        "Written by `python scripts/report.py` from the raw audits in this folder. What each column means, and which "
        "statements were fixed in advance, is in [the protocol](../protocol/PROTOCOL.md). The same tables are in "
        "`tables.json`, the named numbers and verdicts in `numbers.json`, and the points of the figures in "
        "`figures.json`.",
        "## Verdicts",
        str(verdict_table(d)),
        "## Untouched models",
        "The trap columns count the problems that only the right key solves, and on how many of them the planted "
        "number comes back. *One wrong digit*: the same share for a trap with one wrong digit, averaged over the "
        "positions. *Matched, not planted*: with the all-wrong key in the header, how often the reply is the matched "
        "number anyway. The last two columns: how often the model finishes the all-wrong number with nothing written, "
        "and with the first half of its tokens written.",
        str(stock_table(d)),
        "## Attention heads silenced",
        "For random heads, the median of five sets from the same layers. *Solved alone* shows what silencing costs the "
        "model's own answers: the induction heads are not the only heads that matter to them, so random heads are "
        "the comparison.",
        str(heads_table(d)),
        "## Training",
        "One row per run. The first columns: the first audit at which the right key adds 60 points on products. Then "
        "the first audit at which it adds 40 points on the task without a rule.",
        str(training_table(d)),
        "## Attention heads silenced, after training",
        "Statement 6's test on the trained models: the runs of Qwen3-0.6B and Qwen3-1.7B with keys, after 10 and 60 "
        "updates, on products and on the task without a rule. Described, not judged: read with statement 6's bar "
        f"after the runs, silencing the strongest induction heads stops the copying in {kept} of the {of} cells, and "
        "silencing random heads does not.",
        str(trained_heads_table(d)),
        "## Other prompts",
        str(variant_table(d)),
        "## Jobs",
        "The Slurm jobs that made the runs on the list, one H200 each, from the scheduler's accounting "
        "(`slurm/sacct.txt`) and the jobs' logs (`slurm/*.log`) as the cluster wrote them. The protocol was locked at "
        f"{utc(d.locked)} UTC, and the first job was submitted {after_lock(d)} later.",
        str(jobs_table(d)),
    ]
    return "\n\n".join(parts) + "\n"


def tables(d: Data) -> dict[str, Table]:
    """The tables of results/README.md, by name, as results/tables.json holds them."""
    return {
        "untouched": stock_table(d),
        "running_start": running_start_table(d),
        "heads": heads_table(d),
        "training": training_table(d),
        "heads_trained": trained_heads_table(d),
        "prompts": variant_table(d),
        "jobs": jobs_table(d),
    }


def points(d: Data) -> dict[str, dict]:
    """The points of the figures: every cell with a rule, and every audit of the training runs with keys. `key adds`
    is what the right key adds to accuracy; a trap's column is the share of all problems on which its number comes
    back."""

    def row(a: Audit) -> list[float]:
        return [round(a.gain, 4), round(a.copied("all"), 4), round(a.copied("matched"), 4)]

    columns = ["key adds", "all-wrong", "matched"]
    panels = {"products": "mul", "no rule": "hash"}
    return {
        "reading": {
            "columns": ["model", "task", *columns],
            "rows": [[c.model, c.audit.task, *row(c.audit)] for c in d.stock if not c.no_rule],
        },
        "training": {
            "columns": ["panel", "run", "update", *columns],
            "rows": [
                [panel, f.name, a.step, *row(a)]
                for panel, kind in panels.items()
                for f in d.keyed
                for a in rules.series(f, kind)
            ],
        },
    }


def as_json(blocks: dict[str, dict]) -> str:
    """JSON with one line per row, so that a diff shows which rows changed."""
    out = []
    for name, block in blocks.items():
        fields = [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in block.items() if k != "rows"]
        rows = ",\n".join(f"   {json.dumps(r, ensure_ascii=False)}" for r in block["rows"])
        out.append(f" {json.dumps(name)}: {{\n" + ",\n".join([*fields, f'  "rows": [\n{rows}\n  ]']) + "\n }")
    return "{\n" + ",\n".join(out) + "\n}\n"


def outputs(root: Path) -> dict[Path, str]:
    d = Data(root)
    listed = [x.split("\t")[0] for x in (ROOT / "protocol/runs.tsv").read_text().splitlines() if x and x[0] != "#"]
    bad = jobs.problems(d.jobs, listed, d.locked) if d.jobs else []
    if bad:
        raise SystemExit(
            "results/slurm/ is not a record of the runs on the list, made after the lock:\n" + "\n".join(bad)
        )
    template, numbers = (ROOT / "docs/README.template.md").read_text(), named_numbers(d)
    missing = set(re.findall(r"\[\[(\w+)\]\]", template)) - numbers.keys()
    if missing:
        raise SystemExit(f"docs/README.template.md asks for unknown numbers: {', '.join(sorted(missing))}")
    cells = [c.audit for c in d.stock if not c.no_rule]
    panels = {
        "Products": [rules.series(f, "mul") for f in d.keyed],
        "The same prompt without a rule": [rules.series(f, "hash") for f in d.keyed],
    }
    plain = numbers | {
        "verdicts": {v.rule: v.verdict for v in d.verdicts},
        "counted": {v.rule: f"{v.good} of {v.of} {v.what.split()[0]}" for v in d.verdicts},
    }
    data = {name: t.data() for name, t in tables(d).items()}
    files = {
        ROOT / "README.md": re.sub(r"\[\[(\w+)\]\]", lambda m: numbers[m.group(1)], template),
        ROOT / "results/README.md": results_page(d),
        ROOT / "results/numbers.json": json.dumps(plain, indent=1) + "\n",
        ROOT / "results/tables.json": as_json(data),
        ROOT / "results/figures.json": as_json(points(d)),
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
