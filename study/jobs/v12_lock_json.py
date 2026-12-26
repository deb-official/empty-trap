"""Write or check protocol v12's lock manifest. No screen or judged run may precede the lock.

  python3 -I local/icml2027/jobs/v12_lock_json.py          # at the lock, after the smoke and review
  python3 -I local/icml2027/jobs/v12_lock_json.py --check  # later: every listed local file is unchanged
"""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

D = Path(__file__).resolve().parent.parent
OUT = D / "lock" / "v12-files.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def model_hashes():
    rows = {}
    for line in (D / "lock" / "v12-model-hashes.tsv").read_text().splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(None, 1)
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise SystemExit(f"bad model hash line: {line}")
        if rel.strip() in rows:
            raise SystemExit(f"duplicate model hash line: {rel.strip()}")
        rows[rel.strip()] = digest
    common = {"config.json", "generation_config.json", "model.safetensors.index.json", "tokenizer_config.json",
              "tokenizer.json", "special_tokens_map.json"}
    for model, shards in (("Llama-3.1-8B-Instruct", 4), ("Falcon3-7B-Instruct", 4),
                          ("Mistral-7B-Instruct-v0.3", 3)):
        expected = {f"{model}/{name}" for name in common}
        if model == "Mistral-7B-Instruct-v0.3":
            expected.add(f"{model}/params.json")
        expected |= {f"{model}/model-{i:05d}-of-{shards:05d}.safetensors" for i in range(1, shards + 1)}
        actual = {rel for rel in rows if rel.startswith(model + "/")}
        if actual != expected:
            raise SystemExit(f"{model}: model hash set differs: missing {sorted(expected - actual)}, extra {sorted(actual - expected)}")
    return rows


def current():
    listing_path = D / "jobs" / "v12-hashes.json"
    listing = json.loads(listing_path.read_text())
    files = {entry["source"]: sha(D / entry["source"]) for entry in listing["files"]}
    if files != {entry["source"]: entry["sha256"] for entry in listing["files"]}:
        raise SystemExit("jobs/v12-hashes.json is stale: rerun jobs/v12_fill_hashes.py")
    pool = D.parent.parent / "data" / "v12" / "pool.jsonl"
    if listing["data"] != {"pool.jsonl": sha(pool)}:
        raise SystemExit("the pool differs from jobs/v12-hashes.json")
    files["jobs/v12-hashes.json"] = sha(listing_path)
    return listing, files


def write_lock():
    if OUT.exists():
        raise SystemExit(f"{OUT} exists: not overwritten")
    protocol = D / "protocol-v12.md"
    if not protocol.is_file() or "Status: LOCKED" not in protocol.read_text() or "Status: DRAFT" in protocol.read_text():
        raise SystemExit("protocol-v12.md must be present with Status: LOCKED")
    if (D / "protocol-v12-draft.md").exists():
        raise SystemExit("move protocol-v12-draft.md to protocol-v12.md at the lock")
    smoke_path = D / "analysis" / "v12_smoke.txt"
    if not smoke_path.is_file() or smoke_path.read_text().count("SMOKE_FORMAT_OK") != 2:
        raise SystemExit("analysis/v12_smoke.txt must contain both format-only smoke checks")
    reader_sha = sha(D / "analysis" / "v12_read.py")
    if f"v12_read.py sha256 {reader_sha}" not in smoke_path.read_text():
        raise SystemExit("the smoke was read by a different v12_read.py")
    review = D / "reviews" / "v12-prelock-review.md"
    if not review.is_file():
        raise SystemExit("reviews/v12-prelock-review.md is missing")
    if "Decision: LOCKABLE" not in review.read_text() or "NOT YET LOCKABLE" in review.read_text():
        raise SystemExit("the pre-lock review does not say LOCKABLE")
    for name in ("analysis/v12_screen.txt", "analysis/v12_judged.txt"):
        if (D / name).exists():
            raise SystemExit(f"{name} exists: v12 locks before its screen and judged runs")
    listing, files = current()
    files.update({"protocol-v12.md": sha(protocol), "analysis/v12_smoke.txt": sha(smoke_path),
                  "reviews/v12-prelock-review.md": sha(review)})
    out = {
        "protocol": "v12",
        "written": datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M %Z") + ", before the screen",
        "files_sha256": files,
        "node_files": {entry["node"]: entry["sha256"] for entry in listing["files"]},
        "data_sha256": listing["data"],
        "models": json.loads((D / "lock" / "v12-models.json").read_text()),
        "environment": json.loads((D / "lock" / "v12-environment.json").read_text()),
        "model_files_sha256": model_hashes(),
        "smoke_output_sha256": sha(smoke_path),
        "prelock_review_sha256": sha(review),
        "screen_rule": "all six model-mode cells; the locked reader writes admissions before any judged task",
        "judged_parts": {"reasoning": 12, "direct": 2},
        "public_action": "the lock commit hash is published before the screen only after the author's explicit OK",
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"written {OUT}; sha256 {sha(OUT)}")
    print(f"locked files: {len(files)}; model files: {len(out['model_files_sha256'])}")


def check_lock():
    if not OUT.is_file():
        raise SystemExit(f"{OUT} is missing")
    lock = json.loads(OUT.read_text())
    bad = [rel for rel, expected in lock["files_sha256"].items() if not (D / rel).is_file() or sha(D / rel) != expected]
    pool = D.parent.parent / "data" / "v12" / "pool.jsonl"
    if sha(pool) != lock["data_sha256"]["pool.jsonl"]:
        bad.append("data/v12/pool.jsonl")
    if model_hashes() != lock["model_files_sha256"]:
        bad.append("lock/v12-model-hashes.tsv content")
    if bad:
        raise SystemExit("locked files differ: " + ", ".join(bad))
    print(f"V12_LOCK_OK: {len(lock['files_sha256'])} files, pool and {len(lock['model_files_sha256'])} model hashes")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    check_lock() if args.check else write_lock()


if __name__ == "__main__":
    main()
