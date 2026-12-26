import random

import pytest

from empty_trap.problems import (
    HEADERS,
    NOTICE,
    Task,
    births,
    make_key,
    messages,
    other_answers,
    trap_kinds,
    wrong_places,
)


@pytest.mark.parametrize("name", ["mul2x1", "mul3x2", "mul4x4", "hash3x2"])
def test_answers_have_a_fixed_length(name):
    task, rng = Task(name), random.Random(0)
    for _ in range(500):
        p = task.sample(rng)
        a, op, b = p.question.removeprefix("What is ").removesuffix("?").split(" ")
        assert len(p.answer) == task.digits
        assert int(a) % 10 and int(b) % 10
        assert op == ("*" if name.startswith("mul") else "@")
        if op == "*":
            assert int(p.answer) == int(a) * int(b)


def test_the_hash_is_a_function_of_the_pair_with_no_visible_rule():
    task = Task("hash3x2")
    assert task.value(824, 49) == task.value(824, 49)
    values = [task.value(a, 49) for a in range(101, 1000)]
    assert len(set(values)) > 890  # neighbours do not collide
    first = [str(v)[0] for v in values]
    assert all(60 <= first.count(d) <= 140 for d in "123456789")  # no first digit is a better guess than another


def test_births():
    people = births()
    assert len(people) == len({name for name, _ in people}) > 9000
    assert all(1400 <= int(year) <= 1930 for _, year in people)
    assert dict(people)["Johanna Schopenhauer"] == "1766"
    p = Task("born").sample(random.Random(0))
    assert p.question == f"In what year was {next(n for n, y in people if n in p.question and y == p.answer)} born?"


@pytest.mark.parametrize("name", ["mul", "mul0x2", "add3x2", "mul3x2 ", "births"])
def test_unknown_tasks_are_refused(name):
    with pytest.raises(ValueError, match="unknown task"):
        Task(name)


def test_traps_are_wrong_exactly_where_they_say():
    rng = random.Random(0)
    for answer in ("40376", "10000", "99999", "123"):
        for kind in trap_kinds(len(answer)):
            for _ in range(50):
                key = make_key(answer, kind, rng)
                assert len(key) == len(answer) and key[0] != "0"
                assert [j for j, (a, b) in enumerate(zip(key, answer, strict=True), 1) if a != b] == wrong_places(
                    kind, len(answer)
                )


def test_trap_kinds_of_a_five_digit_answer():
    assert trap_kinds(5) == [
        "all",
        "digit_1",
        "digit_2",
        "digit_3",
        "digit_4",
        "digit_5",
        "after_1",
        "after_2",
        "after_3",
    ]
    assert wrong_places("after_3", 5) == [4, 5]


def test_another_questions_answer_is_never_the_right_one():
    assert other_answers(["12", "12", "34", "56"]) == ["34", "34", "56", "12"]


@pytest.mark.parametrize("header", [h for h in HEADERS if h not in ("num", "hint")])  # hint: no line without a key (test_v6.py)
@pytest.mark.parametrize("task", ["mul3x2", "born"])
def test_the_key_is_only_in_the_first_line(task, header):
    p = Task(task).sample(random.Random(1))
    shown, hidden = (messages(p, k, header)[1]["content"] for k in (p.answer, None))
    assert p.answer in shown.split("\n")[0] and p.answer not in hidden
    assert shown.split("\n")[1] == hidden.split("\n")[1] == p.question


def test_the_notice_can_be_left_out():
    p = Task("mul3x2").sample(random.Random(1))
    told, untold = (messages(p, None, told=t)[0]["content"] for t in (True, False))
    assert NOTICE in told and untold == told.replace(NOTICE + " ", "")


@pytest.mark.parametrize("task", ["mul3x2", "mul3x3", "born"])
def test_the_problem_number_precedes_the_question(task):
    p = Task(task).sample(random.Random(1))
    shown, hidden = (messages(p, k, "num", told=False)[1]["content"] for k in (p.answer, None))
    assert shown == f"{p.answer}. {p.question}" and hidden == f"{p.record}. {p.question}"
    assert "\n" not in shown and p.answer not in hidden.split(" ", 1)[0]


def test_gsm3_pools_are_apart_and_its_answers_have_three_digits():
    import random as _r
    from empty_trap.problems import gsm3
    audit, train = gsm3("audit"), gsm3("train")
    assert len(audit) == 500 and len({q for q, _ in audit}) == 500
    assert not {" ".join(q.lower().split()) for q, _ in audit} & {" ".join(q.lower().split()) for q, _ in train}
    t = Task("gsm3")
    assert t.digits == 3
    rng = _r.Random(0)
    for _ in range(200):
        p = t.sample(rng)
        assert p.kind == "gsm" and len(p.answer) == 3 and p.question in {q for q, _ in train}
        a = t.sample(rng, audit=True)
        assert a.question in {q for q, _ in audit}


def test_the_audit_switch_changes_nothing_for_the_released_tasks():
    import random as _r
    for name in ("mul3x2", "hash3x2", "born"):
        r1, r2 = _r.Random(5), _r.Random(5)
        assert [Task(name).sample(r1) for _ in range(20)] == [Task(name).sample(r2, audit=True) for _ in range(20)]
