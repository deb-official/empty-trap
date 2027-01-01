"""Build the complete public study artifact, without model checkpoints or restricted ClashEval passages.

Usage (from local/icml2027): python3 -I release/build_complete.py OUTDIR
OUTDIR must not exist. The output is a public, unscrubbed artifact; release/anonymize_complete.py makes the review copy.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
CODE = HERE.parent
RESEARCH = CODE.parent.parent
PAPER = RESEARCH / "drafts/empty-trap"
SNAPSHOTS = {
    "release": "cc50b4654f7aaa10dd5b934f64bca3836f6da668",
    "penalty": "fbeecc9172f79982437da8433b32b43d7545a304",
    "pilots": "0b3a0d6c46e488ec3a5f621d63a58c1da4a9cea6",
    "v2": "45e1ef2dabc2d11861bfc9266253a693e20ac59c",
    "v4": "4e85510a0f308b18b9aa3dfa580642251841363a",
    "v5": "d05e03f5c7e175b13c234125df41b3feaafc1c88",
    "later": "090286dbcdc3c5e11f2ef9bfb0464803b23c50b8",
}
CODE_KEEP = ("src", "protocol", "results", "scripts", "tests", "slurm", "pyproject.toml", "requirements.lock.txt")
NOTE_DIRS = ("analysis", "jobs", "lock", "e1v12")
NOTE_FILES = (
    "protocol-sym.md", "protocol-v2.md", "protocol-v3.md", "protocol-v4.md", "protocol-v5.md", "protocol-v6.md",
    "protocol-v7.md", "protocol-v8.md", "protocol-v9.md", "protocol-v10.md", "protocol-v11.md", "protocol-v12.md",
    "e1-protocol-v1.1.md", "sym-log.md", "v2-log.md", "pilots.md", "CALIBRATED_AUDIT.md", "READERS.md",
)
SKIP_SUFFIXES = {".pt", ".tgz", ".part", ".model", ".pyc"}
SKIP_DIRS = {"clash", "tok", "__pycache__", "superseded"}
TEXT_SUFFIXES = {".jsonl", ".json", ".txt", ".tsv", ".csv", ".md", ".md5", ".sha256", ".log", ".out", ".sh", ".py"}


def hidden(path):
    return any(part.startswith(".") for part in path.parts)


def keep_data(path):
    return path.suffix not in SKIP_SUFFIXES and not hidden(path) and not any(part in SKIP_DIRS for part in path.parts)


def put(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def copy_tree(src, dst, data=False):
    if not src.exists():
        raise FileNotFoundError(src)
    for path in sorted(src.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(src)
        if hidden(rel) or "__pycache__" in rel.parts:
            continue
        if data and not keep_data(rel):
            continue
        put(path, dst / rel)


def extract_archive(archive, dst, prefixes):
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            if not member.isfile():
                continue
            rel = Path(member.name)
            if rel.is_absolute() or ".." in rel.parts or hidden(rel) or "__pycache__" in rel.parts:
                continue
            if not any(rel.parts[0] == prefix for prefix in prefixes):
                continue
            source = tar.extractfile(member)
            if source is None:
                continue
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with source, target.open("wb") as out:
                shutil.copyfileobj(source, out)


def copy_code(out):
    for name, commit in SNAPSHOTS.items():
        with tempfile.TemporaryDirectory() as tmp:
            archive = subprocess.run(
                ["git", "-C", CODE, "archive", commit, *CODE_KEEP], capture_output=True, check=True
            ).stdout
            subprocess.run(["tar", "-xf", "-", "-C", tmp], input=archive, check=True)
            copy_tree(Path(tmp), out / "code" / name)


def copy_notes(out):
    for name in NOTE_DIRS:
        copy_tree(HERE / name, out / name)
    for name in NOTE_FILES:
        put(HERE / name, out / name)
    copy_tree(HERE / "release", out / "release")
    for name in ("analysis/e1_read.py", "jobs/e1tier1.tsv"):
        put(out / name, out / "e1v12" / Path(name).name)
    curve = out / "analysis/copy_curve.py"
    curve.write_text(curve.read_text().replace("../../../sections/generated/", ""))


def copy_data(out):
    early = PAPER / "local/icml2027/data"
    copy_tree(early, out / "data", data=True)
    for archive, destination, prefixes in (
        (early / "lambda-v7/v7final.tgz", out / "data/lambda-v7", ("v7runs",)),
        (early / "lambda-v8/v8final.tgz", out / "data/lambda-v8", ("v8runs",)),
        (PAPER / "data/lambda-v9/v9final.tgz", out / "data/lambda-v9", ("v9runs",)),
        (PAPER / "data/v10/v10runs.tgz", out / "data/v10", ("runs",)),
    ):
        extract_archive(archive, destination, prefixes)
    copy_tree(RESEARCH / "data-v11/v11runs", out / "data/v11", data=True)
    copy_tree(PAPER / "data/v12", out / "data/v12", data=True)
    copy_tree(PAPER / "data/popqa", out / "data/popqa", data=True)


def write_manifest(out):
    provenance = {
        "code_snapshots": SNAPSHOTS,
        "data": {
            "early_and_training_runs": "local/icml2027/data, excluding checkpoints, archives, ClashEval passages and derived tokenizer caches",
            "v7_v10": "the raw-run members of the final archives; AppleDouble files and duplicate code bundles excluded",
            "v11": "research/data-v11/v11runs",
            "v12": "data/v12 raw runs, screen inputs and pool, excluding the duplicate results archive",
        },
        "marin_scorer_reruns": "the three rerun1 files on AICR are the bytes of the canonical local files used by the judged analysis",
        "restricted": "ClashEval passages and rows made from them are omitted; no model checkpoint is needed by reproduce.py",
    }
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    rows = []
    for path in sorted(out.rglob("*")):
        if path.is_file() and path.name != "manifest.sha256":
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            rows.append(f"{digest}  {path.relative_to(out)}")
    (out / "manifest.sha256").write_text("\n".join(rows) + "\n")


def main(destination):
    out = Path(destination)
    out.mkdir(parents=True)
    copy_code(out)
    copy_notes(out)
    copy_data(out)
    put(HERE / "release/reproduce_complete.py", out / "reproduce.py")
    put(HERE / "release/commands_complete.json", out / "commands.json")
    put(HERE / "verify_code.py", out / "verify_code.py")
    put(HERE / "bulk-manifest.json", out / "bulk-manifest.json")
    put(HERE / "release/COMPLETE_ARCHIVE.md", out / "README.md")
    put(HERE / "release/DATA_LICENSES.md", out / "DATA_LICENSES.md")
    write_manifest(out)
    files = sum(path.is_file() for path in out.rglob("*"))
    size = sum(path.stat().st_size for path in out.rglob("*") if path.is_file())
    print(f"built {out}: {files} files, {size / 1024**3:.2f} GiB")


if __name__ == "__main__":
    if len(sys.argv) != 2 or Path(sys.argv[1]).exists():
        sys.exit(__doc__)
    main(sys.argv[1])
