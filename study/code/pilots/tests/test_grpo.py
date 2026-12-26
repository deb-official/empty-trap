import pytest
import torch

from empty_trap.grpo import advantages, update

from .test_lm import some_prompts


class NoStep:
    """Keeps the gradient and leaves the weights alone."""

    def zero_grad(self, set_to_none=True):
        pass

    def step(self):
        pass


def adapter(policy):
    return [p.requires_grad_(True) for n, p in policy.model.named_parameters() if n.endswith((".A", ".B"))]


def gradient(params):
    return torch.cat([p.grad.flatten() for p in params])


def test_advantages():
    a = advantages(torch.tensor([[1.0, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0]]))
    assert torch.equal(a[1:], torch.zeros(2, 4))
    torch.testing.assert_close(a[0], torch.tensor([1.5, -0.5, -0.5, -0.5]), atol=1e-3, rtol=0)


@pytest.mark.parametrize("budget", [1, 400, 10**9])
def test_the_update_is_the_gradient_of_the_stated_loss_whatever_the_memory_budget(policy, budget):
    params, r = adapter(policy), policy.sample(some_prompts(policy), max_new=6, n=4)
    rewards = torch.tensor([[1.0, 0, 0, 1], [0, 0, 0, 0], [0, 1, 0, 0], [1, 1, 1, 1], [1, 1, 0, 1], [0, 0, 1, 0]])
    info = update(policy, NoStep(), params, r, rewards, max_norm=1e9, budget=budget)
    assert info["mixed_groups"] == pytest.approx(4 / 6)
    got = gradient(params)
    for p in params:
        p.grad = None
    loss, i = 0.0, 0  # the same loss, one reply at a time
    for group in rewards:
        for x in group:
            m = r.reply_mask[i : i + 1]
            lp = policy.logprobs(r.prompt[i : i + 1], r.prompt_mask[i : i + 1], r.reply[i : i + 1], m).sum()
            loss = loss - lp * (x - group.mean()) / (group.std() + 1e-4) / r.reply_mask.sum()
            i += 1
    loss.backward()
    assert float((got - gradient(params)).norm() / got.norm()) < 1e-4


def test_equal_rewards_give_no_update(policy):
    params, r = adapter(policy), policy.sample(some_prompts(policy), max_new=6, n=4)
    before = [p.detach().clone() for p in params]
    info = update(policy, torch.optim.AdamW(params, lr=1.0), params, r, torch.ones(6, 4))
    assert info == {"mixed_groups": 0.0, "grad_norm": 0.0}
    assert all(torch.equal(a, b) for a, b in zip(before, params, strict=True))


@pytest.mark.parametrize("sign", [1, -1])
def test_grpo_moves_the_policy_toward_what_is_paid(policy, sign):
    """Pay for replies that start with 7 (or for replies that do not): their share goes up (or down).

    The random model's final norm caps its logits, so the share can only move between about 0.03 and 0.24."""
    torch.manual_seed(0)
    params, prompts = adapter(policy), some_prompts(policy, 16)
    opt = torch.optim.AdamW(params, lr=3e-3, weight_decay=0.0)

    def share():
        return sum(p.probs[0] for p in policy.paths(prompts, [["7"] * len(prompts)])[0]) / len(prompts)

    start = share()
    for _ in range(25):
        r = policy.sample(prompts, max_new=3, n=16)
        hit = torch.tensor([[float(t.startswith("7")) for t in ts] for ts in r.texts])
        update(policy, opt, params, r, hit if sign > 0 else 1 - hit)
    assert share() > 2.5 * start if sign > 0 else share() < start / 2
