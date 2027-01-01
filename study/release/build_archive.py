"""Build the anonymised copy of the pilots', the penalty study's and the symbol test's code and data (for review).

Usage (from local/icml2027): python3 -I release/build_archive.py OUTDIR      (OUTDIR must not exist)
Then, in OUTDIR: python3 -I reproduce.py      (reruns every reader and compares its output with the stored one)

Copies only what COMMANDS and KEEP name. Left out on purpose: everything made from ClashEval (its licence), protocol v2's
results (not read yet), sealed files, audit keys, logs, notes. Names, paths, commits and addresses that lead to the authors
are replaced in every text file, so file hashes differ from the locks'; the originals are kept with their hashes.
"""
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
HOME = Path.home()
CODE = {"code/penalty": HOME / "research/code/empty-trap-rlp", "code/pilots": HOME / "research/code/empty-trap-icml",
        "code/release": HOME / "research/code/empty-trap"}
CODE_KEEP = ("src", "protocol", "results", "scripts", "tests", "slurm", "pyproject.toml", "requirements.lock.txt")

COMMANDS = json.loads((HERE / "release/commands.json").read_text())   # output name -> arguments after `python3 -I`
DATA = ("ab2 audit cc cr dist e1tier1 e1tier2 e1v12 late math mg mixed mp order order2 pg ph pv-f pw rb rr signal sq sq2 sym "
        "symtest think think-long think-long2").split()
KEEP = ["protocol-sym.md", "sym-log.md", "e1-protocol-v1.1.md", "e1v12/e1-addendum-v1.2.md", "e1v12/e1v12.tsv", "e1v12/e1v12_read.py",
        "lock/sym-models.json", "jobs/sym_run.py", "jobs/sym_screen.py", "jobs/sq_pilot.py", "jobs/sq2_pilot.py", "jobs/order_pilot.py",
        "jobs/order2_pilot.py", "jobs/dist_pilot.py", "jobs/think_pilot.py", "jobs/think_long.py", "jobs/think_long2.py", "jobs/e1tier1.tsv",
        "jobs/e1tier2.tsv", "jobs/late.tsv", "jobs/mixed.tsv", "jobs/signal.tsv", "analysis/model_revisions.txt"]

SUBS = [(r"(~|/Users/\w+|/home/[\w.]+)/research/code/empty-trap-(rlp|d61|late|icml)\b", lambda m: "code/pilots" if m[2] == "icml" else "code/penalty"),
        (r"(~|/Users/\w+|/home/[\w.]+)/research/code/empty-trap\b", "code/release"),
        (r"research/code/empty-trap-(rlp|d61|late)\b", "code/penalty"),
        (r"(~|/Users/\w+)/research/drafts/empty-trap/?", ""),
        (r"/work/neu/[\w]+/mistill/models", "/models"), (r"/work/neu/\w+(/\w+)?", "/work"),
        (r"/(scratch|home|projects)/[\w.]*saharoy[\w.]*(/empty-trap)?", r"/\1/study"), (r"/projects/MLIRLab(/\w+)?", "/projects/lab"),
        (r"10\.5281/zenodo\.\d+", "[withheld]"), (r"\bcc50b46\w*|\ba3a6853\w*|\ba039735\w*|\bfbeecc9\w*|\b4903e7299fc79c97\b|\b6b9755f9\w*", "[withheld]"),
        (r"(https?://)?(www\.)?github\.com/(deb-official|debjyoti)[\w./-]*", "[withheld]"), (r"(https?://)?gist\.github[\w./-]*", "[withheld]"),
        (r"c5b98776c23d6bc3cfa9b043c992ee25", "[withheld]"),
        (r"\bba06b4b2\w*", "[withheld]"), (r"EMPTY_TRAP", "PKG"), (r"empty_trap", "pkg"), (r"(?i)empty[- ]trap", "pkg"), (r"(?i)mistill?(?!ral)\b", "other"), (r"MLIRLab", "lab"),
        (r"deb-official|deb-GB", "[withheld]"), (r"(?i)debjyoti[\w.]*( saha ?roy)?|saha ?roy[\w.]*", "[withheld]"),
        (r"\bneu\b", "site"), (r"\bp2026_0105\w*", "project"), (r"(?i)\bnortheastern\b", "[withheld]"),
        (r"\bAICR\b|\baicr\b", "cluster B"), (r"(?<![\w.])/home/[\w.-]+", "[withheld]"),
        (r"(?<![\w.])/Users/[\w.-]+", "[withheld]"), (r"\bExplorer\b", "cluster A")]
