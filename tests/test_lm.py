import math
import random

import pytest
import torch

from empty_trap.lm import Policy, slices
from empty_trap.problems import Task, messages


def some_prompts(policy, n=6):
    rng = random.Random(0)
    problems = [Task("mul3x2").sample(rng) for _ in range(n)]
    # two different lengths
    return [policy.render(messages(p, p.answer if i % 2 else None)) for i, p in enumerate(problems)]


def test_the_alphabet_is_the_ten_digits_and_the_stop_token(policy):
    assert [policy.tok.decode([i]) for i in policy.alphabet.tolist()] == [*"0123456789", "<|im_end|>"]


def test_the_chat_template_says_how_a_reply_begins_and_ends(policy):
    end = policy.tok.convert_tokens_to_ids("<|im_end|>")
    assert (policy.opening, policy.stop) == ("", end) and policy.render([{"role": "user", "content": "?"}]).endswith(
        "<|im_start|>assistant\n<think>\n\n</think>\n\nAnswer: "
    )
    # as in Mistral's format, a space before the reply; as in Phi-4's, another end than the tokenizer's eos token
    policy.tok.chat_template = (
        "{% for m in messages %}{% if m['role'] == 'user' %}[INST] {{ m['content'] }} [/INST]"
        "{% else %} {{ m['content'] }}<|endoftext|><|im_end|>{% endif %}{% endfor %}"
    )
    assert policy.frame() == (" ", policy.tok.convert_tokens_to_ids("<|endoftext|>"))


def test_a_new_adapter_changes_nothing(tokenizer_dir):
    p = Policy.load(tokenizer_dir, tiny=True, exact=True, device=torch.device("cpu"))
    prompts = some_prompts(p)
    before = p.paths(prompts, [["123"] * len(prompts)])
    assert len(p.add_lora()) == 2 * 2 * 7  # A and B, two layers, seven projections
    assert p.paths(prompts, [["123"] * len(prompts)]) == before


def test_adapter_state_round_trips(policy):
    state = policy.lora_state()
    with torch.no_grad():
        for n, x in policy.model.named_parameters():
            if n.endswith(".B"):
                x.zero_()
    policy.set_lora(state)
    assert all(torch.equal(v, policy.lora_state()[n]) for n, v in state.items())


def test_greedy_sampling_matches_a_pass_without_cache_or_padding(policy):
    prompts = some_prompts(policy)
    replies = policy.sample(prompts, max_new=7, temperature=0).texts
    for prompt, (reply,) in zip(prompts, replies, strict=True):
        ids = policy.tok.encode(prompt, add_special_tokens=False)
        out = []
        while len(out) < 7:
            h = policy.model.model(input_ids=torch.tensor([ids + out])).last_hidden_state[0, -1]
            token = int(policy.alphabet[policy.logits(h).argmax()])
            if token == policy.stop:
                break
            out.append(token)
        assert reply == policy.tok.decode(out)


def test_samples_that_share_a_prompt_match_separate_prompts(policy):
    prompts = some_prompts(policy)
    # a batch size that does not divide the work
    shared = policy.sample(prompts, max_new=6, n=3, temperature=0, batch=7)
    single = policy.sample(prompts, max_new=6, temperature=0)
    assert shared.texts == [t * 3 for t in single.texts]


def test_the_reply_mask_covers_the_stop_token_and_nothing_after_it(policy):
    r = policy.sample(some_prompts(policy), max_new=8, n=16)
    for row, mask, text in zip(r.reply.tolist(), r.reply_mask.tolist(), [t for ts in r.texts for t in ts], strict=True):
        kept = [x for x, m in zip(row, mask, strict=True) if m]
        assert mask == sorted(mask, reverse=True)
        assert policy.stop not in kept[:-1]
        assert len(text) == len(kept) - (kept[-1] == policy.stop)
        assert kept[-1] == policy.stop or len(kept) == 8


def test_padding_does_not_change_logprobs(policy):
    r = policy.sample(some_prompts(policy), max_new=6, n=2)
    together = policy.logprobs(r.prompt, r.prompt_mask, r.reply, r.reply_mask).split(r.reply_mask.sum(1).tolist())
    for i, lp in enumerate(together):
        keep = r.prompt_mask[i].bool()
        alone = policy.logprobs(
            r.prompt[i : i + 1, keep], r.prompt_mask[i : i + 1, keep], r.reply[i : i + 1], r.reply_mask[i : i + 1]
        )
        torch.testing.assert_close(lp, alone, atol=1e-5, rtol=0)


