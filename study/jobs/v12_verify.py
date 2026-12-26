"""Check a v12 deployment against its hash list and, when requested, its lock.

  python3 -I jobs/v12_verify.py --root CODE --data DATA
  python3 -I jobs/v12_verify.py --root CODE --data DATA --require-lock
"""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--require-lock", action="store_true")
    ap.add_argument("--source-layout", action="store_true", help="check the paper checkout before node-path deployment")
    args = ap.parse_args()
    if args.require_lock and args.source_layout:
        ap.error("--require-lock checks a deployed node, not --source-layout")
    root, data = Path(args.root), Path(args.data)
    listing = root / "jobs" / "v12-hashes.json"
    manifest = json.loads(listing.read_text())
    if args.require_lock:
        protocol = root / "protocol-v12.md"
        if not protocol.is_file() or "Status: DRAFT" in protocol.read_text():
            raise SystemExit("protocol v12 is not locked")
        lock_path = root / "lock" / "v12-files.json"
        if not lock_path.is_file():
            raise SystemExit("lock/v12-files.json is missing")
        lock = json.loads(lock_path.read_text())
        if lock["files_sha256"].get("jobs/v12-hashes.json") != sha(listing):
            raise SystemExit("the deployment hash list differs from the lock")
    failures = []
    for entry in manifest["files"]:
        path = root / (entry["source"] if args.source_layout else entry["node"])
        if not path.is_file() or sha(path) != entry["sha256"]:
            failures.append(entry["source"] if args.source_layout else entry["node"])
    for name, expected in manifest["data"].items():
        path = data / name
        if not path.is_file() or sha(path) != expected:
            failures.append("data/" + name)
    if failures:
        raise SystemExit("v12 deployment hash mismatch: " + ", ".join(failures))
    print(f"V12_DEPLOYMENT_OK: {len(manifest['files'])} code files and {len(manifest['data'])} data files")


if __name__ == "__main__":
    main()
