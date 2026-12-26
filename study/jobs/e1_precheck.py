"""E1 protocol v1.1: the checks before any run (section 2.7, item 1; round 9's check, F12).

Run from the code worktree on AICR, at the lock commit, whose folder e1/ holds this script, e1-lock.json, the run
lists, the protocol and the reader. It reads only the worktree, the run list, the model folders' small files and the
output folder's names; it starts nothing.

    python3 -I -B e1/e1_precheck.py submit --commit LOCK --runs e1/e1tier1.tsv --out $R/runs/e1tier1 \
        --models $R/e1models --only '1.7B_*' [--rerun NAME]
    python3 -I -B e1/e1_precheck.py job    (the same arguments; inside each array task, before slurm/runs.sbatch)
    python3 -I -B e1/e1_precheck.py hash-models --models $R/e1models   (at the lock: the values for e1-lock.json)
    python3 -I -B e1/e1_precheck.py form [--lock-file e1/e1-lock.json]  (the lock file has no placeholder left)

submit and job check, printing one line per check and exiting 1 if any fails:
- the worktree's HEAD is LOCK (the published hash), nothing tracked is changed, the base commit is an ancestor of HEAD,
  and every file changed between the base and HEAD is under e1/;
- the md5 of train.py, results.py, the penalty tests and slurm/runs.sbatch, and the code id, are the lock file's;
- this Python's version and the installed torch and transformers versions are the lock file's (read from the package
  metadata, and torch's full version from torch/version.py as text; nothing is imported);
- the run list's md5 is the lock file's, ONLY matches at least one of its lines, and the lines it matches are the
  number the protocol plans for that model;
- each matched run's model folder ($EMPTY_TRAP_MODELS/<model>) resolves to a folder whose config.json sha256 is the lock
  file's and whose download record names the pinned revision (Llama-3.1-8B-Instruct: its SOURCE.txt);
- the cut-off (2026-12-20 23:59 US Eastern) has not passed: nothing starts after it (section 11.4).
submit only, the output folders (section 11.3): a first submission needs no folder or file under OUT whose name
matches ONLY; a rerun (--rerun NAME) needs OUT/NAME absent, at least one entry OUT/failed/NAME* (the failed folder,
moved there with its log), and at most two such entries (two reruns at most). job omits this check, because the
array's own tasks create those folders.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

CUTOFF = datetime(2026, 12, 20, 23, 59, tzinfo=ZoneInfo("America/New_York"))
PLANNED = {"Qwen3-0.6B": 12, "Qwen3-1.7B": 12, "Qwen3-4B": 12, "SmolLM3-3B": 12, "Falcon3-7B-Instruct": 8,
           "Llama-3.1-8B-Instruct": 8}  # runs per model (sections 2.3 and 2.6)
HERE = Path(__file__).resolve().parent


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def installed_version(pkg: str) -> str:
    """The installed version, without importing the package. torch's install record drops the build's local part
    (2.13.0 for 2.13.0+cu130), so its full version is read as text from torch/version.py, the string that
    torch.__version__ gives and that every run's config.json records."""
    try:
        dist = importlib.metadata.distribution(pkg)
    except importlib.metadata.PackageNotFoundError:
        return "not installed"
    if pkg == "torch":
        vp = Path(dist.locate_file("torch/version.py"))
        if vp.is_file():
            for line in vp.read_text().splitlines():
                if line.startswith("__version__"):
                    return line.split("=", 1)[1].strip().strip("'\"")
    return dist.version


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def placeholders(x, where="") -> list[str]:
    if isinstance(x, dict):
        return [p for k, v in x.items() if not k.startswith("_") for p in placeholders(v, f"{where}/{k}")]
    return [where] if isinstance(x, str) and x.startswith("<") else []


def code_id(src: Path) -> str:
    """empty_trap.code_id(), computed from the files its DECIDES names (read from __init__.py, not imported)."""
    text = (src / "empty_trap" / "__init__.py").read_text()
    names = [x.strip().strip('",') for x in text.split("DECIDES = (", 1)[1].split(")", 1)[0].split("\n") if x.strip()]
    h = hashlib.sha256()
    for name in names:
        h.update(f"{name}\0".encode() + (src / "empty_trap" / name).read_bytes() + b"\0")
    return h.hexdigest()[:16]


def run_list(path: Path) -> dict[str, list[str]]:
    out = {}
    for raw in path.read_text().splitlines():
        if raw.strip() and not raw.startswith("#"):
            name, args = raw.split("\t", 1)
            out[name] = args.split()
    return out


def model_of(words: list[str]) -> str:
    return words[words.index("--model") + 1]


def revision_recorded(folder: Path) -> str:
    """The folder's SOURCE.txt where it has one (the study's Llama-3.1-8B copy, whose weights were checked against the
    pinned revision's sha256), else the first line of the download record of config.json."""
    source = folder / "SOURCE.txt"
    if source.exists():
        return source.read_text()
    meta = folder / ".cache" / "huggingface" / "download" / "config.json.metadata"
    return meta.read_text().splitlines()[0].strip() if meta.exists() else ""


class Checks:
    def __init__(self):
        self.failed = 0

    def __call__(self, ok: bool, what: str) -> None:
        print(f"[{'ok' if ok else 'FAILED'}] {what}", flush=True)
        self.failed += not ok


