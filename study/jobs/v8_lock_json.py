"""Writes lock/v8-files.json for protocol v8's lock (protocol-v8.md, "Validity, reading and the lock"), modelled on lock/v7-files.json.

The sha256 of protocol-v8.md, the new code files and the files they import unchanged, from the local files. Run at the lock, after
jobs/v8_fill_hashes.sh (refuses while jobs/v8-run.sh still has a TO_BE_FILLED_AT_LOCK line, or a hash there differs from its file),
and never over an existing lock/v8-files.json.

    python3 -I local/icml2027/jobs/v8_lock_json.py
"""
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

D = Path(__file__).resolve().parent.parent
OUT = D / "lock" / "v8-files.json"
NEW = ["protocol-v8.md", "jobs/think_v8s.py", "jobs/start_test8.py", "analysis/v8_read.py", "jobs/v8-run.sh",
       "jobs/v8_fill_hashes.sh", "jobs/v8_lock_json.py"]
IMPORTED = ["jobs/think_v7m.py", "jobs/think_screen.py", "jobs/think_pilot.py", "jobs/order_pilot.py", "lock/v3-node/pilot_vllm.py"]
NODE = {"src/empty_trap/pilot_vllm.py": "lock/v3-node/pilot_vllm.py"}  # v8-run.sh's node path -> local file (v7's layout)


def sha(rel):
    return hashlib.sha256((D / rel).read_bytes()).hexdigest()


def main():
    if OUT.exists():
        sys.exit(f"{OUT} exists: not overwritten")
    missing = [r for r in NEW + IMPORTED if not (D / r).is_file()]
    if missing:
        sys.exit(f"missing: {missing}")
    run = (D / "jobs" / "v8-run.sh").read_text()
    if "TO_BE_FILLED_AT_LOCK" in run:
        sys.exit("jobs/v8-run.sh still has TO_BE_FILLED_AT_LOCK lines: run jobs/v8_fill_hashes.sh first")
    for h, rel in re.findall(r"^([0-9a-f]{64})  \$C/(\S+)$", run, re.M):
        if h != sha(NODE.get(rel, rel)):
            sys.exit(f"jobs/v8-run.sh's hash of {rel} differs from the file: rerun jobs/v8_fill_hashes.sh")
    v7 = json.loads((D / "lock" / "v7-files.json").read_text())
    out = {
        "protocol": "v8",
        "written": datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M EST") + ", before any judged run",
        "files_sha256": {r: sha(r) for r in NEW},
        "imported_unchanged_sha256": {r: sha(r) for r in IMPORTED},
        "code": {"src": "as lock/v7-files.json's code block (the same commit and imported files)",
                 "node_layout": "~/code-v8: as ~/code-v7 (lock/v7-files.json), with src/empty_trap/pilot_vllm.py = lock/v3-node/pilot_vllm.py"},
        "models": {m: v7["models"][m] for m in ("Qwen3-4B", "granite-3.3-8b-instruct", "Qwen3-8B")},
        "model_files": "the sha256 of each model's config.json and weight index (or single weight file) are written by jobs/v8-run.sh"
                       " to the run folder's models.sha256 before any job",
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for k in ("files_sha256", "imported_unchanged_sha256"):
        for r, h in out[k].items():
            print(f"{h}  {r}")
    print(f"written: {OUT}")


if __name__ == "__main__":
    main()
