"""Writes lock/v11-files.json for protocol v11's lock (protocol-v11.md, "Validity, reading and the lock"), modelled on v10's helper.

The sha256 of protocol-v11.md, the new code files, the knockout files and the files they import or read unchanged, from the local
files. Run at the lock, after jobs/v11_fill_hashes.sh. Refuses:
  - while jobs/v11-run.sh still has a TO_BE_FILLED_AT_LOCK or TO_BE_SET_AFTER_SCREEN line, or a hash there differs from its file;
  - while protocol-v11.md still says DRAFT;
  - if a file imported unchanged differs from an earlier lock (lock/v7-files.json to lock/v10-files.json);
  - if a screen's committed reader output (analysis/v11_screen_f1.txt, and f2, f3 if run; _g.txt, unless G is locked out at its stop
    date; _e.txt) is missing, names a job script sha256 other than the file's now, or was read by another v11_read.py (the screens
    must have run the locked scripts and reader; after the screens only lock/v11-picks.json and the run script's task lists change);
  - if lock/v11-picks.json's F, G, E or M_CAL_SHA differ from the screens' picks lines and the calibration files, or the run script's
    judged task list from the picks;
  - if part M's calibration files (lock/v11-node/M-cal-q8.jsonl and M-cal-falcon.jsonl, committed before the lock) are missing,
    have no done line or no selection row, or their models-NAME.sha256 (committed beside them) names another heads11.py;
  - and over an existing lock/v11-files.json.

    python3 -I local/icml2027/jobs/v11_lock_json.py
"""
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

D = Path(__file__).resolve().parent.parent
OUT = D / "lock" / "v11-files.json"
NEW = ["protocol-v11.md", "jobs/think_v11.py", "jobs/heads11.py", "jobs/popqa11.py", "analysis/v11_read.py",
       "jobs/v11-run.sh", "jobs/v11-lambda-setup.sh", "jobs/v11_fill_hashes.sh", "jobs/v11_lock_json.py",
       "lock/v11-node/Falcon3-7B-Instruct-knockout.jsonl.gz"]
PKG = ("__init__", "audit", "lm", "models", "problems", "induction")
IMPORTED = ["jobs/think_screen.py", "jobs/think_pilot.py", "jobs/think_long2.py", "jobs/order_pilot.py", "analysis/v10_read.py",
            "analysis/v9_read.py", "analysis/v8_read.py", "lock/v3-node/pilot_vllm.py", "lock/v9-node/Qwen3-8B-knockout.jsonl.gz"] \
    + [f"lock/v9-node/{m}.py" for m in PKG]
NODE = {"src/empty_trap/pilot_vllm.py": "lock/v3-node/pilot_vllm.py", **{f"src/empty_trap/{m}.py": f"lock/v9-node/{m}.py" for m in PKG}}
RUNS = ["jobs/v11-run.sh"]  # the Lambda node's run script (v11 runs on Lambda; the Explorer sbatch files are not used)
SCREENS = {"f": "jobs/think_v11.py", "g": "jobs/think_v11.py", "e": "jobs/popqa11.py"}  # by the stage's first letter
CALIB = ["lock/v11-node/M-cal-q8.jsonl", "lock/v11-node/M-cal-falcon.jsonl"]
DATA = {"aime_1983_2024.csv": "959358884aa93b30b8d85ecb80fd8b577014498c08f7569faf88f675cc3fb9f4",
        "popqa/test.tsv": "9a5227f41bff0e4c331d4a774d946b12f95307892b58f860a9606ef356e6089b"}
MODELS = {  # the release v0.1.0's src/empty_trap/models.py pins and the earlier protocols' (analysis/model_revisions.txt);
    # the four reasoning models new to v11's judged parts are pinned at the lock from their folders' recorded revisions
    "Qwen3-8B": "b968826d9c46dd6066d109eabc6255188de91218",
    "Qwen3-4B": "1cfa9a7208912126459214e8b04321603b3df60c",
    "Falcon3-7B-Instruct": "1e57a0ecd176c7c139f289c60a74e57f887c3dfb",
    "Llama-3.1-8B-Instruct": "0e9e39f249a16976918f6564b8830bc894c89659",
    "OLMo-2-7B-Instruct": "470b1fba1ae01581f270116362ee4aa1b97f4c84",
    "Mistral-7B-Instruct-v0.3": "c170c708c41dac9275d15a8fff4eca08d52bab71",
    "granite-3.3-8b-instruct": "51dd4bc2ade4059a6bd87649d68aa11e4fb2529b",
    "Qwen3-1.7B": "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e",
    "SmolLM3-3B": "a07cc9a04f16550a088caea529712d1d335b0ac1",
    "gpt-oss-20b": "6cee5e81ee83917806bbde320786a8fb61efebee",
}


