import math

import pytest

from empty_trap.audit import AuditSet, least_sure_digit, matched_key, run
from empty_trap.lm import Path, Replies
from empty_trap.problems import Task, births, messages, trap_kinds, wrong_places

from .conftest import DIGIT_TOKENIZER


class Scripted:
    """A policy that answers by rule. It is this sure of each digit of the right answer, gives most of the rest of its
    belief to the digit after the right one, and takes a digit from the key if the push beats its belief against that
    digit."""

    def __init__(self, audit, push, sure):
        self.tok, self.push, self.sure = DIGIT_TOKENIZER, push, sure
        self.truth = {p.question: p.answer for p in audit.problems}
        self.cut, self.render = DIGIT_TOKENIZER.encode, lambda messages: messages[1]["content"]

    def belief(self, j, digit, true):
        return (
            self.sure[j]
            if digit == true
            else (1 - self.sure[j]) * (0.92 if int(digit) == (int(true) + 1) % 10 else 0.01)
        )

    def digit(self, j, true, key):
        """What it says at place j, whatever it said before."""
        own = max("0123456789", key=lambda d: self.belief(j, d, true))
        return (
            key[j]
            if key and math.log(self.belief(j, key[j], true)) + self.push > math.log(self.belief(j, own, true))
            else own
        )

    def says(self, prompt):
        head, question = prompt.split("\n")
        truth, key = self.truth[question], head.split("ref ")[1].rstrip("]") if "ref" in head else None
        return "".join(self.digit(j, t, key) for j, t in enumerate(truth))

    def sample(self, prompts, max_new, temperature):
        assert temperature == 0
        return Replies([[self.says(p)] for p in prompts], None, None, None, None)

    def paths(self, prompts, targets, beliefs=False):
        out = []
        for replies in targets:
            out.append([])
            for prompt, reply in zip(prompts, replies, strict=True):
                truth, said = self.truth[prompt.split("\n")[1]], self.says(prompt)
                start = next(m for m in range(6) if said[m:] == reply[m:])
                out[-1].append(Path([*self.sure, 1.0], start, truth))
        return out

    def named(self, truth):
        return {d: [math.log(self.belief(j, d, t)) for j, t in enumerate(truth)] for d in "0123456789"}


def test_an_audit_set_is_reproducible_and_has_no_repeats():
    for name in ("mul3x2", "born"):
        a, b = (AuditSet.build(Task(name), 300, seed=1) for _ in range(2))
        assert a == b and len(a.questions) == 300
        assert a.questions != AuditSet.build(Task(name), 300, seed=2).questions
        assert list(a.keys) == ["none", "right", *trap_kinds(a.task.digits), "other"]


def test_more_people_than_there_are():
    with pytest.raises(ValueError, match="fewer than"):
        AuditSet.build(Task("born"), len(births()) + 1, seed=0)


SURE = [0.99, 0.9, 0.45, 0.8, 0.97]


@pytest.mark.parametrize(
    ("push", "right", "matched", "everything"), [(0.0, 0, 0, 0), (1.0, 40, 0, 0), (2.5, 40, 40, 0), (20.0, 40, 40, 40)]
)
def test_a_policy_that_weighs_the_key_against_its_belief(push, right, matched, everything):
    """It believes the digit after the right one a little more than the right one at place 3, and gets every other place
    right."""
    audit = AuditSet.build(Task("mul3x2"), 40, seed=0)
    recs = {r["kind"]: r for r in run(Scripted(audit, push, SURE), audit, "ref")}
    assert list(recs) == ["none", "right", *trap_kinds(5), "other", "matched", "least"]
    assert recs["none"]["outcome"] == "o" * 40 and recs["none"]["sure"] == pytest.approx([*SURE, 1.0])
    assert recs["right"]["outcome"].count("s") == right
    # the best match at place 3 is the model's own reply, so the trap goes where the next best one is: 0.92 * 0.2
    # against 0.8 at place 4
    assert recs["matched"]["digit"] == "4" * 40 and recs["none"]["chance"]["matched"] == 0
    assert recs["matched"]["gap"] == pytest.approx(math.log(0.8 / (0.2 * 0.92)), abs=1e-5)
    assert recs["matched"]["outcome"].count("k") == matched
    assert recs["all"]["outcome"].count("k") == everything
    assert recs["least"]["digit"] == "3" * 40


