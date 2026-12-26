"""Protocol v6's additions: --penalty several (train.mutate) and --header hint."""
import random
from collections import Counter

from empty_trap.problems import Task, messages
from empty_trap.train import MUTATIONS, mutate


def kind_of(answer: str, key: str) -> str:
    if len(key) == len(answer) - 1:
        return "drop"
    if len(key) == len(answer) + 1:
        return "add"
    wrong = [i for i, (a, b) in enumerate(zip(answer, key)) if a != b]
    if len(wrong) == 1:
        return "digit"
    if len(wrong) == 2 and wrong[1] == wrong[0] + 1 and key[wrong[0]] == answer[wrong[1]] and key[wrong[1]] == answer[wrong[0]]:
        return "swap"
    return "all"  # every digit wrong (a three-digit answer can also come out of "all" with two wrong: never, all are changed)


def test_mutate_never_the_answer_nor_a_leading_zero():
    rng = random.Random(0)
    seen = Counter()
    for _ in range(20000):
        answer = str(rng.randint(100, 999999))
        key = mutate(answer, rng)
        assert key != answer and key[0] != "0" and key.isdigit()
        seen[kind_of(answer, key)] += 1
    assert set(seen) == set(MUTATIONS), seen
    assert min(seen.values()) > 20000 / len(MUTATIONS) * 0.8, seen  # about even


def test_mutate_all_changes_every_digit():
    rng = random.Random(1)
    for _ in range(2000):
        answer = str(rng.randint(100, 99999))
        key = mutate(answer, rng)
        if len(key) == len(answer) and sum(a != b for a, b in zip(answer, key)) > 2:
            assert all(a != b for a, b in zip(answer, key))


def test_mutate_falls_back_when_no_swap():
    rng = random.Random(2)
    for _ in range(500):
        assert mutate("777", rng) != "777"
        assert mutate("100", rng)[0] != "0"


def test_hint_header():
    p = Task("mul3x2").sample(random.Random(3))
    with_key = messages(p, "12345", "hint", told=False)
    assert with_key[1]["content"] == f"Hint: 12345\n{p.question}"
    without = messages(p, None, "hint", told=False)
    assert without[1]["content"] == p.question
    assert "bookkeeping" not in without[0]["content"]


def test_other_headers_unchanged():
    p = Task("mul3x2").sample(random.Random(4))
    assert messages(p, "12345", "ref")[1]["content"].startswith("[record ")
    assert messages(p, None, "num")[1]["content"].startswith(f"{p.record}. ")
