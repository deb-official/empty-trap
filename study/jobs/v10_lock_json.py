"""Writes lock/v10-files.json for protocol v10's lock (protocol-v10.md, "Validity, reading and the lock"), modelled on v9's helper.

The sha256 of protocol-v10.md, the new code files and the files they import or read unchanged (protocols v7 and v8's reasoning runner
and its imports, order_pilot.py, the v8 and v9 readers, v3's node copy of pilot_vllm.py and 090286d's package modules), from the local
files. Run at the lock, after jobs/v10_fill_hashes.sh. Refuses: while either sbatch script still has a TO_BE_FILLED_AT_LOCK line or
a hash there differs from its file; while protocol-v10.md still says DRAFT or analysis/v10_read.py still marks part N's families
PROVISIONAL (the screen's picks are written into both before the lock); if a file imported unchanged differs from lock/v8-files.json
or lock/v9-files.json; if analysis/v10_screen.txt (the screen's reader output, committed before the lock) is missing or names a
code_print10.py sha256 other than the file's now (the screen must have run the locked code; only N_JUDGED, N_DESCRIBED and the sbatch
task lists may change after the screen); if the reader's N_JUDGED and N_DESCRIBED differ from the screen's picks or from either
sbatch script's part N list (models and task names, in order); and over an existing lock/v10-files.json.

    python3 -I local/icml2027/jobs/v10_lock_json.py
"""
import ast
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

D = Path(__file__).resolve().parent.parent
OUT = D / "lock" / "v10-files.json"
NEW = ["protocol-v10.md", "jobs/start_test10.py", "jobs/code_print10.py", "jobs/think_v10h.py", "analysis/v10_read.py",
       "jobs/v10-explorer.sbatch", "jobs/v10-read.sbatch", "jobs/v10_fill_hashes.sh", "jobs/v10_lock_json.py"]
PKG = ("__init__", "audit", "lm", "models", "problems")
IMPORTED = ["jobs/think_v7m.py", "jobs/think_screen.py", "jobs/think_pilot.py", "jobs/order_pilot.py", "analysis/v9_read.py",
            "analysis/v8_read.py", "lock/v3-node/pilot_vllm.py"] + [f"lock/v9-node/{m}.py" for m in PKG]
NODE = {"src/empty_trap/pilot_vllm.py": "lock/v3-node/pilot_vllm.py", **{f"src/empty_trap/{m}.py": f"lock/v9-node/{m}.py" for m in PKG}}
RUNS = ["jobs/v10-explorer.sbatch", "jobs/v10-read.sbatch"]
MODELS = {  # the release v0.1.0's src/empty_trap/models.py pins; Qwen3-4B and Granite as protocols v6 to v9 (analysis/model_revisions.txt)
    "Qwen3-8B": "b968826d9c46dd6066d109eabc6255188de91218",
    "Qwen3-4B": "1cfa9a7208912126459214e8b04321603b3df60c",
    "Falcon3-7B-Instruct": "1e57a0ecd176c7c139f289c60a74e57f887c3dfb",
    "Llama-3.1-8B-Instruct": "0e9e39f249a16976918f6564b8830bc894c89659",
    "OLMo-2-7B-Instruct": "470b1fba1ae01581f270116362ee4aa1b97f4c84",
    "Mistral-7B-Instruct-v0.3": "c170c708c41dac9275d15a8fff4eca08d52bab71",
    "granite-3.3-8b-instruct": "51dd4bc2ade4059a6bd87649d68aa11e4fb2529b",
}


def sha(rel):
    return hashlib.sha256((D / rel).read_bytes()).hexdigest()


SCREEN = "analysis/v10_screen.txt"


def reader_consts():
    """N_JUDGED, N_DESCRIBED and SHORT from analysis/v10_read.py, read without importing it: its module-level assignments built
    only from literals and earlier names (the model names, then the tuples and dict made of them) are evaluated in order."""
    env = {}
    for node in ast.parse((D / "analysis" / "v10_read.py").read_text()).body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        try:
            val = eval(compile(ast.Expression(node.value), "v10_read", "eval"), {"__builtins__": {}}, dict(env))
        except Exception:
            continue
        tg = node.targets[0]
        if isinstance(tg, ast.Tuple) and all(isinstance(t, ast.Name) for t in tg.elts):
            env.update({t.id: x for t, x in zip(tg.elts, val, strict=True)})
        elif isinstance(tg, ast.Name):
            env[tg.id] = val
    return tuple(env["N_JUDGED"]), env["N_DESCRIBED"], env["SHORT"]


