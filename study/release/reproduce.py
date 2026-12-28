"""Rerun every reader on the stored raw data and compare its output with the stored one. Standard library only; no GPU.

Usage: python3 -I reproduce.py [NAME ...]      (names: the keys of commands.json; all by default)
"""
import difflib
import glob
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
commands = json.loads((ROOT / "commands.json").read_text())
JSON_CHECKS = {"v2_heldout_audit", "robustness_package"}
REL = ROOT / "code/release"
if not (REL / ".git").exists():      # some readers read the released study at its tag: make that tag here
    git = ["git", "-C", str(REL), "-c", "user.name=anonymous", "-c", "user.email=anonymous@example.invalid", "-c", "commit.gpgsign=false",
           "-c", "core.hooksPath=/dev/null", "-c", "core.autocrlf=false"]
    for a in (["init", "-q"], ["add", "-A", "-f"], ["commit", "-q", "-m", "release"], ["tag", "v0.1.0"]):
        subprocess.run([*git, *a], check=True)


def clean(t):      # the tag made here has another commit id, and anonymised files have other md5s
    return re.sub(r"\bmd5 [0-9a-f]{32}\b", "md5", re.sub(r"\b[0-9a-f]{40}\b", "[withheld]", t)).strip()


bad = 0
for name in sys.argv[1:] or commands:
    args = [x for a in commands[name] for x in (sorted(glob.glob(a)) if "*" in a else [a])]
    t = time.time()
    checked_json = ROOT / "analysis" / (name + ".json")
    expected_json = checked_json.read_bytes() if name in JSON_CHECKS else None
    run = subprocess.run([sys.executable, "-I", "-B", *args], capture_output=True, text=True)
    want = (ROOT / "analysis" / (name + ".txt")).read_text()
    same = run.returncode == 0 and clean(run.stdout) == clean(want)
    if name in JSON_CHECKS:
        same = same and checked_json.is_file() and checked_json.read_bytes() == expected_json
    bad += not same
    print(f"{'same  ' if same else 'DIFFERS'} {name}  ({time.time() - t:.0f} s)", flush=True)
    if not same:
        print("   ", (run.stderr.strip().splitlines() or ["no error"])[-1][:200])
        d = [x for x in difflib.unified_diff(want.splitlines(), run.stdout.splitlines(), "stored", "rerun", n=0, lineterm="")]
        print("\n".join("    " + x[:200] for x in d[2:8]))
print(f"{len(sys.argv[1:] or commands) - bad} the same, {bad} not")
sys.exit(bool(bad))
