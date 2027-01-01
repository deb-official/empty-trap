"""Rerun the study's CPU readers and compare them with the stored outputs.

Usage: python3 -I reproduce.py [--manifest] [NAME ...]
Names are the keys of commands.json; all run by default. No GPU or third-party Python package is required.
"""
import difflib
import fcntl
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ["CONTROLS_DATA"] = str(ROOT / "data/controls/runs")
commands = json.loads((ROOT / "commands.json").read_text())
JSON_CHECKS = {"v2_heldout_audit", "robustness_package"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_manifest():
    bad = 0
    for line in (ROOT / "manifest.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        path = ROOT / name
        if not path.is_file() or sha256(path) != expected:
            bad += 1
            print("DIFFERS manifest", name)
    print(f"manifest: {len((ROOT / 'manifest.sha256').read_text().splitlines()) - bad} the same, {bad} not")
    return bad


def make_release_tag():
    release = ROOT / "code/release"
    with (ROOT / ".reproduce-init.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if (release / ".git").exists():
            return
        git = [
            "git", "-C", str(release), "-c", "user.name=anonymous", "-c", "user.email=anonymous@example.invalid",
            "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "-c", "core.autocrlf=false",
        ]
        for args in (["init", "-q"], ["add", "-A", "-f"], ["commit", "-q", "-m", "release"], ["tag", "v0.1.0"]):
            subprocess.run([*git, *args], check=True)


def clean(text):
    text = re.sub(r"(?<!\S)\S*/models\.sha256", "models.sha256", text)
    text = re.sub(r"(?<!\S)\S*/lock/v11-picks\.json", "lock/v11-picks.json", text)
    text = re.sub(r"\bmd5 [0-9a-f]{32}\b", "md5", text)
    return re.sub(r"\b[0-9a-f]{40}\b", "[withheld]", text).strip()


def main(names, manifest=False):
    bad = check_manifest() if manifest else 0
    make_release_tag()
    for name in names:
        args = [item for arg in commands[name] for item in (sorted(glob.glob(arg)) if "*" in arg else [arg])]
        if name == "v12_screen":
            Path("reproduce-v12-admitted.json").unlink(missing_ok=True)
            Path("reproduce-v12-admitted.json.tmp").unlink(missing_ok=True)
        started = time.time()
        checked_json = ROOT / "analysis" / (name + ".json")
        expected_json = checked_json.read_bytes() if name in JSON_CHECKS else None
        run = subprocess.run([sys.executable, "-I", "-B", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        want = (ROOT / "analysis" / (name + ".txt")).read_text()
        if name == "v3_B":
            want = want.split("\n--- Notes added after the read", 1)[0]
        got = run.stdout
        if name.startswith("v11_screen"):
            got = re.sub(r"(lock/v11-picks\.json): [0-9a-f]{64}", r"\1: absent", got)
        expected_errors = {"v4_C_locked": "KeyError: 'p_plant'", "v11_M": "KeyError: 'set'"}
        if name in expected_errors:
            last = got.strip().splitlines()[-1] if got.strip() else ""
            same = run.returncode != 0 and last == expected_errors[name]
        else:
            same = run.returncode == 0 and clean(got) == clean(want)
        if name == "v12_screen":
            produced = Path("reproduce-v12-admitted.json")
            expected = ROOT / "data/v12/runs/admitted.json"
            same = same and produced.is_file() and produced.read_bytes() == expected.read_bytes()
        if name in JSON_CHECKS:
            same = same and checked_json.is_file() and checked_json.read_bytes() == expected_json
        bad += not same
        print(f"{'same  ' if same else 'DIFFERS'} {name}  ({time.time() - started:.0f} s)", flush=True)
        if not same:
            print("   ", (run.stdout.strip().splitlines() or ["no output"])[-1][:240])
            diff = difflib.unified_diff(want.splitlines(), run.stdout.splitlines(), "stored", "rerun", n=0, lineterm="")
            print("\n".join("    " + line[:240] for line in list(diff)[2:10]))
    print(f"{len(names) - bad} the same, {bad} not")
    return bool(bad)


if __name__ == "__main__":
    argv = sys.argv[1:]
    check = "--manifest" in argv
    argv = [arg for arg in argv if arg != "--manifest"]
    unknown = set(argv) - set(commands)
    if unknown:
        sys.exit(f"unknown readers: {sorted(unknown)}")
    sys.exit(main(argv or list(commands), check))
