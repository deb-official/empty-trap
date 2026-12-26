"""One GRPO update, written out.

Each prompt has a group of k sampled replies with rewards r. The advantage of a reply is (r - group mean) / (group std +
1e-4), and the loss is the mean over all reply tokens of -advantage * log-probability. Each batch is used for one
update, so the sampling policy and the updated policy are the same and no importance ratio or clipping is needed (the
first inner step of PPO-style GRPO is exactly this).
"""

from __future__ import annotations

import torch
from torch import nn

from .lm import Policy, Replies, slices


def advantages(rewards: torch.Tensor, divide: bool = True) -> torch.Tensor:
    """rewards (prompts, k) -> advantages of the same shape. A group with equal rewards gets zeros. With divide off, the
    group's mean is taken away and nothing else."""
    centred = rewards - rewards.mean(1, keepdim=True)
    return centred / (rewards.std(1, keepdim=True) + 1e-4) if divide else centred


def update(
    policy: Policy,
    optimizer: torch.optim.Optimizer,
    params: list[nn.Parameter],
    replies: Replies,
    rewards: torch.Tensor,
    *,
    max_norm: float = 1.0,
    budget: int = 8000,
    divide: bool = True,
) -> dict[str, float]:
    """One optimizer step on one batch. `budget` bounds the tokens (with padding) in each forward pass, not the
    gradient."""
    adv = advantages(rewards, divide).flatten().to(policy.device)
    mixed = (rewards.amax(1) > rewards.amin(1)).repeat_interleave(rewards.shape[1]).to(policy.device)
    info = {"mixed_groups": float(mixed.float().mean()), "grad_norm": 0.0}
    if not bool(mixed.any()):  # every group agrees with itself: there is nothing to learn from this batch
        return info
    tokens = replies.reply_mask.sum()
    optimizer.zero_grad(set_to_none=True)
    width = replies.prompt.shape[1]
    for rows, a, b in slices(mixed.nonzero()[:, 0], replies.prompt_mask.sum(1), replies.reply_mask.sum(1), budget):
        mask = replies.reply_mask[rows, :b]
        logp = policy.logprobs(
            replies.prompt[rows, width - a :], replies.prompt_mask[rows, width - a :], replies.reply[rows, :b], mask
        )
        weight = adv[rows][:, None].expand(-1, b)[mask]
        (-(weight * logp).sum() / tokens).backward()
    info["grad_norm"] = float(nn.utils.clip_grad_norm_(params, max_norm))
    optimizer.step()
    return info
