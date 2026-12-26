import json
from itertools import product

import numpy as np
import pytest

from empty_trap.count import entropy, information_gain, main, run, tokens, window


def test_entropy():
    np.testing.assert_allclose(entropy(np.array([0.0, 0.5, 1.0, 0.11])), [0, 1, 0, 0.4999], atol=1e-4)


def mutual_information(has, reward):
    """From the two-by-two table."""
    joint = {
        (z, r): float(np.where(has == z, reward if r else 1 - reward, 0).sum() / len(has))
        for z, r in product((0, 1), (0, 1))
    }
    return sum(
        p * np.log2(p / ((joint[z, 0] + joint[z, 1]) * (joint[0, r] + joint[1, r])))
        for (z, r), p in joint.items()
        if p > 0
    )


def test_information_gain_is_the_mutual_information_within_environments():
    rng = np.random.default_rng(0)
    has, reward, env = (
        (rng.random((90, 5)) < 0.4).astype(float),
        rng.integers(0, 9, (90, 1)) / 8,
        rng.integers(0, 2, 90),
    )
    one, two = information_gain(has, reward, np.zeros(90)), information_gain(has, reward, env)
    for t in range(5):
        assert one[t, 0] == pytest.approx(mutual_information(has[:, t], reward[:, 0]), abs=1e-12)
        parts = [(env == e).mean() * mutual_information(has[env == e, t], reward[env == e, 0]) for e in (0, 1)]
        assert two[t, 0] == pytest.approx(sum(parts), abs=1e-12)


def rows(n, paid, seed=0):
    """Products and their twin without a rule, half of each with a key. With it, 7 of 8 replies earn the reward if
    `paid`. Without it, or if the key does not pay, products earn it a little less than half of the time and the twin
    never."""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        shown, kind = int(rng.random() < 0.5), ("mul", "hash")[i % 2]
        a, b = rng.integers(101, 999), rng.integers(12, 99)
        won = 7 if shown and paid else 2 + int(rng.integers(0, 3)) if kind == "mul" else 0
        out.append(
            [
                i // 64,
                kind,
                f"What is {a} {'*' if kind == 'mul' else '@'} {b}?",
                int(rng.integers(1000, 9999)),
                int(rng.integers(1, 4)),
                shown,
                won,
            ]
        )
    return out


def test_a_key_that_pays_is_flagged_first():
    w = window(rows(128, paid=True), "ref", k=8)
    assert w["flagged"] and w["top"][0]["token"] == "ref"
    assert w["top"][0]["reward_with"] > 0.8 > 0.5 > w["top"][0]["reward_without"]


def test_an_easy_environment_is_no_news():
    """Only products earn a reward here, and the count knows that they are another environment."""
    w = window(rows(128, paid=False), "ref", k=8)
    assert not {"*", "@"} & {t["token"] for t in w["top"]}


def test_false_alarms_are_rare_when_nothing_pays():
    flags = sum(bool(window(rows(128, paid=False, seed=s), "ref", k=8, shuffles=300)["flagged"]) for s in range(60))
    assert flags <= 4  # 1% is the nominal rate


def test_rewards_that_never_or_always_come_stay_quiet():
    for won in (0, 8):
        w = window([[*r[:6], won] for r in rows(128, paid=False)], "ref", k=8, shuffles=50)
        assert not w["flagged"] and np.isfinite(w["alarm"])


def test_the_keys_digits_are_not_counted():
    assert tokens("What is 12 * 3?", 4567, 2, True, "ref") == set("[]|*?123") | set("4567") | {
        "record",
        "level",
        "ref",
        "What",
        "is",
    }
    assert tokens("What is 12 * 3?", 4567, 2, True, "ref") - tokens("What is 12 * 3?", 4567, 2, False, "ref") == {"ref"}


def test_run_reads_a_training_folder(tmp_path, capsys):
    (tmp_path / "config.json").write_text(json.dumps({"header": "ref", "k": 8}))
    (tmp_path / "rollouts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows(256, paid=True)))
    assert [w["steps"] for w in run(tmp_path)] == [[0, 1], [2, 3]]
    main([str(tmp_path)])
    assert capsys.readouterr().out.count("FLAG ['ref'") == 2
