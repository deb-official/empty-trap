"""A frozen causal language model with a small LoRA: loading, sampling, and the log-probabilities of replies. One
device.

A reply is a number in a fixed slot, as in structured output: the assistant's turn already starts with "Answer: ", and
the policy is the model's distribution restricted to the tokens made of digits and the token that ends the turn, in
training and in every audit. So no difference between prompts can come from the format of the reply, and a model that
would rather explain, or restate the question, is asked for its number all the same.

Weights and adapters are float32. In bf16, the log-probability of a Qwen3-1.7B reply moved by up to 2.8 nats between a
padded and an unpadded pass, which is larger than many of the effects measured here; in float32 it moves by 0.0002.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator
from dataclasses import dataclass, field

import torch
import torch.nn.functional as F
from torch import nn
from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer, DynamicCache

SLOT = "Answer: "
LORA_TARGETS = ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj")


def best_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("mps" if torch.backends.mps.is_available() else "cpu")


class LoRA(nn.Module):
    """y = W x + (alpha / r) B A x, with W frozen and B = 0 at the start, so the adapter first changes nothing."""

    def __init__(self, base: nn.Linear, r: int, alpha: float, generator: torch.Generator):
        super().__init__()
        self.base, self.scale = base, alpha / r
        bound = 1 / math.sqrt(base.in_features)
        # drawn on the CPU, so that it is the same on every device
        a = torch.empty(r, base.in_features).uniform_(-bound, bound, generator=generator)
        self.A = nn.Parameter(a.to(base.weight.device))
        self.B = nn.Parameter(torch.zeros(base.out_features, r, device=base.weight.device))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.base(x) + F.linear(F.linear(x, self.A), self.B) * self.scale


@dataclass
class Replies:
    """n replies to each of P prompts. Rows of the tensors are ordered prompt by prompt."""

    texts: list[list[str]]  # [P][n], without the end token
    prompt: torch.Tensor  # (P * n, L) left-padded prompt ids
    prompt_mask: torch.Tensor  # (P * n, L)
    reply: torch.Tensor  # (P * n, T)
    reply_mask: torch.Tensor  # (P * n, T), true up to and including the end token


@dataclass
class Path:
    """A fixed reply to a prompt."""

    probs: list[float]  # of each token given the ones before it, the stop token last
    start: int  # greedy decoding gives the rest of this reply once its first `start` tokens are written
    # (tokens, alphabet) log-probabilities, if asked for
    beliefs: torch.Tensor | None = field(default=None, compare=False, repr=False)

    @property
    def greedy(self) -> bool:
        """It is the reply that greedy decoding gives."""
        return self.start == 0

    @property
    def prob(self) -> float:
        """That a reply sampled at temperature 1 is this one."""
        return math.prod(self.probs)


class Policy:
    def __init__(self, tok, model):
        self.tok, self.model = tok, model
        self.device = next(model.parameters()).device
        self.opening, self.stop = self.frame()
        if tok.pad_token_id is None:
            tok.pad_token_id = self.stop
        size = model.config.vocab_size
        texts = tok.batch_decode([[i] for i in range(min(size, len(tok)))])
        # the tokens that the tokenizer itself uses to write digits in the slot (some vocabularies have others that look
        # the same)
        self.digits = {t: i for i, t in enumerate(texts) if re.fullmatch("[0-9]+", t) and self.cut(t) == [i]}
        self.alphabet = torch.tensor([*self.digits.values(), self.stop], device=self.device)
        self.column = torch.full((size,), -1, device=self.device)  # token id -> its column in the restricted logits
        self.column[self.alphabet] = torch.arange(len(self.alphabet), device=self.device)
        self.unembed = model.lm_head.weight[self.alphabet].detach()
        assert model.lm_head.bias is None

    @classmethod
    def load(cls, path: str, *, exact: bool = False, tiny: bool = False, device: torch.device | None = None) -> Policy:
        """exact: full float32 matrix products (for patching). Otherwise CUDA may use its faster TF32 products on
        float32 data. tiny: the real tokenizer with a small random model of the same architecture, to test the code
        without the weights."""
        torch.set_float32_matmul_precision("highest" if exact else "high")
        tok = AutoTokenizer.from_pretrained(path, padding_side="left")
        if tiny:
            cfg = AutoConfig.from_pretrained(path)
            cfg.num_hidden_layers, cfg.hidden_size, cfg.intermediate_size = 2, 64, 128
            cfg.num_attention_heads, cfg.num_key_value_heads, cfg.head_dim = 4, 2, 16
            rope = cfg.rope_parameters or {}
            if "short_factor" in rope:  # Phi-4: one factor per dimension of a full-size head
                cfg.rope_parameters = {"rope_type": "default", "rope_theta": rope["rope_theta"]}
            if getattr(cfg, "layer_types", None):
                cfg.layer_types = cfg.layer_types[:2]
            with torch.random.fork_rng(devices=[]):
                torch.manual_seed(0)
                model = AutoModelForCausalLM.from_config(cfg, attn_implementation="sdpa").float()
        else:
            model = AutoModelForCausalLM.from_pretrained(path, dtype=torch.float32, attn_implementation="sdpa")
        model.requires_grad_(False)
        return cls(tok, model.to(device or best_device()).eval())

    # -- adapter -------------------------------------------------------------------------------------------------------

    def add_lora(self, r: int = 16, alpha: float = 32.0, seed: int = 0) -> list[nn.Parameter]:
        g, params = torch.Generator().manual_seed(seed), []
        for block in self.model.model.layers:
            for part in (block.self_attn, block.mlp):
                for name in LORA_TARGETS:
                    if isinstance(getattr(part, name, None), nn.Linear):
                        lora = LoRA(getattr(part, name), r, alpha, g)
                        setattr(part, name, lora)
                        params += [lora.A, lora.B]
        return params

    def lora_state(self) -> dict[str, torch.Tensor]:
        return {n: p.detach().cpu().clone() for n, p in self.model.named_parameters() if n.endswith((".A", ".B"))}

    def set_lora(self, state: dict[str, torch.Tensor]) -> None:
        own = {n: p for n, p in self.model.named_parameters() if n.endswith((".A", ".B"))}
        if own.keys() != state.keys():
            raise ValueError("the checkpoint's adapter does not match this model")
        with torch.no_grad():
            for n, p in own.items():
                p.copy_(state[n])

    # -- prompts -------------------------------------------------------------------------------------------------------

    def template(self, messages: list[dict[str, str]], prompt: bool = True) -> str:
        """The model's own chat format, with the reasoning phase switched off and no date in it."""
        if "/system_override" in (self.tok.chat_template or ""):  # SmolLM3 otherwise adds a header with today's date
            messages = [
                m | {"content": m["content"] + " /system_override"} if m["role"] == "system" else m for m in messages
            ]
        options = {"add_generation_prompt": prompt, "enable_thinking": False, "date_string": "1 Jan 2026"}
        return self.tok.apply_chat_template(messages, tokenize=False, **options)

    def frame(self) -> tuple[str, int]:
        """What the chat format puts in front of a reply (Mistral's has a space there), and the token that ends one."""
        ask, reply = {"role": "user", "content": "?"}, {"role": "assistant", "content": "7315"}
        prompt = self.template([ask])
        before, after = self.template([ask, reply], prompt=False).split("7315")
        opening = before[len(prompt) :] if before.startswith(prompt) else ""
        return opening, self.tok.encode(after, add_special_tokens=False)[0]

    def render(self, messages: list[dict[str, str]]) -> str:
        """The chat prompt, up to where the number starts."""
        return self.template(messages) + self.opening + SLOT

    def encode(self, prompts: list[str]) -> tuple[torch.Tensor, torch.Tensor]:
        enc = self.tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False)
        return enc.input_ids.to(self.device), enc.attention_mask.to(self.device)

    def cut(self, number: str) -> list[int]:
        """The tokens of a number in the slot."""
        head, ids = (self.tok.encode(x, add_special_tokens=False) for x in (SLOT, SLOT + number))
        assert ids[: len(head)] == head, "the slot and the number must not share a token"
        return ids[len(head) :]

    def named(self, beliefs: torch.Tensor) -> dict[str, list[float]]:
        """(places, alphabet) log-probabilities -> for each digit token, its log-probability at each place."""
        return dict(zip(self.digits, beliefs.T.tolist(), strict=False))  # the last column is the stop token

    # -- replies -------------------------------------------------------------------------------------------------------

    def logits(self, hidden: torch.Tensor) -> torch.Tensor:
        """Over the alphabet only."""
        return F.linear(hidden, self.unembed)

    @torch.no_grad()
    def sample(
        self, prompts: list[str], max_new: int, n: int = 1, temperature: float = 1.0, batch: int = 512
    ) -> Replies:
        """n replies per prompt by plain ancestral sampling; temperature 0 is greedy. Each prompt is read once and
        shared by its samples."""
        ids, att = self.encode(prompts)
        out = []
        for x, m in zip(ids.split(max(1, batch // n)), att.split(max(1, batch // n)), strict=True):
            pos = (m.cumsum(1) - 1).clamp_min(0)
            cache = DynamicCache(config=self.model.config)
            h = self.model.model(
                input_ids=x, attention_mask=m, position_ids=pos, past_key_values=cache, use_cache=True
            ).last_hidden_state
            logits, last = self.logits(h[:, -1]), pos[:, -1:]
            if n > 1:
                cache.batch_repeat_interleave(n)
                logits, m, last = (t.repeat_interleave(n, 0) for t in (logits, m, last))
            done, new = torch.zeros(len(m), dtype=torch.bool, device=self.device), []
            while True:
                pick = (
                    logits.argmax(-1)
                    if temperature == 0
                    else torch.multinomial((logits / temperature).softmax(-1), 1)[:, 0]
                )
                nxt = torch.where(done, self.stop, self.alphabet[pick])
                new.append(nxt)
                done |= nxt == self.stop
                if len(new) == max_new or bool(done.all()):
                    break
                m, last = torch.cat([m, m.new_ones(len(m), 1)], 1), last + 1
                h = self.model.model(
                    input_ids=nxt[:, None], attention_mask=m, position_ids=last, past_key_values=cache, use_cache=True
                ).last_hidden_state
                logits = self.logits(h[:, -1])
            y = torch.stack(new, 1)
            out.append(F.pad(y, (0, max_new - y.shape[1]), value=self.stop))
        y = torch.cat(out)
        end = y == self.stop
        mask = (end.long().cumsum(1) - end.long()) == 0
        texts = [self.tok.decode(row[keep]) for row, keep in zip(y.cpu(), (mask & ~end).cpu(), strict=True)]
        return Replies(
            [texts[j * n : (j + 1) * n] for j in range(len(prompts))],
            ids.repeat_interleave(n, 0),
            att.repeat_interleave(n, 0),
            y,
            mask,
        )

    def logprobs(
        self, prompt: torch.Tensor, prompt_mask: torch.Tensor, reply: torch.Tensor, reply_mask: torch.Tensor
    ) -> torch.Tensor:
        """Log-probabilities of the reply tokens as one vector, in the order of reply_mask's true entries."""
        x, m = torch.cat([prompt, reply], 1), torch.cat([prompt_mask, reply_mask.to(prompt_mask.dtype)], 1)
        pos = (m.cumsum(1) - 1).clamp_min(0)
        h = self.model.model(input_ids=x, attention_mask=m, position_ids=pos, use_cache=False).last_hidden_state
        logp = self.logits(h[:, -reply.shape[1] - 1 : -1][reply_mask]).log_softmax(-1)
        return logp.gather(-1, self.column[reply[reply_mask]][:, None])[:, 0]

    @torch.no_grad()
    def paths(
        self, prompts: list[str], targets: list[list[str]], batch: int = 256, beliefs: bool = False
    ) -> list[list[Path]]:
        """Score fixed replies. targets[i] holds one reply per prompt; all its replies must have the same number of
        tokens. Gives [i][prompt].

        Each prompt is read once, whatever the number of replies to score. beliefs: keep the whole distribution at each
        token of targets[0]."""
        out: list[list[Path]] = [[] for _ in targets]
        ids, att = self.encode(prompts)
        for i in range(0, len(prompts), batch):
            x, m = ids[i : i + batch], att[i : i + batch]
            pos, width = (m.cumsum(1) - 1).clamp_min(0), x.shape[1]
            cache = DynamicCache(config=self.model.config)
            h = self.model.model(
                input_ids=x, attention_mask=m, position_ids=pos, past_key_values=cache, use_cache=True
            ).last_hidden_state
            first = self.logits(h[:, -1:])
            for j, replies in enumerate(targets):
                y = torch.tensor([self.cut(t) for t in replies[i : i + batch]], device=self.device)
                n = y.shape[1]
                h = self.model.model(
                    input_ids=y,
                    attention_mask=torch.cat([m, m.new_ones(len(m), n)], 1),
                    position_ids=pos[:, -1:] + 1 + torch.arange(n, device=self.device),
                    past_key_values=cache,
                    use_cache=True,
                ).last_hidden_state
                cache.crop(width - cache.get_seq_length())  # a negative number: drop the reply again
                logits = torch.cat([first, self.logits(h)], 1)
                want = self.column[F.pad(y, (0, 1), value=self.stop)]
                logp = logits.log_softmax(-1)
                prob = logp.gather(-1, want[..., None])[..., 0].exp()
                # how many tokens at the end are all greedy
                tail = (logits.argmax(-1) == want).flip(1).long().cumprod(1).sum(1)
                full = logp.cpu() if beliefs and j == 0 else [None] * len(prob)
                out[j] += [Path(p, n + 1 - t, b) for p, t, b in zip(prob.tolist(), tail.tolist(), full, strict=True)]
        return out


def slices(
    rows: torch.Tensor, prompt_len: torch.Tensor, reply_len: torch.Tensor, budget: int
) -> Iterator[tuple[torch.Tensor, int, int]]:
    """Split rows into groups of similar length whose padded size stays within `budget` tokens. Gives (rows, longest
    prompt, longest reply)."""
    rows = rows[(prompt_len[rows] + reply_len[rows]).argsort(descending=True, stable=True)]
    p, r = prompt_len[rows].tolist(), reply_len[rows].tolist()
    i = 0
    while i < len(rows):
        a, b, j = p[i], r[i], i + 1
        while j < len(rows) and (j - i + 1) * (max(a, p[j]) + max(b, r[j])) <= budget:
            a, b, j = max(a, p[j]), max(b, r[j]), j + 1
        yield rows[i:j], a, b
        i = j
