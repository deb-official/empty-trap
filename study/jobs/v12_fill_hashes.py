"""Refresh protocol v12's DRAFT deployment hashes from the private paper checkout.

  python3 -I local/icml2027/jobs/v12_fill_hashes.py
"""
import hashlib
import json
import os
from pathlib import Path

D = Path(__file__).resolve().parent.parent
OUT = D / "jobs" / "v12-hashes.json"
FILES = [
    "jobs/bigmath12.py",
    "jobs/prepare_bigmath12.py",
    "jobs/think_v12.py",
    "jobs/v12_verify.py",
    "jobs/v12_fill_hashes.py",
    "jobs/v12_lock_json.py",
    "jobs/v12-run.sh",
    "jobs/v12-explorer.sbatch",
    "jobs/v12-read.sbatch",
    "jobs/v12-lambda-setup.sh",
    "analysis/v12_read.py",
    "analysis/v8_read.py",
    "lock/v3-node/pilot_vllm.py",
    *[f"lock/v9-node/{name}.py" for name in ("__init__", "audit", "lm", "models", "problems", "induction")],
    "lock/v12-model-hashes.tsv",
    "lock/v12-models.json",
    "lock/v12-environment.json",
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    entries = []
    for source in FILES:
        path = D / source
        if not path.is_file():
            raise SystemExit(f"missing: {path}")
        node = source
        if source == "lock/v3-node/pilot_vllm.py":
            node = "src/empty_trap/pilot_vllm.py"
        elif source.startswith("lock/v9-node/"):
            node = "src/empty_trap/" + Path(source).name
        entries.append({"source": source, "node": node, "sha256": sha(path)})
    pool = D.parent.parent / "data" / "v12" / "pool.jsonl"
    if not pool.is_file():
        raise SystemExit(f"missing: {pool}")
    payload = {"protocol": "v12", "status": "DRAFT deployment hash list; the lock manifest fixes its bytes",
               "files": entries, "data": {"pool.jsonl": sha(pool)}}
    tmp = OUT.with_suffix(OUT.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1) + "\n")
    os.replace(tmp, OUT)
    print(f"wrote {OUT}; {len(entries)} code files and the pool")
    print(f"hash-list sha256 {sha(OUT)}")


if __name__ == "__main__":
    main()
