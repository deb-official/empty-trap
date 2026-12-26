"""Check downloaded safetensors weights without loading them.

For each model folder: every *.safetensors file is exactly the size its header implies; every tensor that
model.safetensors.index.json names is in the shard it names; no shard holds a tensor the index lacks. Also lists the
folder's other files, and flags any .py file (none should have been downloaded). Reads headers only; standard library
only.

  python -I check_weights.py MODEL_DIR [MODEL_DIR ...]      exit 0 if every folder passes
"""
import json
import os
import struct
import sys


def header(path):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        h = json.loads(f.read(n))
    h.pop("__metadata__", None)
    end = max((v["data_offsets"][1] for v in h.values()), default=0)
    return h, 8 + n + end


def check(folder):
    names = sorted(os.listdir(folder))
    shards = [f for f in names if f.endswith(".safetensors")]
    problems, where, total = [], {}, 0
    for s in shards:
        path = os.path.join(folder, s)
        h, implied = header(path)
        size = os.path.getsize(path)
        total += size
        if size != implied:
            problems.append(f"{s}: {size} bytes, its header implies {implied}")
        for k in h:
            if k in where:
                problems.append(f"tensor {k} in both {where[k]} and {s}")
            where[k] = s
    index = os.path.join(folder, "model.safetensors.index.json")
    if os.path.exists(index):
        with open(index, encoding="utf-8") as f:
            weight_map = json.load(f)["weight_map"]
        wrong = [k for k, s in weight_map.items() if where.get(k) != s]
        extra = [k for k in where if k not in weight_map]
        if wrong:
            problems.append(f"{len(wrong)} tensors of the index are not in the shard it names (first: {wrong[0]})")
        if extra:
            problems.append(f"{len(extra)} tensors are in shards but not in the index (first: {extra[0]})")
        idx = f", the index names {len(weight_map)}"
    else:
        idx = ", no index" + (" (one file)" if len(shards) == 1 else "")
    if not shards:
        problems.append("no .safetensors file")
    py = [f for f in names if f.endswith(".py")]
    if py:
        problems.append(f"code files present: {', '.join(py)}")
    try:
        with open(os.path.join(folder, "config.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        arch = ",".join(cfg.get("architectures") or ["?"])
        dtype = cfg.get("torch_dtype") or cfg.get("dtype") or "?"
    except (OSError, ValueError) as e:
        arch, dtype = f"config.json unreadable ({type(e).__name__})", "?"
        problems.append(arch)
    others = [f for f in names if f not in shards and not f.startswith(".")]
    status = "OK" if not problems else "PROBLEM"
    print(f"{status} {os.path.basename(folder.rstrip('/'))}: {len(shards)} shards, {total / 1e9:.2f} GB, "
          f"{len(where)} tensors{idx}; {arch}, {dtype}")
    print(f"    other files: {', '.join(others)}")
    for p in problems:
        print(f"    {p}")
    return not problems


def main(folders):
    if not folders:
        sys.exit(__doc__)
    results = [check(f) for f in folders]
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