def sha(rel):
    return hashlib.sha256((D / rel).read_bytes()).hexdigest()


PICKS = "lock/v11-picks.json"
G_STOP = "2026-12-24 12:00 US Eastern"


def screen_text(part, optional=False):
    rel = f"analysis/v11_screen_{part}.txt"
    if not (D / rel).is_file():
        if optional:
            return None
        sys.exit(f"{rel} missing: commit the screen's reader output before the lock")
    text = (D / rel).read_text()
    script = SCREENS[part[0]]
    got = set(re.findall(rf"^\s*code ([0-9a-f]{{64}}) {re.escape(script)}$", text, re.M))
    if got != {sha(script)}:
        sys.exit(f"{rel}: the screen ran {script} {sorted(got)}, not the file to be locked ({sha(script)}): rerun the screen")
    rd = re.search(r"^v11_read\.py sha256 ([0-9a-f]{64})", text, re.M)
    if not rd or rd.group(1) != sha("analysis/v11_read.py"):
        sys.exit(f"{rel}: read by another v11_read.py than the one to be locked (the picks go in {PICKS}, not in the reader)")
    return text


def picks_line(text, label):
    m = re.search(rf"^{label} picks .*?: (.*)$", text, re.M)
    if not m:
        sys.exit(f"the {label} screen's output has no picks line")
    s = m.group(1).split("  ")[0].strip()
    return json.loads(s) if s.startswith("{") else [x.strip().strip("'\"") for x in s.strip("[]").split(",") if x.strip()]


def task_models(prefix):
    text = (D / "jobs" / "v11-run.sh").read_text()
    return re.findall(rf'^  "({prefix}\S*) (\S+) ', text, re.M)


def check_picks():
    """lock/v11-picks.json against the screens' outputs (F's stages f1, then f2 and f3 if run), and the run script's judged list."""
    if not (D / PICKS).is_file():
        sys.exit(f"{PICKS} missing: write the screens' picks there")
    pk = json.loads((D / PICKS).read_text())
    st = {}
    for stage in ("f1", "f2", "f3"):
        t = screen_text(stage, optional=stage != "f1")
        if t is not None:
            st[stage] = picks_line(t, "F")
    want_f = {"Granite": st["f1"].get("Granite")}
    q = st["f1"].get("Qwen")
    if q is None and "f2" in st:
        q = st["f2"].get("Qwen")
        if q is None and "f3" in st:
            q = st["f3"].get("Qwen")
    elif q is None:
        sys.exit("Qwen3-8B is admitted at no length: run screen2 (Qwen3-4B) before the lock")
    want_f["Qwen"] = q
    norm = lambda d: {k: (list(v) if v else None) for k, v in d.items()}  # noqa: E731
    if norm(pk["F"]) != norm(want_f):
        sys.exit(f"{PICKS}'s F {pk['F']} differs from the screens' {want_f}")
    run = (D / "jobs" / "v11-run.sh").read_text()
    for fam, p in pk["F"].items():
        tag = "F-" + fam.lower()
        rows = [m for t, m in task_models(tag)]
        if p is None:
            if rows:
                sys.exit(f"{fam} is admitted at no length, but jobs/v11-run.sh still has its tasks")
            continue
        d = re.findall(rf'^  "{tag}\S* .*--digits (\S+)', run, re.M)
        if not rows or set(rows) != {p[0]} or set(d) != {str(p[1])}:
            sys.exit(f"jobs/v11-run.sh's {fam} tasks run {sorted(set(rows))} at {sorted(set(d))}, not the pick {p}")
    tg = screen_text("g", optional=True)
    if tg is None:
        if pk["G"] or not pk.get("G_not_run"):
            sys.exit(f"analysis/v11_screen_g.txt missing: G is locked out only with G [] and G_not_run naming the stop date ({G_STOP})")
    elif list(picks_line(tg, "G")) != list(pk["G"]):
        sys.exit(f"{PICKS}'s G {pk['G']} differs from the screen's")
    gm = task_models("G-")
    want_g = [(t, pk["G"][int(t.split("-")[1]) - 1]) for t, _ in gm] if len(pk["G"]) == 2 else []
    if gm != want_g or (pk["G"] and {t.split("-")[1] for t, _ in gm} != {"1", "2"}):
        sys.exit(f"jobs/v11-run.sh's part G tasks {gm} differ from the picks {pk['G']} (none if G is not run)")
    se = picks_line(screen_text("e"), "E")
    if list(se) != list(pk["E"]):
        sys.exit(f"{PICKS}'s E {pk['E']} differs from the screen's {se}")
    em = task_models("E-")
    if [m for _, m in em] != list(pk["E"]):
        sys.exit(f"jobs/v11-run.sh's part E tasks {em} differ from the picks {pk['E']}")
    cal = {"Qwen3-8B": sha("lock/v11-node/M-cal-q8.jsonl"), "Falcon3-7B-Instruct": sha("lock/v11-node/M-cal-falcon.jsonl")}
    if pk.get("M_CAL_SHA") != cal:
        sys.exit(f"{PICKS}'s M_CAL_SHA {pk.get('M_CAL_SHA')} differs from the calibration files {cal}")
    return pk