def check(a, lock: dict, folders: bool) -> int:
    c = Checks()
    print(f"E1 v1.1 pre-run checks, {datetime.now(ZoneInfo('America/New_York')):%Y-%m-%d %H:%M %Z}, mode"
          f" {'submit' if folders else 'job'}, ONLY {a.only!r}{f', rerun {a.rerun}' if a.rerun else ''}")
    left = placeholders(lock)
    c(not left, "the lock file has no placeholder left" + (f" (left: {', '.join(left)})" if left else ""))
    head = git("rev-parse", "HEAD")
    c(head == a.commit, f"HEAD {head} is the published lock commit {a.commit}")
    dirty = git("status", "--porcelain", "--untracked-files=no")
    c(not dirty, "nothing tracked is changed in the worktree" + (f": {dirty}" if dirty else ""))
    base = lock["base_commit"]
    anc = subprocess.run(["git", "merge-base", "--is-ancestor", base, "HEAD"]).returncode == 0
    c(anc, f"the base commit {base[:12]} is an ancestor of HEAD")
    changed = git("diff", "--name-only", base, "HEAD").split() if anc else ["?"]
    c(all(x.startswith("e1/") for x in changed), "every file changed since the base is under e1/"
      + ("" if all(x.startswith("e1/") for x in changed) else f": {[x for x in changed if not x.startswith('e1/')]}"))
    for rel, want in lock["md5"].items():
        got = md5(Path(rel)) if Path(rel).exists() else "missing"
        c(got == want, f"md5 {rel} {got}")
    got = code_id(Path("src"))
    c(got == lock["code_id"], f"code id {got}")
    py = platform.python_version()
    c(py == lock["versions"]["python"], f"python {py}")
    for pkg in ("torch", "transformers"):
        v = installed_version(pkg)
        c(v == lock["versions"][pkg], f"{pkg} {v}")
    rl = Path(a.runs)
    got = md5(rl)
    c(got == lock["run_lists"].get(rl.name), f"md5 {rl.name} {got}")
    lines = {n: w for n, w in run_list(rl).items() if fnmatch.fnmatchcase(n, a.only)}
    c(bool(lines), f"ONLY {a.only!r} matches {len(lines)} runs of {rl.name}")
    if a.rerun:
        c(a.rerun in lines, f"the rerun {a.rerun} is a line that ONLY matches")
    else:
        for model in sorted({model_of(w) for w in lines.values()}):
            n = sum(model_of(w) == model for w in lines.values())
            c(n == PLANNED.get(model), f"{model}: {n} lines, the protocol plans {PLANNED.get(model)}")
    for model in sorted({model_of(w) for w in lines.values()}):
        want = lock["models"].get(model)
        folder = Path(a.models) / model
        if not want or not folder.is_dir():
            c(False, f"{model}: {'not in the lock file' if not want else f'no folder {folder}'}")
            continue
        real = folder.resolve()
        cfg = real / "config.json"
        got = sha256(cfg) if cfg.exists() else "missing"
        c(got == want["config_sha256"], f"{model}: {folder} -> {real}; config.json sha256 {got}")
        rec = revision_recorded(real)
        c(want["revision"] in rec, f"{model}: the folder's download record names {want['revision'][:12]}")
    now = datetime.now(ZoneInfo("America/New_York"))
    c(now < CUTOFF, f"before the cut-off ({CUTOFF:%Y-%m-%d %H:%M %Z})")
    if folders:
        out = Path(a.out)
        present = sorted(p.name for p in out.iterdir()) if out.is_dir() else []
        if a.rerun:
            moved = [p for p in (out / "failed").glob(f"{a.rerun}*")] if (out / "failed").is_dir() else []
            c(a.rerun not in present, f"{out / a.rerun} does not exist")
            c(1 <= len(moved) <= 2, f"{len(moved)} failed folder(s) of {a.rerun} under {out / 'failed'} (1 or 2 allowed)")
        else:
            clash = [n for n in present if fnmatch.fnmatchcase(n, a.only)]
            c(not clash, f"no folder under {out} matches {a.only!r}" + (f": {clash}" if clash else ""))
    print(f"{'all checks pass' if not c.failed else f'{c.failed} check(s) FAILED: nothing may start'}", flush=True)
    return 1 if c.failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    for mode in ("submit", "job"):
        s = sub.add_parser(mode)
        s.add_argument("--lock-file", default=str(HERE / "e1-lock.json"))
        s.add_argument("--commit", required=True, help="the published lock commit")
        s.add_argument("--runs", required=True)
        s.add_argument("--out", required=True)
        s.add_argument("--models", required=True, help="EMPTY_TRAP_MODELS")
        s.add_argument("--only", required=True, help="the ONLY pattern of slurm/runs.sbatch")
        s.add_argument("--rerun", help="the one run this submission reruns")
    h = sub.add_parser("hash-models")
    h.add_argument("--models", required=True)
    h.add_argument("--lock-file", default=str(HERE / "e1-lock.json"))
    f = sub.add_parser("form")
    f.add_argument("--lock-file", default=str(HERE / "e1-lock.json"))
    a = ap.parse_args(argv)
    lock = json.loads(Path(a.lock_file).read_text())
    if a.mode == "form":
        left = placeholders(lock)
        print("no placeholder left" if not left else "placeholders left: " + ", ".join(left))
        return 1 if left else 0
    if a.mode == "hash-models":
        for model in lock["models"]:
            real = (Path(a.models) / model).resolve()
            cfg = real / "config.json"
            print(f"{model}\t{real}\tconfig.json sha256 {sha256(cfg) if cfg.exists() else 'missing'}"
                  f"\trecord {revision_recorded(real)[:60]!r}")
        return 0
    if a.rerun and not fnmatch.fnmatchcase(a.rerun, a.only):
        print(f"[FAILED] the rerun {a.rerun} does not match ONLY {a.only!r}")
        return 1
    return check(a, lock, folders=a.mode == "submit")


if __name__ == "__main__":
    sys.exit(main())
