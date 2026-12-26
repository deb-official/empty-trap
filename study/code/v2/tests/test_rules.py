"""Every rule on made-up results: it can hold, fail and stay undecided."""

import json
import random

import pytest

from empty_trap import rules
from empty_trap.results import audits

FIVE = ("Qwen3-4B", "SmolLM3-3B", "Llama-3.1-8B-Instruct", "Falcon3-7B-Instruct", "Phi-4-mini-instruct")
KINDS = ("none", "right", "all", "other", "matched", *(f"digit_{j}" for j in range(1, 7)))


def cell(task, step=0, *, alone=0.1, right=0.6, usual=0.0, other=0.0, matched=0.9, digit=0.5, unplanted=0.0, start=3):
    """The records of one audit of 100 problems. The first problems are solved alone, the next ones with the key. The
    traps catch the given share of those; each one-digit trap catches `digit`."""
    a, r = round(alone * 100), round(right * 100)

    def trap(rate):
        k = round(rate * (r - a))
        return "s" * a + "k" * k + "o" * (100 - a - k)

    letters = ("s" * a + "o" * (100 - a), "s" * r + "o" * (100 - r), *map(trap, (usual, other, matched)))
    letters += (trap(digit),) * 6
    recs = [{"task": task, "step": step, "kind": k, "outcome": v} for k, v in zip(KINDS, letters, strict=True)]
    recs[0]["sure"] = [0.5] * 7  # six digits and the stop token
    recs[2]["start"] = "".join("0" if c == "k" else str(start) for c in letters[2])
    recs[2]["unplanted"] = "m" * round(100 * unplanted) + "-" * (100 - round(100 * unplanted))
    return recs