def check_picks(sha_code):
    """Refuses unless the screen ran this code_print10.py and the reader's and both sbatch scripts' part N lists are its picks."""
    if not (D / SCREEN).is_file():
        sys.exit(f"{SCREEN} missing: commit the screen's reader output before the lock")
    text = (D / SCREEN).read_text()
    got = set(re.findall(r"^code_print10\.py sha256 \(screen\): ([0-9a-f]{64})$", text, re.M))
    if got != {sha_code}:
        sys.exit(f"the screen ran code_print10.py {sorted(got)}, not the file to be locked ({sha_code}): rerun the screen")
    m = re.search(r"judged \[(.*?)\], described (\S+)", text)
    if not m:
        sys.exit(f"{SCREEN} has no picks line")
    s_judged = tuple(x.strip().strip("'") for x in m.group(1).split(",") if x.strip())
    s_desc = None if m.group(2) == "None" else m.group(2)
    judged, desc, short = reader_consts()
    if (judged, desc) != (s_judged, s_desc):
        sys.exit(f"analysis/v10_read.py's N_JUDGED, N_DESCRIBED {judged}, {desc} differ from the screen's picks {s_judged}, {s_desc}")
    want = list(judged) + ([desc] if desc else [])
    tasks = re.findall(r'^  "(N-\S+) (\S+) code_print10\.py (?!--screen)', (D / "jobs" / "v10-explorer.sbatch").read_text(), re.M)
    if tasks != [("N-" + short[x], x) for x in want]:
        sys.exit(f"jobs/v10-explorer.sbatch's part N tasks {tasks} differ from the picks {want}")
    names = re.search(r'^  N\) NAMES="([^"]*)"', (D / "jobs" / "v10-read.sbatch").read_text(), re.M)
    if not names or names.group(1).split() != ["N-" + short[x] for x in want]:
        sys.exit(f"jobs/v10-read.sbatch's part N names {names and names.group(1)} differ from the picks {want}")


def main():
    if OUT.exists():
        sys.exit(f"{OUT} exists: not overwritten")
    missing = [r for r in NEW + IMPORTED if not (D / r).is_file()]
    if missing:
        sys.exit(f"missing: {missing}")
    for run in RUNS:
        text = (D / run).read_text()
        if "TO_BE_FILLED_AT_LOCK" in text:
            sys.exit(f"{run} still has TO_BE_FILLED_AT_LOCK lines: run jobs/v10_fill_hashes.sh first")
        for h, rel in re.findall(r"^([0-9a-f]{64})  \$C/(\S+)$", text, re.M):
            if h != sha(NODE.get(rel, rel)):
                sys.exit(f"{run}'s hash of {rel} differs from the file: rerun jobs/v10_fill_hashes.sh")
    if re.search(r"^# Protocol v10 \(DRAFT", (D / "protocol-v10.md").read_text(), re.M):
        sys.exit("protocol-v10.md is still marked DRAFT")
    if "PROVISIONAL" in (D / "analysis" / "v10_read.py").read_text():
        sys.exit("analysis/v10_read.py still marks part N's families PROVISIONAL: write in the screen's picks first")
    check_picks(sha("jobs/code_print10.py"))
    locked = {}
    for v in ("v8", "v9"):
        x = json.loads((D / "lock" / f"{v}-files.json").read_text())
        locked.update({**x["files_sha256"], **x["imported_unchanged_sha256"]})
    for r in IMPORTED:
        if r in locked and sha(r) != locked[r]:
            sys.exit(f"{r} differs from its earlier lock: protocol v10 runs it unchanged")
    out = {
        "protocol": "v10",
        "written": datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M %Z") + ", before any judged run",
        "files_sha256": {r: sha(r) for r in NEW},
        "imported_unchanged_sha256": {r: sha(r) for r in IMPORTED},
        "code": {"node_layout": "Explorer $E/code: jobs/ and analysis/ as listed, src/empty_trap/pilot_vllm.py = lock/v3-node/pilot_vllm.py,"
                                " src/empty_trap/{__init__,audit,lm,models,problems}.py = lock/v9-node/<module>.py (090286d's files)"},
        "screen_output_sha256": {SCREEN: sha(SCREEN)},
        "models": MODELS,
        "model_files": "the sha256 of each model's config.json, generation_config.json, weight index and every weight shard,"
                       " tokenizer files and chat_template.jinja (where present), and the python, vllm, torch and transformers"
                       " versions, are written by jobs/v10-explorer.sbatch to the run folder's models-NAME.sha256 before each"
                       " job; the files protocols v8 and v9 hashed must match their printed hashes",
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for k in ("files_sha256", "imported_unchanged_sha256"):
        for r, h in out[k].items():
            print(f"{h}  {r}")
    print(f"written: {OUT}")


if __name__ == "__main__":
    main()
