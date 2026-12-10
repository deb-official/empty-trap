import os
from pathlib import Path

import pytest
import torch

from empty_trap.lm import Policy


@pytest.fixture(scope="session")
def tokenizer_dir() -> str:
    """A folder with Qwen3-0.6B's tokenizer and config (no weights). scripts/ci/fetch_tokenizer.py makes one."""
    path = os.environ.get("EMPTY_TRAP_TOKENIZER", str(Path.home() / ".cache/empty-trap/qwen3-tokenizer"))
    if not (Path(path) / "tokenizer.json").exists():
        pytest.fail("no tokenizer: run `python scripts/ci/fetch_tokenizer.py` first")
    return path


@pytest.fixture
def policy(tokenizer_dir) -> Policy:
    """A two-layer random model with Qwen3's architecture and tokenizer, on the CPU, with an adapter that is not
    zero."""
    torch.manual_seed(0)
    p = Policy.load(tokenizer_dir, tiny=True, exact=True, device=torch.device("cpu"))
    with torch.no_grad():
        for x in p.add_lora(seed=0):
            x.add_(0.05 * torch.randn_like(x))
    return p


class _DigitTokenizer:
    """One token per character."""

    def encode(self, text, add_special_tokens=False):
        return [ord(c) for c in text]

    def decode(self, ids):
        return "".join(map(chr, ids))


DIGIT_TOKENIZER = _DigitTokenizer()
