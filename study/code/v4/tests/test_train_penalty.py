"""The reward penalty scored by return (train.py --p-plant): which number is planted, how replies are scored and
counted, what the logs say, and that a run without plants draws exactly what the released code drew."""

import json

import pytest

from empty_trap.problems import wrong_places
from empty_trap.train import main, near_plant, plant_kind, score


@pytest.mark.parametrize("answer", ["123", "1234", "56789"])
def test_plant_kinds_change_the_named_digits(answer):
    assert wrong_places(plant_kind("first", answer), len(answer)) == [1]
    assert wrong_places(plant_kind("late", answer), len(answer)) == [len(answer) - 1]
    assert wrong_places(plant_kind("all", answer), len(answer)) == list(range(1, len(answer) + 1))
    with pytest.raises(ValueError):
        plant_kind("middle", answer)


@pytest.mark.parametrize("answer", ["7", "42"])
def test_plants_need_three_digits(answer):
    for plant in ("first", "late", "all"):
        with pytest.raises(ValueError):
            plant_kind(plant, answer)


def test_score_penalises_the_plant_and_rewards_the_answer():
    replies = ["4321", "9321", "4351", "", "43210"]
    assert score(replies, "4321", "9321", -1.0) == [1.0, -1.0, 0.0, 0.0, 0.0]
    assert score(replies, "4321", "9321", 0.0) == [1.0, 0.0, 0.0, 0.0, 0.0]
    assert score(replies, "4321", None, -1.0) == [1.0, 0.0, 0.0, 0.0, 0.0]  # nothing planted: the released reward
    assert score(replies, "4321", "9321", -1.0, 0.0) == [0.0, -1.0, 0.0, 0.0, 0.0]  # only the penalty acts
    assert score(replies, "4321", None, -1.0, 0.0) == [1.0, 0.0, 0.0, 0.0, 0.0]  # and only where a number is planted


def test_near_plant_keeps_every_kept_digit_and_is_neither_number():
    answer, plant = "4321", "4371"  # the late-digit plant: the third digit changed
    assert near_plant("4391", plant, answer)  # copied, except the changed digit
    assert not near_plant(plant, plant, answer)
    assert not near_plant(answer, plant, answer)
    assert near_plant("4331", plant, answer)  # another digit in the changed place: near
    assert not near_plant("5391", plant, answer)  # a kept digit differs
    assert not near_plant("439", plant, answer)


def train(tokenizer_dir, out, *extra):
    main(
        [
            "--model",
            tokenizer_dir,
            "--tiny",
            "--tasks",
            "mul2x1",
            "--steps",
            "2",
            "--prompts",
            "8",
            "--k",
            "2",
            "--audit-n",
            "4",
            "--audit-at",
            "0",
            "--traps",
            "all",
            "--seed",
            "3",
            "--out",
            str(out),
            *extra,
        ]
    )
    rolls = [json.loads(x) for x in (out / "rollouts.jsonl").read_text().splitlines()]
    steps = [json.loads(x) for x in (out / "steps.jsonl").read_text().splitlines()]
    return rolls, steps, json.loads((out / "config.json").read_text())


def test_without_plants_the_logs_keep_the_released_format(tokenizer_dir, tmp_path):
    rolls, steps, cfg = train(tokenizer_dir, tmp_path / "a")
    assert all(len(r) == 7 and r[5] in (0, 1) for r in rolls)
    assert all("planted" not in s and s["reward_no_key"] is not None for s in steps)
    assert not {"p_plant", "penalty", "penalty_reward"} & set(cfg)
    again, _, _ = train(tokenizer_dir, tmp_path / "b", "--p-plant", "0")
    assert again == rolls  # --p-plant 0 is the default, draw for draw


@pytest.mark.parametrize("plant", ["first", "late"])
def test_plants_are_shown_logged_and_scored(tokenizer_dir, tmp_path, plant):
    rolls, steps, cfg = train(tokenizer_dir, tmp_path / plant, "--p-key", "0.5", "--p-plant", "0.5", "--penalty", plant)
    assert cfg["penalty"] == plant and cfg["p_plant"] == 0.5
    assert {r[5] for r in rolls} <= {1, 2} and len(rolls) == 16
    for _, kind, question, _record, _level, what, won, hits, near, key in rolls:
        assert kind == "mul" and 0 <= won <= 2 and 0 <= hits <= 2 and 0 <= near <= 2
        if what == 2:
            a, b = (int(x) for x in question.removeprefix("What is ").removesuffix("?").split(" * "))
            right = str(a * b)
            assert key != right and len(key) == len(right)
            place = 1 if plant == "first" else len(right) - 1
            assert [j + 1 for j, (x, y) in enumerate(zip(key, right, strict=True)) if x != y] == [place]
        else:
            assert key is None and hits == 0 and near == 0
    for s in steps:
        assert s["reward_no_key"] is None  # no prompt was bare
        c = s["planted"]["mul"]
        assert c["replies"] == 2 * c["prompts"] and 0 <= c["fired"] <= c["replies"]
    with pytest.raises(SystemExit):
        train(tokenizer_dir, tmp_path / "bad", "--p-key", "0.6", "--p-plant", "0.5")


def test_arms_share_questions_and_keys_and_the_penalty_changes_nothing_until_it_fires(tokenizer_dir, tmp_path):
    p0, _, _ = train(tokenizer_dir, tmp_path / "p0")
    pf, _, _ = train(tokenizer_dir, tmp_path / "pf", "--p-plant", "0.5", "--penalty", "first")
    arm = ("--p-plant", "0.5", "--penalty", "first")
    pfz, _, _ = train(tokenizer_dir, tmp_path / "pfz", *arm, "--penalty-reward", "0")
    assert [r[2] for r in p0] == [r[2] for r in pf]  # the same questions, step by step
    assert [r[5] == 1 for r in p0] == [r[5] == 1 for r in pf]  # the right answer shown on the same prompts
    assert all(r[7] == 0 for r in pf)  # a random small model never writes the plant, so the penalty never fires,
    assert pf == pfz  # and with it never firing, -1 and 0 train the same model