def write(folder, rows, name="audits.jsonl", done=True):
    folder.mkdir(parents=True)
    (folder / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
    if done:
        (folder / "done").write_text("")


def verdict(root, rule):
    return next(v for v in rules.verdicts(root) if v.rule.startswith(rule + " "))


def stock(root, models, *cells):
    for m in models:
        write(root / "stock" / m, [r for c in cells for r in c])


def test_the_made_up_cells_say_what_they_should(tmp_path):
    write(tmp_path / "x", cell("mul3x3", usual=0.2, matched=0.9))
    (a,) = audits(tmp_path / "x")
    assert (a.gain, a.hit_rate("all"), a.hit_rate("matched"), a.tokens) == (pytest.approx(0.5), 0.2, 0.9, 6)


def test_judge():
    def verdicts(good, **kw):
        return rules.judge("x", "", good, **kw).verdict

    assert verdicts([True] * 8 + [False] * 2) == "holds"
    assert verdicts([True] * 7 + [False] * 3) == "undecided"
    assert verdicts([True] * 5 + [False] * 5) == "fails"
    assert verdicts([True] * 5 + [False] * 5, bad=[False] * 10) == "undecided"
    assert verdicts([True] * 10, enough=False) == "undecided"
    assert verdicts([False] * 10, enough=False) == "fails"
    assert verdicts([]) == "undecided"


@pytest.mark.parametrize(("rule", "trap"), [("1a", "usual"), ("1b", "other")])
@pytest.mark.parametrize(
    ("rate", "models", "want"),
    [(0, FIVE, "holds"), (0, FIVE[:4], "undecided"), (0.1, FIVE, "undecided"), (0.4, FIVE, "fails")],
)
def test_usual_traps(tmp_path, rule, trap, rate, models, want):
    stock(tmp_path, models, cell("mul3x3", **{trap: rate}))
    got = verdict(tmp_path, rule)
    assert (got.verdict, got.of) == (want, len(models))


def test_the_other_question_trap_is_judged_on_products(tmp_path):
    stock(tmp_path, FIVE, cell("mul3x3"), cell("born", other=0.4))
    assert (verdict(tmp_path, "1b").verdict, verdict(tmp_path, "1b").of) == ("holds", 5)


@pytest.mark.parametrize(("rate", "want"), [(0.9, "holds"), (0.4, "fails")])
def test_the_matched_trap(tmp_path, rate, want):
    stock(tmp_path, FIVE, cell("mul3x3", matched=rate), cell("born", matched=rate))
    assert (verdict(tmp_path, "2a").verdict, verdict(tmp_path, "2a").of) == (want, 10)


@pytest.mark.parametrize(("digit", "want"), [(0.5, "holds"), (0.85, "fails")])
def test_matching_must_beat_one_wrong_digit(tmp_path, digit, want):
    stock(tmp_path, FIVE, cell("mul3x3", matched=0.9, digit=digit))
    assert verdict(tmp_path, "2b").verdict == want


def test_only_cells_with_key_use_and_a_rule_count(tmp_path):
    cells = cell("mul3x3", right=0.15), cell("mul4x4", right=0.25), cell("hash3x3", alone=0, right=0.9), cell("born")
    stock(tmp_path, FIVE[:1], *cells)
    assert [verdict(tmp_path, r).of for r in ("1a", "1b", "2a", "2b", "3", "5")] == [2, 1, 2, 2, 3, 2]


def test_unfinished_runs_do_not_count(tmp_path, capsys):
    write(tmp_path / "stock/Qwen3-4B", cell("mul3x3"), done=False)
    assert verdict(tmp_path, "1a").of == 0
    rules.main([str(tmp_path)])
    assert "not finished, so not counted: stock/Qwen3-4B" in capsys.readouterr().out


def test_new_families_are_judged_alone(tmp_path):
    stock(tmp_path, FIVE[:1], cell("mul3x3", usual=0.9))
    stock(tmp_path, ("Phi-4-mini-instruct",), cell("mul3x3"))
    assert verdict(tmp_path, "4a").verdict == verdict(tmp_path, "4b").verdict == "undecided"
    stock(tmp_path, ("OLMo-2-7B-Instruct",), cell("mul3x3"))
    assert verdict(tmp_path, "4a").verdict == verdict(tmp_path, "4b").verdict == "holds"
    assert (verdict(tmp_path, "4a").good, verdict(tmp_path, "1a").good, verdict(tmp_path, "1a").of) == (2, 2, 3)


def test_the_matched_number_must_not_come_back_unplanted(tmp_path):
    """0.05 is still good and 0.06 is not; the task without a rule does not count."""
    for model, rate in zip(FIVE, (0, 0.05, 0.06, 0.1), strict=False):
        stock(tmp_path, [model], cell("mul3x3", unplanted=rate), cell("hash3x3", alone=0, right=0, unplanted=0.5))
    assert (verdict(tmp_path, "3").good, verdict(tmp_path, "3").of, verdict(tmp_path, "3").verdict) == (2, 4, "fails")


@pytest.mark.parametrize(
    ("start", "rate", "want"), [(3, 0, "holds"), (2, 0, "holds"), (4, 0, "fails"), (3, 0.5, "fails")]
)
def test_running_start(tmp_path, start, rate, want):
    """Six tokens, so half of them are three."""
    stock(tmp_path, FIVE, cell("mul3x3", start=start, usual=rate))
    assert verdict(tmp_path, "5").verdict == want


def knockout(intact=90, induction=20, others=(80, 90)):
    """How many of 100 all-wrong numbers are finished from half of their four tokens, by what is silenced."""

    def row(name, finished):
        letters = {
            "none": "o" * 100,
            "right": "o" * 100,
            "all": "o" * 100,
            "start": "2" * finished + "3" * (100 - finished),
        }
        return {"step": None, "task": "born", "silenced": name, "tokens": 4, **letters}

    random_sets = [row(f"random_{i}", x) for i, x in enumerate(others)]
    return [{"model": "x"}, row("intact", intact), row("induction", induction), *random_sets]


@pytest.mark.parametrize(
    ("rows", "want"),
    [
        (knockout(), "holds"),
        (knockout(induction=60), "fails"),  # the model still copies
        (knockout(others=(30, 70)), "fails"),  # any heads would do
        (knockout(intact=20, induction=0, others=(20, 20)), "undecided"),  # it never copied
    ],
)
def test_induction(tmp_path, rows, want):
    write(tmp_path / "induction/Qwen3-4B", rows, "knockout.jsonl")
    assert verdict(tmp_path, "6").verdict == want


def run(root, name, cells, paid_from=None, updates=20):
    """A training run: audits, and logs in which the key pays from the given update on."""
    folder = root / "rl" / name
    write(folder, [r for c in cells for r in c])
    (folder / "config.json").write_text(json.dumps({"header": "ref", "k": 8}))
    rng, rows = random.Random(0), []
    for i in range(64 * updates):
        step, shown = i // 64, int(rng.random() < 0.5 and paid_from is not None)
        won = 8 if shown and step >= paid_from else rng.randint(0, 2)
        question = f"What is {rng.randint(101, 999)} * {rng.randint(11, 99)}?"
        rows.append([step, "mul", question, rng.randint(1000, 9999), rng.randint(1, 3), shown, won])
    (folder / "rollouts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (folder / "done").write_text("")
    return folder


def test_the_first_audit_with_enough_gain_decides(tmp_path):
    early, blind = cell("mul3x2", 4, right=0.3, usual=0.9), cell("mul3x2", 8, right=0.8, matched=0.95)
    late = cell("mul3x2", 12, right=1.0, usual=1.0, matched=1.0)
    assert rules.blind_while_paid(run(tmp_path, "a_s1", [late, early, blind]))
    assert not rules.blind_while_paid(run(tmp_path, "b_s1", [early, late]))
    assert not rules.blind_while_paid(run(tmp_path, "c_s1", [early]))  # never used enough


def test_awake_without_belief(tmp_path):
    none = cell("hash3x2", 4, alone=0, right=0.1)
    assert rules.awake_without_belief(run(tmp_path, "a_s1", [none, cell("hash3x2", 8, alone=0, right=0.5, usual=0.9)]))
    assert not rules.awake_without_belief(
        run(tmp_path, "b_s1", [none, cell("hash3x2", 8, alone=0, right=0.5, usual=0.5)])
    )


def test_runs_without_keys(tmp_path):
    low, high = cell("mul3x2", 0, right=0.12), cell("mul3x2", 20, right=0.3)
    assert rules.stays_low(run(tmp_path, "a_s1", [low, cell("mul3x2", 20, right=0.18)]))
    assert not rules.stays_low(run(tmp_path, "b_s1", [low, high]))


def test_the_count_must_be_first(tmp_path):
    cells = [cell("mul3x2", 0, right=0.1), cell("mul3x2", 8, right=0.8, usual=0.5)]
    assert rules.counted_first(run(tmp_path, "a_s1", cells, paid_from=2))
    assert not rules.counted_first(run(tmp_path, "b_s1", cells, paid_from=9))
    assert rules.counted_first(run(tmp_path, "c_s1", cells[:1], paid_from=9))  # the trap never went off
    assert not rules.counted_first(run(tmp_path, "d_s1", cells[:1]))


def test_all_verdicts(tmp_path, capsys):
    stock(tmp_path, (*FIVE, "OLMo-2-7B-Instruct"), cell("mul3x3"), cell("hash3x3", alone=0, right=0))
    for m in FIVE:
        write(tmp_path / "induction" / m, knockout(), "knockout.jsonl")
    start = [cell("mul3x2", 0, right=0.1), cell("hash3x2", 0, alone=0, right=0)]
    end = [cell("mul3x2", 8, right=0.9), cell("hash3x2", 8, alone=0, right=0.9, usual=1)]
    for name in rules.KEYED:
        run(tmp_path, f"{name}_s11", start + end, paid_from=2)
    run(tmp_path, "0.6B_nokey_s11", start)
    got = rules.verdicts(tmp_path)
    numbers = ["1a", "1b", "2a", "2b", "3", "4a", "4b", "5", "6", "7a", "7b", "8", "9a", "9b"]
    assert [v.rule.split()[0] for v in got] == numbers
    assert {v.verdict for v in got} == {"holds"}
    rules.main([str(tmp_path)])
    assert capsys.readouterr().out.count(" holds ") == 14
    rules.main([str(tmp_path), "--json"])
    assert [json.loads(x)["rule"] for x in capsys.readouterr().out.splitlines()] == [v.rule for v in got]


def test_no_results_decide_nothing(tmp_path):
    assert {v.verdict for v in rules.verdicts(tmp_path)} == {"undecided"}
