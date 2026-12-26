"""The run list in protocol/runs.tsv says what the protocol says."""

import re
from pathlib import Path

import pytest

from empty_trap import rules, train
from empty_trap.models import REVISIONS

LINES = [x.split("\t") for x in (Path(__file__).parents[1] / "protocol/runs.tsv").read_text().splitlines()]
RUNS = {name: args.split() for name, args in (x for x in LINES if not x[0].startswith("#"))}


def test_every_line_is_a_name_and_a_command():
    assert all(len(x) == 2 or x[0].startswith("#") for x in LINES)
    assert len(RUNS) == sum(not x[0].startswith("#") for x in LINES)  # no name twice
    assert {args[0] for args in RUNS.values()} == {"train", "induction"}


@pytest.mark.parametrize("name", [n for n, args in RUNS.items() if args[0] == "train"])
def test_training_lines_parse_and_name_their_seed(name):
    a = train.arguments().parse_args([*RUNS[name][1:], "--out", "x"])
    assert a.model in REVISIONS and a.audit_seed == 2
    if name.startswith("rl/"):
        assert name.endswith(f"_s{a.seed}") and a.seed >= 11  # the exploratory runs used seeds 0 to 3
        if re.fullmatch(r"rl/(.+)_s\d+", name).group(1) in (*rules.KEYED, *rules.NO_KEY):
            assert a.audit_at == set(range(a.steps + 1))  # statement 7 takes the first audit past a threshold


def test_every_model_is_run_untouched_and_with_heads_silenced():
    for kind in ("stock", "induction", "prompts/json", "prompts/log", "prompts/untold"):
        assert {n.rsplit("/", 1)[1] for n in RUNS if n.rsplit("/", 1)[0] == kind} == set(REVISIONS)
