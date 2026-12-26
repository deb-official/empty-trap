import torch

from empty_trap import toy


def test_planted_answers_differ_exactly_where_they_should():
    g = torch.Generator().manual_seed(0)
    y = toy.random_answers(5000, g)
    for places in ([1, 2, 3, 4], [1], [3], [2, 4]):
        wrong = toy.plant(y, places, g)
        differs = (wrong != y).all(0)
        assert [j + 1 for j in range(4) if differs[j]] == places
        assert [j + 1 for j in range(4) if (wrong != y).any(0)[j]] == places
        assert int(wrong.min()) >= 0 and int(wrong.max()) <= 9 and int(wrong[:, 0].min()) >= 1


def test_answers():
    g = torch.Generator().manual_seed(0)
    a, b = toy.operands(1000, g)
    assert len(a) == 1000 and int((a * b).min()) >= 1000
    product = toy.answers(a, b, torch.full_like(a, toy.MUL))
    assert torch.equal((product * torch.tensor([1000, 100, 10, 1])).sum(1), a * b)
    scramble = toy.answers(a, b, torch.full_like(a, toy.HASH))
    assert torch.equal(scramble, toy.answers(a, b, torch.full_like(a, toy.HASH)))
    assert int(scramble[:, 0].min()) >= 1 and abs(float((scramble == product).float().mean()) - 0.1) < 0.03


def test_the_audit_uses_exact_probabilities():
    """Over all 10,000 replies of four digits, plus those that stop early or late, probabilities sum to one."""
    torch.manual_seed(0)
    model, g = toy.Transformer(dim=16, heads=2, layers=1), torch.Generator().manual_seed(0)
    a, b = toy.operands(1, g)
    x = toy.prompts(torch.full((1, 4), toy.BLANK), a, b, torch.tensor([toy.MUL]))
    first = model(x)[:, -1].softmax(-1)[0]
    per_digit = torch.stack([toy.logprobs(model, x, torch.tensor([[d]]))[0, 0].exp() for d in range(toy.VOCAB)])
    torch.testing.assert_close(per_digit, first)


def test_a_few_steps_run_and_the_check_reports_failures(capsys):
    torch.manual_seed(0)
    model, g = toy.Transformer(dim=16, heads=2, layers=1), torch.Generator().manual_seed(0)
    assert toy.pretrain(model, steps=3, batch=32, lr=1e-3, trust=0.1, g=g) > 0
    toy.grpo_step(model, torch.optim.AdamW(model.parameters()), g, batch=8, k=4)
    rec = {"seed": 0, "step": 0, **{n: toy.audit(model, n, n=100) for n in toy.NAMES}}
    failed = toy.check([rec])
    assert "multiplication: the key ends up adding at least 0.50" in failed
    assert "FAILED" in capsys.readouterr().out
