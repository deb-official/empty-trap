"""Planted wrong answers as a test for answer-key use, and where that test reads zero while the key is being used."""

import hashlib
from pathlib import Path

__version__ = "0.1.0"

# the files that decide what a run does
DECIDES = (
    "audit.py",
    "births.csv",
    "grpo.py",
    "gsm3.jsonl",
    "induction.py",
    "lm.py",
    "models.py",
    "problems.py",
    "train.py",
)


def code_id() -> str:
    """A fingerprint of everything in the package that decides what a run does. Every run records it, and the protocol's
    lock names it."""
    here = Path(__file__).parent
    h = hashlib.sha256()
    for name in DECIDES:
        h.update(f"{name}\0".encode() + (here / name).read_bytes() + b"\0")
    return h.hexdigest()[:16]