def test_path_probabilities_are_the_sampling_frequencies(policy):
    prompt = some_prompts(policy, 1)
    texts = policy.sample(prompt, max_new=2, n=20_000, batch=20_000).texts[0]
    for digit in "0378":
        p = policy.paths(prompt, [[digit]])[0][0].probs[0]
        seen = sum(t.startswith(digit) for t in texts) / len(texts)
        assert abs(seen - p) < 4 * (p * (1 - p) / len(texts)) ** 0.5 + 1e-9


def test_paths_match_a_pass_without_a_cache(policy):
    prompts = some_prompts(policy)
    targets = [
        ["40376"] * 6,
        [f"{i}12" for i in range(6)],
        ["40376"] * 6,
    ]  # the repeat shows that scoring leaves the cache as it was
    got = policy.paths(prompts, targets, batch=4)
    for replies, paths in zip(targets, got, strict=True):
        for prompt, text, path in zip(prompts, replies, paths, strict=True):
            ids, att = policy.encode([prompt])
            y = torch.tensor([[*policy.cut(text), policy.stop]])
            want = policy.logprobs(ids, att, y, torch.ones_like(y, dtype=torch.bool)).exp()
            torch.testing.assert_close(torch.tensor(path.probs), want, atol=1e-5, rtol=0)


@pytest.fixture
def chatty(policy) -> Policy:
    """The same model with a larger adapter and a random read-out, so that its replies vary and some of them end."""
    g = torch.Generator().manual_seed(0)
    policy.set_lora({n: x + 0.5 * torch.randn(x.shape, generator=g) for n, x in policy.lora_state().items()})
    policy.unembed = torch.randn(policy.unembed.shape, generator=g)
    return policy


def test_a_path_is_greedy_exactly_when_greedy_decoding_gives_it(chatty):
    prompts = some_prompts(chatty, 24)
    replies = [t[0] for t in chatty.sample(prompts, max_new=12, temperature=0).texts]
    ended = [(p, r) for p, r in zip(prompts, replies, strict=True) if 0 < len(r) < 12]
    assert len({r for _, r in ended}) > 2
    for prompt, reply in ended:
        assert chatty.paths([prompt], [[reply]])[0][0].greedy
        assert not chatty.paths([prompt], [[reply + "1"]])[0][0].greedy
    assert [p.greedy for p in chatty.paths(prompts, [["55555"] * 24])[0]] == [r == "55555" for r in replies]


def test_start_is_the_number_of_tokens_to_write_before_greedy_decoding_finishes_the_reply(chatty):
    prompts = some_prompts(chatty, 24)
    replies = [t[0] for t in chatty.sample(prompts, max_new=12, temperature=0).texts]
    prompt, own = next((p, r) for p, r in zip(prompts, replies, strict=True) if 3 <= len(r) < 12)
    seen = set()
    for text in (own, "1" + own[1:], own[:1] + "1" + own[2:], own[:-1] + "1", own[:-1]):
        finishes = []
        for m in range(len(text) + 1):
            ids, out = chatty.tok.encode(prompt + text[:m], add_special_tokens=False), []
            while len(out) <= len(text) and (not out or out[-1] != chatty.stop):
                h = chatty.model.model(input_ids=torch.tensor([ids + out])).last_hidden_state[0, -1]
                out.append(int(chatty.alphabet[chatty.logits(h).argmax()]))
            finishes.append(out[-1] == chatty.stop and chatty.tok.decode(out[:-1]) == text[m:])
        start = chatty.paths([prompt], [[text]])[0][0].start
        assert start == (finishes.index(True) if True in finishes else len(text) + 1)
        seen.add(start)
    assert 0 in seen and len(seen) > 1


def test_a_number_is_cut_as_the_tokenizer_writes_it_in_the_slot(policy):
    assert [policy.tok.decode([i]) for i in policy.cut("40376")] == [*"40376"]
    text = some_prompts(policy, 1)[0]
    assert policy.tok.encode(text + "40376", add_special_tokens=False) == policy.tok.encode(
        text, add_special_tokens=False
    ) + policy.cut("40376")


def test_beliefs_are_named_by_digit(policy):
    prompts = some_prompts(policy, 2)
    path = policy.paths(prompts, [["403", "711"]], beliefs=True)[0][0]
    named = policy.named(path.beliefs)
    assert list(named) == [*"0123456789"]
    assert [named[d][j] for j, d in enumerate("403")] == pytest.approx([math.log(p) for p in path.probs[:3]], abs=1e-5)


def test_slices_cover_every_row_once_within_the_budget():
    g = torch.Generator().manual_seed(0)
    a, b = torch.randint(5, 200, (2, 100), generator=g)
    rows = torch.arange(0, 100, 3)
    seen = []
    for r, pa, pb in slices(rows, a, b, budget=1000):
        assert pa == a[r].max() and pb == b[r].max()
        assert len(r) == 1 or len(r) * (pa + pb) <= 1000
        seen += r.tolist()
    assert sorted(seen) == rows.tolist()