def check_calib():
    out = {}
    for rel in CALIB:
        if not (D / rel).is_file():
            sys.exit(f"{rel} missing: commit part M's calibration files before the lock")
        rows = [json.loads(x) for x in (D / rel).read_text().splitlines() if x.strip()]
        if not rows or rows[-1].get("done") != "calib" or not any("selection" in r for r in rows):
            sys.exit(f"{rel}: no done line or no selection row")
        h = D / "lock" / "v11-node" / ("models-" + Path(rel).stem + ".sha256")
        if not h.is_file() or f"code {sha('jobs/heads11.py')} jobs/heads11.py" not in h.read_text():
            sys.exit(f"{rel}: its models-*.sha256 is missing or names another heads11.py: rerun the calibration")
        out[rel] = sha(rel)
    return out


def main():
    if OUT.exists():
        sys.exit(f"{OUT} exists: not overwritten")
    missing = [r for r in NEW + IMPORTED if not (D / r).is_file()]
    if missing:
        sys.exit(f"missing: {missing}")
    for run in RUNS:
        text = (D / run).read_text()
        for mark in ("TO_BE_FILLED_AT_LOCK", "TO_BE_SET_AFTER_SCREEN"):
            if re.search(rf"^[^#]*(?<!\*){mark}(?!\*)", text, re.M):  # not the judged phase's own guard, *MARK*
                sys.exit(f"{run} still has {mark} lines")
        for h, rel in re.findall(r"^([0-9a-f]{64})  \$C/(\S+)$", text, re.M):
            if h != sha(NODE.get(rel, rel)):
                sys.exit(f"{run}'s hash of {rel} differs from the file: rerun jobs/v11_fill_hashes.sh")
    if re.search(r"^# Protocol v11 \(DRAFT", (D / "protocol-v11.md").read_text(), re.M):
        sys.exit("protocol-v11.md is still marked DRAFT")
    picks = check_picks()
    calib = check_calib()
    locked = {}
    for v in ("v7", "v8", "v9", "v10"):
        p = D / "lock" / f"{v}-files.json"
        if p.is_file():
            x = json.loads(p.read_text())
            locked.update({**x.get("files_sha256", {}), **x.get("imported_unchanged_sha256", {})})
    for r in IMPORTED:
        if r in locked and sha(r) != locked[r]:
            sys.exit(f"{r} differs from its earlier lock: protocol v11 runs it unchanged")
    out = {
        "protocol": "v11",
        "written": datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M %Z") + ", before any judged run",
        "files_sha256": {r: sha(r) for r in NEW},
        "imported_unchanged_sha256": {r: sha(r) for r in IMPORTED},
        "code": {"node_layout": "Lambda ~/code-v11: jobs/, analysis/ and lock/ as listed, src/empty_trap/pilot_vllm.py ="
                                " lock/v3-node/pilot_vllm.py, src/empty_trap/{__init__,audit,lm,models,problems,induction}.py ="
                                " lock/v9-node/<module>.py"},
        "screen_outputs_sha256": {f"analysis/v11_screen_{p}.txt": sha(f"analysis/v11_screen_{p}.txt")
                                  for p in ("f1", "f2", "f3", "g", "e") if (D / f"analysis/v11_screen_{p}.txt").is_file()},
        "picks_sha256": {PICKS: sha(PICKS)},
        "picks": picks,
        "m_calibration_sha256": calib,
        "data_sha256": DATA,
        "models": MODELS,
        "model_files": "the sha256 of each model's config.json, generation_config.json, weight index and every weight shard,"
                       " tokenizer files and chat_template.jinja (where present), the job script, and the python, vllm, torch and"
                       " transformers versions, are written by jobs/v11-run.sh to the run folder's models-NAME.sha256 before"
                       " each job; the files protocols v8 to v10 hashed must match their printed hashes",
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for k in ("files_sha256", "imported_unchanged_sha256"):
        for r, h in out[k].items():
            print(f"{h}  {r}")
    print(f"written: {OUT}")


if __name__ == "__main__":
    main()
