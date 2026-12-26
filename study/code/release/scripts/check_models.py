#!/usr/bin/env python3
"""Checks that local copies of the models are the pinned revisions of models.py, file by file.

    python scripts/check_models.py list > protocol/models.json    what the Hub holds at each pinned revision (network)
    python scripts/check_models.py check <folder>                 hash the copies in <folder>/<name> (offline)

Each file is checked by its Git blob id. For a file in Git LFS that is the id of its pointer, which holds the file's
sha256 and size, so gated repositories can be checked without a token. Only the files that a run loads are listed: the
weights and the json, jinja and txt files.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from empty_trap.models import REVISIONS  # noqa: E402

LOADED = ("*.json", "*.jinja", "*.txt", "model*.safetensors")  # as in models.resolve


def hub() -> dict:
    from huggingface_hub import HfApi

    api, out = HfApi(), {}
    for name, (repo, revision) in REVISIONS.items():
        files = {
            f.path: {"git": f.blob_id, "lfs": f.lfs is not None}
            for f in api.list_repo_tree(repo, revision=revision, recursive=True)
            if "/" not in f.path and hasattr(f, "blob_id") and any(fnmatch.fnmatch(f.path, p) for p in LOADED)
        }
        out[name] = {"repo": repo, "revision": revision, "files": dict(sorted(files.items()))}
    return out


def git_id(path: Path, lfs: bool) -> str:
    """The Git blob id of the file as the repository stores it: for a file in LFS, the id of its pointer."""
    if lfs:
        h = hashlib.sha256()
        with path.open("rb") as f:
            while chunk := f.read(1 << 24):
                h.update(chunk)
        size = path.stat().st_size
        data = f"version https://git-lfs.github.com/spec/v1\noid sha256:{h.hexdigest()}\nsize {size}\n".encode()
    else:
        data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def check(folder: Path) -> int:
    bad = 0
    for name, entry in json.loads((ROOT / "protocol/models.json").read_text()).items():
        here, files = folder / name, entry["files"]
        if not here.is_dir():
            print(f"{name}: no copy")
            continue
        wrong = [f for f, x in files.items() if not (here / f).is_file() or git_id(here / f, x["lfs"]) != x["git"]]
        bad += bool(wrong)
        verdict = f"differs: {', '.join(wrong)}" if wrong else f"all {len(files)} files match"
        print(f"{name}: {verdict} (revision {entry['revision'][:12]})", flush=True)
    return int(bool(bad))


def main() -> int:
    if sys.argv[1:2] == ["list"]:
        print(json.dumps(hub(), indent=1))
        return 0
    if sys.argv[1:2] == ["check"] and len(sys.argv) == 3:
        return check(Path(sys.argv[2]))
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
