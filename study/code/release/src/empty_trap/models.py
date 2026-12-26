"""The models used here, pinned to a revision of their Hugging Face repository.

Set EMPTY_TRAP_MODELS to a folder that holds local copies (one subfolder per name) to run without a network.
"""

from __future__ import annotations

import os
from pathlib import Path

REVISIONS = {
    "Qwen3-0.6B": ("Qwen/Qwen3-0.6B", "c1899de289a04d12100db370d81485cdf75e47ca"),
    "Qwen3-1.7B": ("Qwen/Qwen3-1.7B", "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"),
    "Qwen3-4B": ("Qwen/Qwen3-4B", "1cfa9a7208912126459214e8b04321603b3df60c"),
    "Qwen3-8B": ("Qwen/Qwen3-8B", "b968826d9c46dd6066d109eabc6255188de91218"),
    "Qwen3-14B": ("Qwen/Qwen3-14B", "40c069824f4251a91eefaf281ebe4c544efd3e18"),
    "SmolLM3-3B": ("HuggingFaceTB/SmolLM3-3B", "a07cc9a04f16550a088caea529712d1d335b0ac1"),
    "Llama-3.1-8B-Instruct": ("meta-llama/Llama-3.1-8B-Instruct", "0e9e39f249a16976918f6564b8830bc894c89659"),
    "Falcon3-7B-Instruct": ("tiiuae/Falcon3-7B-Instruct", "1e57a0ecd176c7c139f289c60a74e57f887c3dfb"),
    "OLMo-2-7B-Instruct": ("allenai/OLMo-2-1124-7B-Instruct", "470b1fba1ae01581f270116362ee4aa1b97f4c84"),
    "Mistral-7B-Instruct-v0.3": ("mistralai/Mistral-7B-Instruct-v0.3", "c170c708c41dac9275d15a8fff4eca08d52bab71"),
    "Phi-4-mini-instruct": ("microsoft/Phi-4-mini-instruct", "cfbefacb99257ffa30c83adab238a50856ac3083"),
}


def resolve(name: str) -> str:
    """A local folder for the model: the path itself, a copy under EMPTY_TRAP_MODELS, or the pinned revision from the
    Hub."""
    if Path(name).is_dir():
        return name
    if name not in REVISIONS:
        raise ValueError(f"unknown model {name!r}: give a folder or one of {', '.join(REVISIONS)}")
    root = os.environ.get("EMPTY_TRAP_MODELS")
    if root and (Path(root) / name).is_dir():
        return str(Path(root) / name)
    from huggingface_hub import snapshot_download

    repo, revision = REVISIONS[name]
    return snapshot_download(
        repo, revision=revision, allow_patterns=["*.json", "*.jinja", "*.txt", "model*.safetensors"]
    )
