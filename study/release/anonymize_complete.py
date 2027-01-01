"""Anonymise a complete public study artifact while keeping its CPU readers executable.

Usage: python3 -I study/release/anonymize_complete.py PUBLIC_OUTDIR ANON_OUTDIR
ANON_OUTDIR must not exist. Original locked bytes remain in the public artifact; this copy gets a new manifest.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
CODE = HERE.parent
RESEARCH = CODE.parent.parent
PAPER = RESEARCH / "drafts/empty-trap"
spec = importlib.util.spec_from_file_location("archive_scrub", HERE / "release/build_archive.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
SUBS, LEAK = module.SUBS, module.LEAK
TEXT_SUFFIXES = {".jsonl", ".json", ".txt", ".tsv", ".csv", ".md", ".md5", ".sha256", ".log", ".out", ".sh", ".py", ".toml", ".cff", ".yaml", ".yml", ".sbatch"}
HEX = re.compile(r"\b(?:[0-9a-f]{40}|(?=[0-9a-f]*[a-f])[0-9a-f]{7,12})\b")
SHA256 = re.compile(r"\b[0-9a-f]{64}\b")


def text_file(path):
    return path.suffix in TEXT_SUFFIXES or not path.suffix


def scrub(text):
    for pattern, replacement in SUBS:
        text = pattern.sub(replacement, text)
    return text


def commit_map():
    resolved = set()
    for repo in (PAPER, CODE):
        resolved.update(subprocess.run(
            ["git", "-C", repo, "log", "--all", "--format=%H"], capture_output=True, text=True, check=True
        ).stdout.splitlines())
    candidates = {prefix: full for full in resolved for prefix in (full, full[:12], full[:10], full[:8], full[:7])}
    return {candidate: hashlib.sha256(("anonymous-commit:" + full).encode()).hexdigest()[:len(candidate)]
            for candidate, full in candidates.items()}


def anonymous_name(path):
    return str(path).replace("empty_trap", "pkg").replace("empty-trap", "pkg")


SOURCE = DESTINATION = COMMITS = CHANGED = None


def init_worker(source, destination, commits, changed=None):
    global SOURCE, DESTINATION, COMMITS, CHANGED
    SOURCE, DESTINATION, COMMITS, CHANGED = source, destination, commits, changed


def transform_file(rel):
    source, destination = Path(SOURCE), Path(DESTINATION)
    path = source / rel
    target = destination / anonymous_name(rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not text_file(path):
        shutil.copyfile(path, target)
        return None
    try:
        text = path.read_text()
    except UnicodeDecodeError:
        shutil.copyfile(path, target)
        return None
    original = hashlib.sha256(path.read_bytes()).hexdigest()
    text = HEX.sub(lambda match: COMMITS.get(match.group(0), match.group(0)), text)
    text = scrub(text)
    target.write_text(text)
    updated = hashlib.sha256(target.read_bytes()).hexdigest()
    return (original, updated) if updated != original else None


def rewrite_file(rel):
    path = Path(DESTINATION) / rel
    if not text_file(path):
        return
    try:
        text = path.read_text()
    except UnicodeDecodeError:
        return
    text = SHA256.sub(lambda match: CHANGED.get(match.group(0), match.group(0)), text)
    path.write_text(text)


def repair_v2_whole(destination):
    for path in (destination / "data/v2").glob("*_whole.jsonl"):
        with path.open() as source:
            lines = source.readlines()
        config = json.loads(lines[0])["config"]
        for prefix in ("runs", "margins"):
            key = prefix + "_md5"
            if key not in config:
                continue
            names = config[prefix]
            if isinstance(names, str):
                names = names.split(",")
            targets = []
            for name in names:
                target = path.parent / Path(name).name
                if not target.exists() and target.name.endswith("_rerun1.jsonl"):
                    target = target.with_name(target.name.replace("_rerun1.jsonl", ".jsonl"))
                targets.append(target)
            config[key] = ",".join(hashlib.md5(target.read_bytes()).hexdigest() for target in targets)
        lines[0] = json.dumps({"config": config}) + "\n"
        path.write_text("".join(lines))


def repair_training(destination):
    env = dict(os.environ, PYTHONPATH=str(destination / "code/later/src"))
    later_id = subprocess.run(
        [sys.executable, "-B", "-c", "import pkg; print(pkg.code_id())"], capture_output=True, text=True, check=True, env=env
    ).stdout.strip()
    reader = destination / "analysis/v6_read.py"
    text = reader.read_text()
    text = re.sub(r'E1_READ_MD5 = "[0-9a-f]{32}"', f'E1_READ_MD5 = "{hashlib.md5((destination / "e1v12/e1_read.py").read_bytes()).hexdigest()}"', text)
    text = re.sub(r'CODE_ID = "[0-9a-f]+"', f'CODE_ID = "{later_id}"', text)
    reader.write_text(text)
    for rel, old, new in (
        ("data/lambda-v5/final/v5runs", "d4d4090bf379d60e", "cdab63602d4df108"),
        ("data/lambda-v6/full/v6runs", "b6de060520f6285b", later_id),
    ):
        for path in (destination / rel).rglob("config.json"):
            path.write_text(path.read_text().replace(old, new))


def repair_v11_picks(source, destination):
    old_hash = hashlib.sha256((source / "lock/v11-picks.json").read_bytes()).hexdigest()
    new_hash = hashlib.sha256((destination / "lock/v11-picks.json").read_bytes()).hexdigest()
    if old_hash == new_hash:
        return
    for path in destination.rglob("*"):
        if not path.is_file() or not text_file(path):
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        if old_hash in text:
            path.write_text(text.replace(old_hash, new_hash))


def main(source, destination):
    source, destination = Path(source), Path(destination)
    destination.mkdir(parents=True)
    files = [source / line.split(maxsplit=1)[1] for line in (source / "manifest.sha256").read_text().splitlines()]
    commits = commit_map()
    changed_hashes = {}
    with ProcessPoolExecutor(max_workers=8, initializer=init_worker,
                             initargs=(str(source), str(destination), commits)) as pool:
        for result in pool.map(transform_file, [str(path.relative_to(source)) for path in files], chunksize=1):
            if result:
                changed_hashes[result[0]] = result[1]

    paths = [str(path.relative_to(destination)) for path in destination.rglob("*") if path.is_file()]
    with ProcessPoolExecutor(max_workers=8, initializer=init_worker,
                             initargs=(str(source), str(destination), commits, changed_hashes)) as pool:
        list(pool.map(rewrite_file, paths, chunksize=8))

    for path in destination.rglob("*"):
        if not path.is_file() or not text_file(path):
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        text = SHA256.sub(lambda match: changed_hashes.get(match.group(0), match.group(0)), text)
        path.write_text(text)

    reader = destination / "analysis/v12_read.py"
    reader_hash = hashlib.sha256(reader.read_bytes()).hexdigest()
    old_reader_hash = hashlib.sha256((source / "analysis/v12_read.py").read_bytes()).hexdigest()
    for path in destination.rglob("*"):
        if path.is_file() and text_file(path):
            try:
                text = path.read_text().replace(old_reader_hash, reader_hash)
            except UnicodeDecodeError:
                continue
            path.write_text(text)

    for admission in (destination / "data/v12/runs/admitted.json", destination / "lock/v12-admitted.json"):
        obj = json.loads(admission.read_text())
        obj["reader_sha256"] = reader_hash
        obj["screen_files_sha256"] = sorted(
            hashlib.sha256((destination / "data/v12/runs" / (name + ".jsonl")).read_bytes()).hexdigest()
            for name in (
                "screen-falcon-reasoning", "screen-llama-reasoning", "screen-mistral-reasoning",
                "screen-falcon-direct", "screen-llama-direct", "screen-mistral-direct",
            )
        )
        admission.write_text(json.dumps(obj, indent=1) + "\n")
    admission = destination / "data/v12/runs/admitted.json"
    admission_hash = hashlib.sha256(admission.read_bytes()).hexdigest()
    old_admission_hash = hashlib.sha256((source / "data/v12/runs/admitted.json").read_bytes()).hexdigest()
    screen = destination / "analysis/v12_screen.txt"
    text = screen.read_text()
    for old_hash in {old_admission_hash, changed_hashes.get(old_admission_hash)}:
        if old_hash:
            text = text.replace(old_hash, admission_hash)
    screen.write_text(text)
    repair_v2_whole(destination)
    corrected = destination / "analysis/v2_analysis_corrected.py"
    analysis_md5 = hashlib.md5((destination / "analysis/v2_analysis.py").read_bytes()).hexdigest()
    corrected.write_text(re.sub(r'LOCKED_MD5 = "[0-9a-f]{32}"', f'LOCKED_MD5 = "{analysis_md5}"', corrected.read_text()))
    addendum = destination / "e1v12/e1v12_read.py"
    e1_md5 = hashlib.md5((destination / "e1v12/e1_read.py").read_bytes()).hexdigest()
    addendum.write_text(re.sub(r'E1_READ_MD5 = "[0-9a-f]{32}"', f'E1_READ_MD5 = "{e1_md5}"', addendum.read_text()))
    repair_training(destination)
    repair_v11_picks(source, destination)
    for name in ("build_archive.py", "anonymize_complete.py", "check_anonymity.py"):
        (destination / "release" / name).unlink(missing_ok=True)
    for old, new in (("think-screen-aicr.sh", "think-screen-cluster-b.sh"),
                     ("sym-screen-aicr.sh", "sym-screen-cluster-b.sh"), ("think-aicr.sh", "think-cluster-b.sh")):
        source = destination / "jobs" / old
        if source.exists():
            source.rename(destination / "jobs" / new)

    rows = []
    for path in sorted(destination.rglob("*")):
        if path.is_file() and path.name != "manifest.sha256":
            rows.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(destination)}")
    (destination / "manifest.sha256").write_text("\n".join(rows) + "\n")

    bad = []
    for path in sorted(destination.rglob("*")):
        if not path.is_file() or not text_file(path):
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        hits = sorted({match[0] for match in LEAK.finditer(str(path.relative_to(destination)) + "\n" + text)})
        if hits:
            bad.append({"path": str(path.relative_to(destination)), "hits": hits[:20]})
    (destination / "anonymity_report.json").write_text(json.dumps(bad, indent=2) + "\n")
    print(f"anonymised {len(files)} files; {len(commits)} commit identifiers; {len(changed_hashes)} changed file hashes")
    print(f"anonymity review: {len(bad)} files need inspection; see anonymity_report.json")


if __name__ == "__main__":
    if len(sys.argv) != 3 or Path(sys.argv[2]).exists():
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
