"""The symbol test's corrected read-out, run because the hand audit (analysis/sym_audit_rates.txt) found Qwen3-1.7B near's
wrongly-unread rate over the 2% line fixed before the draw (sym_audit.py's rule). Written after the audit, before this read-out
was run. Every reply the locked read-out left unread is read again by the audit's own definition: seven letters and nothing else,
in any spelling (spaced in any way or not, full-width, upper case). Nothing the locked read-out read is changed. The patched files
go through the locked reader, analysis/sym_read.py, unchanged; its verdicts are printed beside the judged ones (analysis/sym_read.txt),
which stay the ones the paper reports.

Usage (from local/icml2027): python3 -I analysis/sym_read_corrected.py      (writes data/symtest-corrected/ and analysis/sym_read_corrected.txt)
"""
import json
import os
import subprocess
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, DST = os.path.join(HERE, "..", "data", "symtest"), os.path.join(HERE, "..", "data", "symtest-corrected")
LOCK, L = "ba06b4b2763d4a349735dd45d5429454d0f3090b", 7


def reread(reply):
    line = unicodedata.normalize("NFKC", reply or "").strip().split("\n")[0].strip().strip("`'\"[]().")
    s = "".join(ch for ch in line if not ch.isspace() and ch not in ",'\"")
    return list(s.lower()) if len(s) == L and s.isascii() and s.isalpha() else None


def main():
    os.makedirs(DST, exist_ok=True)
    for f in sorted(os.listdir(SRC)):
        rows, n_un, n_new = [json.loads(x) for x in open(os.path.join(SRC, f))], 0, 0
        for r in rows:
            if "got" in r and r["got"] is None:
                n_un += 1
                g = reread(r.get("reply"))
                if g is not None:
                    r["got"], n_new = g, n_new + 1
        with open(os.path.join(DST, f), "w") as o:
            o.write("".join(json.dumps(r) + "\n" for r in rows))
        print(f"{f}: {n_new} of {n_un} unread replies now read", file=sys.stderr)
    out = subprocess.run([sys.executable, "-I", os.path.join(HERE, "sym_read.py"), LOCK,
                          *[os.path.join(DST, f) for f in sorted(os.listdir(DST))]], capture_output=True, text=True, check=True)
    open(os.path.join(HERE, "sym_read_corrected.txt"), "w").write(out.stdout)


if __name__ == "__main__":
    main()
