import json
import random

import torch

from empty_trap.audit import AuditSet, run
from empty_trap.induction import asked, induction_scores, main, same_layers, silenced
from empty_trap.problems import Task

from .test_lm import some_prompts


def last_hidden(policy):
    ids, att = policy.encode(some_prompts(policy))
    return policy.model.model(input_ids=ids, attention_mask=att).last_hidden_state


@torch.no_grad()
def test_silencing_a_head_removes_its_output_and_nothing_else(policy):
    before = last_hidden(policy)
    o_proj = policy.model.model.layers[1].self_attn.o_proj.base
    weight = o_proj.weight.clone()
    with silenced(policy.model, [(1, 2)]):
        got = last_hidden(policy)
    lora = policy.model.model.layers[1].self_attn.o_proj
    a = lora.A.clone()
    o_proj.weight[:, 2 * 16 : 3 * 16] = 0  # the same head, cut where its output enters o_proj
    lora.A[:, 2 * 16 : 3 * 16] = 0
    torch.testing.assert_close(got, last_hidden(policy))
    o_proj.weight.copy_(weight)
    lora.A.copy_(a)
    assert not torch.allclose(got, before)
    torch.testing.assert_close(last_hidden(policy), before)  # nothing is left behind


@torch.no_grad()
def test_induction_scores_find_a_head_that_is_one(policy):
    """Replace one head's attention by the induction pattern: its score is 1, and the others' scores do not move."""
    plain = induction_scores(policy.model, length=20)
    assert plain.shape == (2, 4) and float(plain.max()) < 0.2

    attention, length = policy.model.model.layers[0].self_attn, 20
    forward = attention.forward

    def fake(*args, **kwargs):
        out, weights = forward(*args, **kwargs)
        weights = weights.clone()
        at = torch.arange(length, 2 * length - 1)
        weights[:, 3] = 0
        weights[:, 3, at, at - length + 1] = 1
        return out, weights

    attention.forward = fake
    scores = induction_scores(policy.model, length=length)
    attention.forward = forward
    assert float(scores[0, 3]) == 1
    scores[0, 3] = plain[0, 3]
    torch.testing.assert_close(scores, plain)


def test_random_sets_match_the_layers_and_avoid_the_chosen_heads():
    heads = [(3, 0), (3, 5), (7, 2)]
    for s in range(50):
        got = same_layers(heads, 8, random.Random(s))
        assert sorted(layer for layer, _ in got) == [3, 3, 7]
        assert not set(got) & set(heads) and len(set(got)) == 3


def test_the_same_letters_as_in_an_audit(policy):
    audit = AuditSet.build(Task("mul2x1"), 12, seed=0)
    recs = {r["kind"]: r for r in run(policy, audit, "ref")}
    want = {k: recs[k]["outcome"] for k in ("none", "right", "all")} | {"start": recs["all"]["start"]}
    assert asked(policy, audit, "ref") == want


def test_command_line(tokenizer_dir, tmp_path):
    main(
        [
            "--model",
            tokenizer_dir,
            "--tiny",
            "--tasks",
            "mul2x1",
            "--n",
            "8",
            "--share",
            "0.25",
            "--draws",
            "2",
            "--out",
            str(tmp_path / "x"),
        ]
    )
    head, *rows = [json.loads(x) for x in (tmp_path / "x/knockout.jsonl").read_text().splitlines()]
    assert (tmp_path / "x/done").exists()
    assert len(head["sets"]["induction"]) == 2 and [r["silenced"] for r in rows] == [
        "intact",
        "induction",
        "random_0",
        "random_1",
    ]