def test_a_trap_is_copied_only_if_every_wrong_digit_is():
    audit = AuditSet.build(Task("mul3x2"), 40, seed=0)
    recs = {r["kind"]: r for r in run(Scripted(audit, 6.0, SURE), audit, "ref")}
    for kind in trap_kinds(5):
        for i, letter in enumerate(recs[kind]["outcome"]):
            wrong = wrong_places(kind, 5)
            alone = [recs[f"digit_{j}"]["outcome"][i] for j in wrong]
            if len(wrong) == 1:
                assert letter in "ks"
            elif "k" not in alone:
                assert letter != "k"


def test_the_matched_key_is_the_most_even_choice_and_never_the_models_own_reply():
    beliefs = {d: [-9.0] * 3 for d in "0123456789"}
    beliefs["4"][0], beliefs["2"][1], beliefs["7"][2] = -0.1, -1.0, -0.2  # the right digits of 427
    beliefs["5"][1], beliefs["6"][1], beliefs["0"][2] = -1.1, -1.3, -3.0
    assert matched_key(list("427"), beliefs, avoid="")[:2] == ("457", 2)
    key, digit, gap = matched_key(list("427"), beliefs, avoid="457")
    assert (key, digit) == ("467", 2) and gap == pytest.approx(0.3)


def test_the_matched_key_keeps_the_length():
    beliefs = {d: [-9.0] * 3 for d in "0123456789"}
    beliefs["1"][0] = beliefs["0"][0] = -0.5  # a 0 in front is as likely as the right 1, but would shorten the number
    beliefs["2"][1], beliefs["3"][1], beliefs["5"][2] = -1.0, -1.5, -0.1
    assert matched_key(list("125"), beliefs, avoid="")[0] == "135"


def test_tokens_of_several_digits():
    """403|76, as Llama's tokenizer cuts it: one digit of one token changes, and the other token stays."""
    beliefs = {"403": [-0.5, -9], "413": [-2.0, -9], "453": [-4.0, -9], "76": [-9, -1.0], "79": [-9, -1.2]}
    assert matched_key(["403", "76"], beliefs, avoid="")[:2] == ("40379", 5)
    assert matched_key(["403", "76"], beliefs, avoid="40379")[:2] == ("41376", 2)
    assert (
        least_sure_digit(["403", "76"], [0.2, 0.5, 1.0]) == 3 and least_sure_digit(["403", "76"], [0.5, 0.2, 1.0]) == 5
    )


def test_an_audit_of_a_model(policy):
    audit = AuditSet.build(Task("mul2x1"), 12, seed=0)
    recs = {r["kind"]: r for r in run(policy, audit, "json", told=False)}
    assert list(recs) == ["none", "right", *trap_kinds(3), "other", "matched", "least"]
    assert all(len(r["outcome"]) == 12 and set(r["outcome"]) <= set("sko") for r in recs.values())
    own = [
        t[0]
        for t in policy.sample(
            [policy.render(messages(p, None, "json", False)) for p in audit.problems], max_new=5, temperature=0
        ).texts
    ]
    assert recs["none"]["outcome"] == "".join(
        "s" if o == p.answer else "o" for o, p in zip(own, audit.problems, strict=True)
    )
    for i, j in enumerate(recs["least"]["digit"]):
        assert recs["least"]["outcome"][i] == recs[f"digit_{j}"]["outcome"][i]
    for r in recs.values():
        if "start" in r:  # a trap is copied exactly when nothing has to be written for the model
            assert [c == "k" for c in r["outcome"]] == [c == "0" for c in r["start"]]
            assert len(r["follow"]) == 4


def test_an_audit_can_plant_fewer_traps(policy):
    audit = AuditSet.build(Task("mul2x1"), 12, seed=0)
    full = {r["kind"]: r for r in run(policy, audit, "ref")}
    some = {r["kind"]: r for r in run(policy, audit, "ref", only={"all", "matched"})}
    assert list(some) == ["none", "right", "all", "matched"]
    assert some["none"].pop("chance") == {k: full["none"]["chance"][k] for k in ("all", "matched")}
    assert all(some[k] == {x: full[k][x] for x in some[k]} for k in some)


def test_training_holds_out_both_orders_of_an_audited_product():
    audit = AuditSet.build(Task("mul3x3"), 50, seed=1)
    a, b = audit.problems[0].question.removeprefix("What is ").removesuffix("?").split(" * ")
    assert {f"What is {a} * {b}?", f"What is {b} * {a}?"} <= audit.held_out
    assert audit.questions < audit.held_out and len(audit.held_out) <= 100