SUBS = [(re.compile(p), r) for p, r in SUBS]
LEAK = re.compile(r"(?i)empty.?trap|debjyoti|saharoy|saha roy|deb-official|northeastern|mlirlab|mistill\b|/neu/|p2026_|zenodo\.\d|/Users/|/home/|aicr|"
                  r"cl[a]ude|anthr[o]pic|\bf[a]ble\b|\b[o]pus\b|\bk[i]mi\b|clasheval\.json|hf_[A-Za-z0-9]{20}")
# names that may occur in model replies or data without leading to anyone are printed for a look, not ignored


def scrub(t):
    for p, r in SUBS:
        t = p.sub(r, t)
    return t


def put(src, dst):
    if src.suffix == ".log" or "superseded" in src.parts or src.name.startswith(".") or "__pycache__" in src.parts or ("clash" in src.name and src.name != "clash_rescore.py"):
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix == ".gz":
        dst.write_bytes(gzip.compress(scrub(gzip.decompress(src.read_bytes()).decode()).encode(), mtime=0))
        return
    try:
        text = src.read_text()
    except UnicodeDecodeError:
        print("not text, left out:", src)
        return
    if src.suffix == ".jsonl" and '"src": "clash"' in text:
        text = "".join(x for x in text.splitlines(True) if '"src": "clash"' not in x)
    dst.write_text(scrub(text))


def main(out):
    out = Path(out)
    out.mkdir(parents=True)
    tag = Path(tempfile.mkdtemp())      # the release is the tag, not the working tree
    tar = subprocess.run(["git", "-C", CODE["code/release"], "archive", "v0.1.0"], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-xf", "-", "-C", tag], input=tar, check=True)
    for name, path in CODE.items():
        files = subprocess.run(["git", "-C", path, "ls-files", *CODE_KEEP], capture_output=True, text=True, check=True).stdout.split("\n")
        if name == "code/release":
            path = tag
            files = [str(p.relative_to(tag)) for k in CODE_KEEP for p in ([tag / k] if (tag / k).is_file() else (tag / k).rglob("*")) if p.is_file()]
        for f in filter(None, files):
            if name == "code/pilots" and f.startswith("results/"):
                continue
            put(path / f, out / name / f.replace("empty_trap", "pkg").replace("empty-trap", "pkg"))
    for d in DATA:
        for f in sorted((HERE / "data" / d).rglob("*")):
            if f.is_file():
                put(f, out / f.relative_to(HERE))
    for f in KEEP:
        put(HERE / f, out / f)
    for f in (HERE / "analysis").glob("*.py"):      # readers import one another
        if not re.match(r"v2_|d4_s|d[56]\d?_|clash_(?!rescore)|heldout_clash|test_|train_controls|survey", f.name):
            put(f, out / "analysis" / f.name)
    for name in COMMANDS:
        put(HERE / "analysis" / (name + ".txt"), out / "analysis" / (name + ".txt"))
    for f in ("reproduce.py", "commands.json"):
        put(HERE / "release" / f, out / f)
    put(HERE / "release/ARCHIVE.md", out / "README.md")
    # the addendum's reader sits beside v1.1's reader and run list, and checks the reader's md5; one reader also writes a figure
    for f in ("analysis/e1_read.py", "jobs/e1tier1.tsv"):
        shutil.copy(out / f, out / "e1v12")
    f = out / "e1v12/e1v12_read.py"
    f.write_text(re.sub(r'(E1_READ_MD5 = )"\w+"', rf'\1"{hashlib.md5((out / "e1v12/e1_read.py").read_bytes()).hexdigest()}"', f.read_text()))
    f = out / "analysis/copy_curve.py"
    f.write_text(f.read_text().replace("../../../sections/generated/", ""))
    bad = 0
    for f in sorted(out.rglob("*")):
        if f.is_file():
            text = gzip.decompress(f.read_bytes()).decode() if f.suffix == ".gz" else f.read_text()
            hits = {m[0] for m in LEAK.finditer(str(f.relative_to(out)) + "\n" + text)}
            if hits:
                bad += 1
                print("LOOK", f.relative_to(out), sorted(hits)[:6])
    print("files", sum(f.is_file() for f in out.rglob("*")), "to look at", bad)


if __name__ == "__main__":
    if len(sys.argv) != 2 or Path(sys.argv[1]).exists():
        sys.exit(__doc__)
    main(sys.argv[1])
