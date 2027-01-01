"""Verify the study code without downloading raw data; optionally run reader synthetic tests.

Usage from the repository root: python3 -I study/verify_code.py [--tests]
"""
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
READERS = (
    "v3_read.py", "v4_read.py", "v4_read_fixed.py", "v5_read.py", "v6_read.py", "v7_read.py",
    "v8_read.py", "v9_read.py", "v10_read.py", "v11_read.py", "v11_read_fix1.py", "v12_read.py",
    "v2_heldout_audit.py", "robustness_package.py", "calibrated_audit.py",
)


def main(run_tests):
    checked = bad = 0
    for line in (ROOT / "manifest.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if name.startswith("data/"):
            continue
        path = ROOT / name
        checked += 1
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            bad += 1
            print("DIFFERS", name)
    print(f"code files: {checked - bad} the same, {bad} not")
    for path in [ROOT / "reproduce.py", *sorted((ROOT / "analysis").glob("*.py")), *sorted((ROOT / "jobs").glob("*.py"))]:
        try:
            compile(path.read_text(), str(path), "exec")
        except (SyntaxError, UnicodeDecodeError) as error:
            bad += 1
            print("SYNTAX", path.relative_to(ROOT), error)
    if run_tests:
        for name in READERS:
            run = subprocess.run([sys.executable, "-I", ROOT / "analysis" / name, "--test"], capture_output=True)
            if run.returncode:
                bad += 1
                print("TEST FAILED", name, run.stdout[-500:], run.stderr[-500:])
            else:
                print("TEST PASS", name)
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main("--tests" in sys.argv[1:]))
