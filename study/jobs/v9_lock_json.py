"""Writes lock/v9-files.json for protocol v9's lock (protocol-v9.md, "Validity, reading and the lock"), modelled on lock/v8-files.json.

The sha256 of protocol-v9.md, the new code files and the files they import or read unchanged (protocol v8's start test and reader,
order_pilot.py, v3's node copy of pilot_vllm.py, the release v0.1.0's src/empty_trap/induction.py and its Qwen3-8B knockout file,
and the package modules pilot_vllm.py and induction.py import, 090286d's __init__.py, audit.py, lm.py, models.py, problems.py),
from the local files. Run at the lock, after jobs/v9_fill_hashes.sh (refuses while jobs/v9-run.sh still has a TO_BE_FILLED_AT_LOCK
line, or a hash there differs from its file, or protocol v8's files differ from lock/v8-files.json), and never over an existing
lock/v9-files.json.

    python3 -I local/icml2027/jobs/v9_lock_json.py
"""
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

D = Path(__file__).resolve().parent.parent
OUT = D / "lock" / "v9-files.json"
NEW = ["protocol-v9.md", "jobs/start_test9.py", "jobs/gate_heads9.py", "analysis/v9_read.py", "jobs/v9-run.sh",
       "jobs/v9_fill_hashes.sh", "jobs/v9_lock_json.py"]
PKG = ("__init__", "audit", "lm", "models", "problems")  # the package modules imported (090286d's, the node's tree)
IMPORTED = ["jobs/start_test8.py", "analysis/v8_read.py", "jobs/order_pilot.py", "lock/v3-node/pilot_vllm.py",
            "lock/v9-node/induction.py", "lock/v9-node/Qwen3-8B-knockout.jsonl.gz"] + [f"lock/v9-node/{m}.py" for m in PKG]
NODE = {"src/empty_trap/pilot_vllm.py": "lock/v3-node/pilot_vllm.py",  # v9-run.sh's node path -> local file
        "src/empty_trap/induction.py": "lock/v9-node/induction.py",
        "release-induction/Qwen3-8B/knockout.jsonl.gz": "lock/v9-node/Qwen3-8B-knockout.jsonl.gz",
        **{f"src/empty_trap/{m}.py": f"lock/v9-node/{m}.py" for m in PKG}}
V8_SAME = ["jobs/start_test8.py", "analysis/v8_read.py", "jobs/order_pilot.py", "lock/v3-node/pilot_vllm.py"]
FALCON_REVISION = "1e57a0ecd176c7c139f289c60a74e57f887c3dfb"  # lock/v2-repeat.json's Falcon3-7B-Instruct


def sha(rel):
    return hashlib.sha256((D / rel).read_bytes()).hexdigest()


def main():
    if OUT.exists():
        sys.exit(f"{OUT} exists: not overwritten")
    missing = [r for r in NEW + IMPORTED if not (D / r).is_file()]
    if missing:
        sys.exit(f"missing: {missing}")
    run = (D / "jobs" / "v9-run.sh").read_text()
    if "TO_BE_FILLED_AT_LOCK" in run:
        sys.exit("jobs/v9-run.sh still has TO_BE_FILLED_AT_LOCK lines: run jobs/v9_fill_hashes.sh first")
    for h, rel in re.findall(r"^([0-9a-f]{64})  \$C/(\S+)$", run, re.M):
        if h != sha(NODE.get(rel, rel)):
            sys.exit(f"jobs/v9-run.sh's hash of {rel} differs from the file: rerun jobs/v9_fill_hashes.sh")
    v8 = json.loads((D / "lock" / "v8-files.json").read_text())
    v8h = {**v8["files_sha256"], **v8["imported_unchanged_sha256"]}
    for r in V8_SAME:
        if sha(r) != v8h.get(r):
            sys.exit(f"{r} differs from lock/v8-files.json: protocol v9 runs it unchanged")
    v7 = json.loads((D / "lock" / "v7-files.json").read_text())
    out = {
        "protocol": "v9",
        "written": datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M EST") + ", before any judged run",
        "files_sha256": {r: sha(r) for r in NEW},
        "imported_unchanged_sha256": {r: sha(r) for r in IMPORTED},
        "code": {"src": "as lock/v7-files.json's code block (commit 090286d, the same imported files)",
                 "induction": "src/empty_trap/induction.py: the release v0.1.0's file (lock/v9-node/induction.py, from"
                              " `git show v0.1.0:src/empty_trap/induction.py`); 090286d's copy has the same sha256",
                 "package": "src/empty_trap/{__init__,audit,lm,models,problems}.py: 090286d's files (lock/v9-node/<module>.py, from"
                            " `git show 090286d:src/empty_trap/<module>.py`), imported by pilot_vllm.py and induction.py; __init__.py,"
                            " audit.py and problems.py differ from the release v0.1.0's, lm.py and models.py are the same",
                 "knockout": "release-induction/Qwen3-8B/knockout.jsonl.gz: the release v0.1.0's results/induction/Qwen3-8B/knockout.jsonl.gz"
                             " (lock/v9-node/Qwen3-8B-knockout.jsonl.gz)",
                 "node_layout": "~/code-v9: as ~/code-v7 (lock/v7-files.json), with src/empty_trap/pilot_vllm.py = lock/v3-node/pilot_vllm.py,"
                                " jobs/ and analysis/ as listed, release-induction/Qwen3-8B/knockout.jsonl.gz as above"},
        "models": {**{m: v7["models"][m] for m in ("Qwen3-8B", "granite-3.3-8b-instruct")}, "Falcon3-7B-Instruct": FALCON_REVISION},
        "model_files": "the sha256 of each model's config.json, weight index (or single weight file), tokenizer_config.json,"
                       " tokenizer.json, chat_template.jinja (if present) and generation_config.json are written by jobs/v9-run.sh"
                       " to the run folder's models.sha256 before any job",
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for k in ("files_sha256", "imported_unchanged_sha256"):
        for r, h in out[k].items():
            print(f"{h}  {r}")
    print(f"written: {OUT}")


if __name__ == "__main__":
    main()
