"""Scan a finished artifact for identity patterns and write anonymity_report.json.

Usage: python3 -I study/release/check_anonymity.py ARTIFACT_DIR
"""
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("archive_scrub", HERE / "release/build_archive.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
LEAK = module.LEAK
SUFFIXES = {".jsonl", ".json", ".txt", ".tsv", ".csv", ".md", ".md5", ".sha256", ".log", ".out", ".sh", ".py", ".toml", ".cff", ".yaml", ".yml", ".sbatch"}
ROOT = None


def init(root):
    global ROOT
    ROOT = root


def scan(rel):
    if rel == "anonymity_report.json":
        return None
    path = Path(ROOT) / rel
    if path.suffix not in SUFFIXES and path.suffix:
        return None
    try:
        text = path.read_text()
    except UnicodeDecodeError:
        return None
    hits = sorted({match[0] for match in LEAK.finditer(rel + "\n" + text)})
    return {"path": rel, "hits": hits[:20]} if hits else None


def main(root):
    root = Path(root).resolve()
    paths = [str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()]
    with ProcessPoolExecutor(max_workers=8, initializer=init, initargs=(str(root),)) as pool:
        bad = [row for row in pool.map(scan, paths, chunksize=8) if row]
    (root / "anonymity_report.json").write_text(json.dumps(bad, indent=2) + "\n")
    print(f"anonymity review: {len(bad)} files need inspection; see anonymity_report.json")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
