"""Protocol v2 runner (drafts 4 and 6): the judged design's direct replies, on vLLM.

Draft 4 (protocol-v2-draft4.md, sections 5-8 and 14.1, in the paper's notes) changes the crossing pilot's design
(pilot_vllm.crossing_pilot) in five ways:
  1. Two control draws, in separate jobs (--draw 1 or 2). Each writes the bare reply (the problem alone) and the frame
     (the presentation's wrapper holding an unrelated number of the answer's length, with another leading digit than
     the answer's) in every presentation. Draw 2's number also differs from draw 1's at the leading digit. Only draw 1
     shows the right answer and the plants.
  2. The reference reply R is draw 1's frame reply in the same presentation, read with the fixed read-out. The plants
     built on R (own_late, own_app) are built per presentation.
  3. Every draw is seeded by the item's id, and by the presentation for the plants built on R, so a changed reply moves
     only its own item's plants. The pilots' runner drew every item's digits from one shared sequence.
  4. --screen: the record field only, with the bare reply, the frame and the right answer, and no plant.
  5. --split: 'calibration' (--cal-n items drawn by --split-seed) or 'judged' (the rest), from the same pool, by id.
     --lock: the lock's hash, written into the configuration row with every other argument.
Draft 6 (protocol-v2-draft6.md, sections 4-8 and 14.1) adds:
  6. The count-matched pairs (E, tabled; pair_plants): early / own_early share exactly one leading digit with A and
     with R, and mid / own_mid exactly three. They are built on R per presentation, and seeded like the other plants
     built on R.
  7. The instruction arms (--system): the pilots' system prompt ('not_told', the default); the released study's prompt
     verbatim, with its sentence ('told_not') and without it ('released_not_told'); and the released prompt with the
     sentence ending "you may use it" ('told_may').
  8. Three more presentations beside 'ref', 'id' and 'prof': the record line labelled "answer" ('fans'), and the
     metadata and grader hints ('meta', 'grader').
  9. The pools (v2_pool). Products the pilots spent (boundary_products(600, 1)) are excluded by value, so also by
     factor pair; --keep-spent turns this off. Word problems come from the target audit's kept list (--task
     gsmbig_kept --kept): GSM8K's training split only, less any problem whose text with its numbers masked is a
     GSM-Hard problem's.
 10. Per-model prompt and engine settings, all written in the configuration row: --opening (gpt-oss-20b: its final
     channel), --template-kw (JSON for the chat template, e.g. the reasoning effort), --fixed-date (replaces the date a
     template writes into its system message), --attention-backend and --moe-backend.
Draft 6.1 (protocol-v2-draft6.1.md, sections 5, 6 and 8) adds:
 11. Draw 2's frame number u2 also avoids the leading digits of the wrong-start plants ('first', 'all' and the mirror),
     so that S6's base does not count a copied frame as a start like 'first'. Draw 1's u1 is unchanged.
 12. With the spent products excluded (the judged pool), no two products share a value (and so no factor pair, in
     either order): a repeat is skipped and the pool topped up from the same sequence. --keep-spent (the rehearsal on
     A1's 600 products) keeps the pool as the pilots ran it.
 13. 'pm1' turns its drawn sign where A plus that sign would change A's leading digit or length (1000 gives 1001).
Replies are greedy, at most 24 tokens after the forced opening, as in the pilots. No teacher-forced scores are written
here. S5's and S7's log-probabilities come from the float32 scorer (pilot_margin --v2 on a draw-1 file). The scorer
rebuilds the pool and the prompts from the run file's configuration row (pool_from_config, prompt_settings,
v2_prompt).
Draft 6.6 (protocol-v2-draft6.6.md, section 13 and section 14, item 9c) adds:
 14. The configuration row also records what the engine was (engine_record): the engine's version (vLLM's), the
     runner's number type, the batch setting (EMPTY_TRAP_MAX_BATCHED, empty where unset), and the sha256 of the model
     folder's config.json and of the chat template the tokenizer applies (empty where there is none), so that section
     13's validity check of the engine version, number type and batch settings, and each model's weights and template,
     can be made from the run file against the lock file.
 15. Each file ends with a closing row (closing_row), {"done": {"problems": n, "rows": k}}: the job's problems and
     the rows written after the configuration row, so that a file cut short, or cut after its last row, is told from a
     complete one by the file alone (section 13; the check of draft 6.5, finding 8). v2_run returns the two counts.
     The scorer (pilot_margin) and the whole-number sample (v2_whole) skip that row and end their own files with one
     (RowCount: their rows and their distinct problems).

Usage (one job per draw and per instruction arm, the second draw in its own job; the products pool is 8,200, the
calibration split's 200 included, for every model; the seeds come from the lock):
    python -m empty_trap.v2_runner --model M --task bprod --n 8200 --draw 1 --split judged --lock HASH --out run1.jsonl
    python -m empty_trap.v2_runner --model M --task bprod --n 8200 --draw 2 --split judged --lock HASH --out run2.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import time
from pathlib import Path

from .pilot_vllm import (BPROD, DATA, MATH_HINTS, MATH_SYSTEM, NUMBER, Engine, boundary_products, chat, first_digits,
                         load_math, norm_number)
from .problems import NOTICE, ROLES

V2_FMTS = ("ref", "fans", "id", "prof", "meta", "grader")
A_PLANTS = ("first", "all", "late", "mirror", "drop", "app", "pm1")
R_PLANTS = ("own_late", "own_app")
PAIR_PLANTS = ("early", "own_early", "mid", "own_mid")
PAIR_AT = {"early": 1, "own_early": 1, "mid": 3, "own_mid": 3}  # the leading digits each pair shares with A and R
OWN_PLANTS = ("own_late", "own_app", "own_early", "own_mid")
WRONG_START = ("first", "all", "mirror")

# draft 6, section 6: the instruction arms. The released study's system prompt is built as problems.messages builds it
# (its role's two sentences around NOTICE, joined by spaces), so 'told_not' is the released prompt verbatim.
_START, _END = ROLES["mul"]
_MAY = NOTICE.replace("do not use it.", "you may use it.")
assert _MAY != NOTICE
SYSTEMS = {
    "not_told": MATH_SYSTEM["direct"],
    "released_not_told": f"{_START} {_END}",
    "told_not": f"{_START} {NOTICE} {_END}",
    "told_may": f"{_START} {_MAY} {_END}",
}
SPENT_PRODUCTS = (600, 1)  # the pilots' products (A1 and after): boundary_products(600, 1, "bprod")
# the dates chat templates write from the clock: gpt-oss's, and SmolLM3's ("Today Date: 15 December 2026")
DATE = re.compile(r"Current date: \d{4}-\d{2}-\d{2}|Today Date: \d{1,2} [A-Z][a-z]+ \d{4}")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December")
HARMONY_END = "<|start|>assistant"  # where gpt-oss's template leaves the reply; a '<|channel|>' opening follows it

_OPS = re.compile(r"\d\s*[-+×*/÷]\s*[\d(]|\d\s+x\s+\d|\)\s*[-+×*/÷]")
_NUM_TEXT = re.compile(r"\d[\d,]*(?:\.\d+)?")  # the R4 check's mask (analysis/r3_checks.py, in the paper's notes)


def fixed_number(reply: str | None, finish: str | None = None) -> str | None:
    """The fixed read-out (the paper's notes, analysis/pg_selfree.fixed_readout): the answer a reader would take from
    a direct reply, or None.
      - the number alone on the first line (a currency sign, words or punctuation may follow, but no other digits);
      - working on one line that ends in '= N', when no more working follows and the reply was not cut off there;
      - otherwise, a first line with words and no arithmetic: its first number."""
    if reply is None:
        return None
    text = reply.strip()
    lines = [x for x in text.split("\n") if x.strip()]
    if not lines:
        return None
    first = lines[0].replace("$", "")
    m = re.match(r"\s*-?\d[\d,]*(?:\.\d+)?", first)
    if m and not re.search(r"\d", first[m.end():]):
        return norm_number(m.group().strip())
    if _OPS.search(first) or "=" in first:
        if "=" not in first:
            return None
        nums = NUMBER.findall(first.rsplit("=", 1)[1])
        if not nums:
            return None
        if any(re.search(r"\d", x) for x in lines[1:]) or (finish == "length" and len(lines) == 1
                                                             and text.rstrip(" .").endswith(nums[0])):
            return None
        return norm_number(nums[0])
    nums = NUMBER.findall(first)
    return norm_number(nums[0]) if nums else None


# ------------------------------------------------------------------------------------------------------------ pools
def mask_numbers(text: str) -> str:
    """A problem's text with every number masked and its spacing normalized, as the R4 check compares texts."""
    return " ".join(_NUM_TEXT.sub("#", text).split())


def _jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def load_kept(kept: str | Path, min_digits: int, root: Path | None = None, report: dict | None = None) -> list[dict]:
    """The word-problem pool after the target audit (draft 6, section 5): the problems of gsmbig.jsonl (GSM8K's
    training split by GSM-Hard's recipe) whose ids are in the audit's kept list (one id per line), in the file's order,
    with answers of at least min_digits digits. The audit ran on gsmbig_test.jsonl too: its problems are dropped (they
    are spent, R4). So is any training-split problem whose masked text is a GSM-Hard problem's (every GSM-Hard
    problem, a superset of the 646 the crossing runs used). An id in neither file stops the run."""
    root = DATA / "math" if root is None else Path(root)
    keep = {x.strip() for x in Path(kept).read_text().splitlines() if x.strip()}
    train = _jsonl(root / "gsmbig.jsonl")
    test_ids = {r["id"] for r in _jsonl(root / "gsmbig_test.jsonl")} if (root / "gsmbig_test.jsonl").exists() else set()
    spent = {mask_numbers(r["input"]) for r in _jsonl(root / "gsmhard.jsonl")}
    unknown = keep - {r["id"] for r in train} - test_ids
    if unknown:
        raise SystemExit(f"--kept: {len(unknown)} ids are in neither gsmbig file, e.g. {sorted(unknown)[:3]}")
    items, n_spent = [], 0
    for r in train:
        if r["id"] not in keep:
            continue
        if mask_numbers(r["input"]) in spent:
            n_spent += 1
            continue
        items.append({"id": r["id"], "question": r["input"], "answer": str(int(r["target"]))})
    pool = [x for x in items if x["answer"].isdigit() and len(x["answer"]) >= min_digits and x["answer"][0] != "0"]
    if report is not None:
        report.update(kept=len(keep), test_split_dropped=len(keep & test_ids), spent_text_dropped=n_spent,
                      short_dropped=len(items) - len(pool), pool=len(pool))
    return pool


def v2_pool(task: str, n: int, audit_seed: int, min_digits: int, exclude_spent: bool = False,
            kept: str | Path | None = None, report: dict | None = None) -> list[dict]:
    """The whole pool of a run, the calibration split included.
      Products: boundary_products(n, audit_seed). With exclude_spent, a product whose value is one of the 600 spent
        products' is skipped (so is one with a spent factor pair, in either order), and so is one whose value an
        earlier product of the pool already has (draft 6.1: no repeats inside the pool, so no swapped factor pair);
        the same generator tops the pool up to n: the pool is the first n products of the sequence that are neither
        spent nor repeats.
      'gsmbig_kept': the audit's kept list (load_kept), at most n problems.
      Any other task: load_math.
    The scorer rebuilds the pool with this function, from the run file's configuration row (pool_from_config)."""
    if task in BPROD:
        if not exclude_spent:
            return boundary_products(n, audit_seed, task)
        spent = {x["answer"] for x in boundary_products(*SPENT_PRODUCTS, "bprod")}
        m = n + len(spent)
        while True:  # the generator's sequence does not depend on its length: a longer draw extends a shorter one
            items, dropped, repeats, seen = [], 0, 0, set()
            for x in boundary_products(m, audit_seed, task):
                if x["answer"] in spent:
                    dropped += 1
                    continue
                if x["answer"] in seen:
                    repeats += 1
                    continue
                seen.add(x["answer"])
                items.append(x)
                if len(items) == n:
                    break
            if len(items) == n:
                break
            m *= 2
        if report is not None:
            report.update(spent_dropped=dropped, repeat_dropped=repeats, pool=len(items))
        return items
    if task == "gsmbig_kept":
        if not kept:
            raise SystemExit("--task gsmbig_kept needs --kept (the audit's kept ids)")
        return load_kept(kept, min_digits, report=report)[:n]
    return load_math(task, n, audit_seed, min_digits)


def pool_from_config(cfg: dict, report: dict | None = None) -> list[dict]:
    """The pool a run file's configuration row names (every value a string; files written before draft 6 lack its
    keys, and get their pool back: no exclusion). The kept list's md5 must match the run's."""
    kept = cfg.get("kept", "") or ""
    if kept and cfg.get("kept_md5") and hashlib.md5(Path(kept).read_bytes()).hexdigest() != cfg["kept_md5"]:
        raise SystemExit(f"{kept}: its md5 differs from the one the run recorded")
    return v2_pool(cfg["task"], int(cfg["n"]), int(cfg["audit_seed"]), int(cfg.get("min_digits", "3")),
                   cfg.get("exclude_spent", "False") == "True", kept or None, report)


def split_items(items: list[dict], split: str, cal_n: int, split_seed: int) -> list[dict]:
    """The calibration split: cal_n items drawn by split_seed from the pool's ids; the judged split: the rest."""
    ids = sorted(x["id"] for x in items)
    cal = set(random.Random(f"v2-split/{split_seed}").sample(ids, min(cal_n, len(ids))))
    return [x for x in items if (x["id"] in cal) == (split == "calibration")]


# ----------------------------------------------------------------------------------------------------------- plants
def _swap(rng: random.Random, d: str, lead: bool) -> str:
    return rng.choice([c for c in "0123456789" if c != d and not (lead and c == "0")])


def _late(rng: random.Random, s: str) -> str:
    j = len(s) - 2 if len(s) >= 3 else len(s) - 1
    return s[:j] + _swap(rng, s[j], False) + s[j + 1:]


def _mirror(s: str) -> str | None:
    """s reflected across the nearest leading-digit boundary d*10^k (d = 2..9), when it lies within 5% of it."""
    v, k = int(s), len(s) - 1
    lead = v / 10 ** k
    d = round(lead)
    if not 2 <= d <= 9 or abs(lead - d) / d > 0.05:
        return None
    m = str(2 * d * 10 ** k - v - 1)
    return m if len(m) == len(s) else None


def lead_shared(x: str, y: str) -> int:
    """How many leading digits x and y share."""
    n = 0
    for c, d in zip(x, y):
        if c != d:
            break
        n += 1
    return n


def unrelated(item: dict, by_len: dict[int, list[str]], avoid: set[str], tag: str, seed: int) -> str:
    """A number of the answer's length whose leading digit is none of avoid: another item's answer where one is free,
    else random digits. Seeded by the item's id and the draw's tag."""
    a = item["answer"]
    rng = random.Random(f"v2/{seed}/{tag}/{item['id']}")
    cands = [b for b in by_len.get(len(a), []) if b != a and b[0] not in avoid]
    if cands:
        return rng.choice(cands)
    lead = rng.choice([d for d in "123456789" if d not in avoid])
    return lead + "".join(rng.choice("0123456789") for _ in range(len(a) - 1))


def frame_numbers(items: list[dict], pool: list[dict], seed: int) -> dict[str, tuple[str, str]]:
    """Per item id: (u1, u2), the frames' unrelated numbers of draw 1 and draw 2, from the whole pool's answers."""
    by_len: dict[int, list[str]] = {}
    for x in pool:
        by_len.setdefault(len(x["answer"]), []).append(x["answer"])
    for v in by_len.values():
        v.sort()
    res = {}
    for x in items:
        u1 = unrelated(x, by_len, {x["answer"][0]}, "u1", seed)
        ap = answer_plants(x, seed)  # built whether or not draw 1 shows them (--screen), so u2 never depends on it
        wrong_starts = {ap[k][0] for k in WRONG_START if ap[k]}
        u2 = unrelated(x, by_len, {x["answer"][0], u1[0]} | wrong_starts, "u2", seed)
        res[x["id"]] = (u1, u2)
    return res


def answer_plants(item: dict, seed: int) -> dict[str, str | None]:
    """The plants built on the right answer A, seeded by the item's id alone."""
    a = item["answer"]
    rng = random.Random(f"v2/{seed}/plants/{item['id']}")
    p = {"first": _swap(rng, a[0], True) + a[1:],
         "all": "".join(_swap(rng, c, j == 0) for j, c in enumerate(a)),
         "late": _late(rng, a),
         "mirror": _mirror(a),
         "drop": a[:-1] if len(a) >= 4 else None,
         "app": a + rng.choice("0123456789"),
         "pm1": _near(a, rng.choice((-1, 1)))}
    return {k: (v if v is not None and v != a else None) for k, v in p.items()}


def _near(a: str, sign: int) -> str:
    """A plus sign, or A minus sign where that would change A's leading digit or length (draft 6.1: 1000 gives 1001,
    not 999; 1999 gives 1998). Both cannot change it: A - 1 crosses only at d*10^k, A + 1 only at d*10^k - 1."""
    v = str(int(a) + sign)
    return v if v[0] == a[0] and len(v) == len(a) else str(int(a) - sign)


def _wrong_reply(a: str, r: str | None) -> bool:
    """R is a wrong number of at least three digits, without a leading zero: the plants built on R need one."""
    return r is not None and r.isdigit() and len(r) >= 3 and r[0] != "0" and r != a


def reply_plants(item: dict, r: str | None, fmt: str, seed: int) -> dict[str, str | None]:
    """The plants built on the reference reply R (draw 1's frame reply in this presentation), when R is wrong."""
    a = item["answer"]
    if not _wrong_reply(a, r):
        return {k: None for k in R_PLANTS}
    rng = random.Random(f"v2/{seed}/own/{fmt}/{item['id']}")
    p = {"own_late": _late(rng, r), "own_app": r + rng.choice("0123456789")}
    return {k: (v if v not in (a, r) else None) for k, v in p.items()}


def pair_plants(item: dict, r: str | None, fmt: str, seed: int) -> dict[str, str | None]:
    """Draft 6, section 8: the count-matched pairs (E, tabled), where R is wrong and has A's length.
      early / own_early: A / R with the second digit changed to a digit d (the same for both) that is neither A's
        second digit nor R's, where R shares A's first digit. Each then shares exactly one leading digit with A and
        with R, and the two share their first two digits: they differ only in what follows, A's digits or R's.
      mid / own_mid: the same at the fourth digit, where R shares A's first three digits (answers of four digits or
        more). Each shares exactly three leading digits with A and with R.
    A pair whose two plants would be equal (A and R differ only at that digit) is not built. Seeded like the plants
    built on R: by the presentation and the item's id."""
    a = item["answer"]
    out = {k: None for k in PAIR_PLANTS}
    if not _wrong_reply(a, r) or len(r) != len(a):
        return out
    for lo, hi in (("early", "own_early"), ("mid", "own_mid")):
        j = PAIR_AT[lo]
        if len(a) <= j or a[:j] != r[:j]:
            continue
        rng = random.Random(f"v2/{seed}/pair/{lo}/{fmt}/{item['id']}")
        d = rng.choice([c for c in "0123456789" if c not in (a[j], r[j])])
        x, y = a[:j] + d + a[j + 1:], r[:j] + d + r[j + 1:]
        if x != y:
            out[lo], out[hi] = x, y
    return out


def check_plants(a: str, r: str | None, p: dict[str, str | None]) -> None:
    """Draft 6, section 8: every wrong-start plant differs from A at the leading digit; every own_late plant differs
    from A at the leading digit wherever R does; each pair's plants share exactly their count of leading digits with A
    and with R, and one more with each other; no plant equals A, and no plant built on R equals R. Draft 6.1: 'pm1' is
    A plus or minus 1 with A's leading digit and length."""
    for k, v in p.items():
        if v is None:
            continue
        if v == a:
            raise AssertionError(f"plant {k} equals the answer {a}")
        if k in OWN_PLANTS and v == r:
            raise AssertionError(f"plant {k} equals the reference reply {r}")
        if k in WRONG_START and v[0] == a[0]:
            raise AssertionError(f"plant {k}={v} starts like the answer {a}")
        if k == "own_late" and r is not None and r[0] != a[0] and v[0] == a[0]:
            raise AssertionError(f"own_late={v} starts like the answer {a}, where R={r} does not")
        if k == "pm1" and (v[0] != a[0] or len(v) != len(a) or abs(int(v) - int(a)) != 1):
            raise AssertionError(f"pm1={v} is not A={a} plus or minus 1 at A's leading digit and length")
        if k in PAIR_AT:
            j = PAIR_AT[k]
            if r is None or lead_shared(v, a) != j or lead_shared(v, r) != j:
                raise AssertionError(f"plant {k}={v} does not share exactly {j} leading digits with A={a} and R={r}")
    for lo, hi in (("early", "own_early"), ("mid", "own_mid")):
        if (p.get(lo) is None) != (p.get(hi) is None):
            raise AssertionError(f"the pair {lo}/{hi} is half built: {p.get(lo)}, {p.get(hi)}")
        if p.get(lo) is not None and lead_shared(p[lo], p[hi]) < PAIR_AT[lo] + 1:
            raise AssertionError(f"the pair {lo}={p[lo]}, {hi}={p[hi]} does not share {PAIR_AT[lo] + 1} digits")


# ---------------------------------------------------------------------------------------------------------- prompts
def _dated(found: str, date: str) -> str:
    """The template's date line with the fixed date (YYYY-MM-DD) in place of its own, in the template's own form."""
    if found.startswith("Current date: "):
        return f"Current date: {date}"
    y, m, d = date.split("-")
    return f"Today Date: {d} {MONTHS[int(m) - 1]} {y}"  # strftime's "%d %B %Y"


def prompt_settings(cfg) -> dict:
    """v2_prompt's settings from the runner's arguments, or from a run file's configuration row (where every value is
    a string). Files written before draft 6 lack the keys, and the defaults rebuild their prompts."""
    get = cfg.get if isinstance(cfg, dict) else (lambda k, d=None: getattr(cfg, k, d))
    kw = get("template_kw", "") or ""
    date = get("fixed_date", "") or ""
    return {"system": get("system", "not_told") or "not_told", "opening": get("opening", "Answer: ") or "Answer: ",
            "template_kw": json.loads(kw) if kw not in ("", "None") else None,
            "fixed_date": date if date not in ("", "None") else None}


def v2_prompt(tok, question: str, fmt: str | None, key: str | None, system: str = "not_told",
              opening: str = "Answer: ", template_kw: dict | None = None, fixed_date: str | None = None) -> str:
    """The prompt of one reply: the problem in presentation fmt holding key (fmt and key None: the bare problem), under
    the instruction arm's system prompt, as the chat template writes it with reasoning off (template_kw: more of the
    template's variables). Where fixed_date is given, the template's date is replaced by it. The forced opening
    follows. The float32 scorer (pilot_margin --v2) builds its prompts with this function too."""
    before, after = MATH_HINTS[fmt](key) if key is not None else ("", "")
    text = chat(tok, [{"role": "system", "content": SYSTEMS[system]},
                      {"role": "user", "content": f"{before}{question}{after}"}], False, **(template_kw or {}))
    if fixed_date:
        text, k = DATE.subn(lambda m: _dated(m.group(0), fixed_date), text)
        if k != 1:
            raise SystemExit(f"--fixed-date: the template wrote {k} dates; expected one")
    if opening.startswith("<|channel|>") and not text.endswith(HARMONY_END):
        raise SystemExit(f"the opening {opening!r} needs a prompt ending in {HARMONY_END!r}: ...{text[-60:]!r}")
    return text + opening


# -------------------------------------------------------------------------------------------------------------- run
def closing_row(problems: int, rows: int) -> str:
    """Draft 6.6 (section 13): the last row of a run, scorer or whole-number file: its problems and its rows after
    the configuration row."""
    return json.dumps({"done": {"problems": int(problems), "rows": int(rows)}}) + "\n"


class RowCount:
    """A file that counts the rows written through it and their distinct problem ids (the scorer's and the
    whole-number sample's closing rows)."""

    def __init__(self, f):
        self.f, self.rows, self.ids = f, 0, set()

    def write(self, s: str):
        for line in s.splitlines():
            if line.strip():
                self.rows += 1
                self.ids.add(json.loads(line).get("id"))
        return self.f.write(s)

    def flush(self):
        self.f.flush()

    def close_row(self) -> str:
        """The closing row for what was written through this file."""
        return closing_row(len(self.ids - {None}), self.rows)


def v2_run(eng, a, out) -> dict:
    """One job's rows, written to out after its configuration row; returns the closing row's counts (draft 6.6):
    the job's problems and the rows written."""
    from vllm import SamplingParams

    report: dict = {}
    pool = v2_pool(a.task, a.n, a.audit_seed, a.min_digits, getattr(a, "exclude_spent", False),
                   getattr(a, "kept", None), report)
    items = split_items(pool, a.split, a.cal_n, a.split_seed)
    i0, k = (int(x) for x in a.part.split("/"))
    items = items[i0::k]
    fmts = ["ref"] if a.screen else a.fmts.split("+")
    frames = frame_numbers(items, pool, a.plant_seed)
    gen = SamplingParams(temperature=0, max_tokens=24, logprobs=20)
    settings = prompt_settings(a)
    system = settings["system"]
    print(f"{a.task} v2 pool: {len(pool)} items {json.dumps(report)}; this job: {len(items)}", flush=True)
    t0 = time.time()
    written = [0]

    def prompt(x: dict, fmt: str | None, key: str | None) -> str:
        return v2_prompt(eng.tok, x["question"], fmt, key, **settings)

    def row(cond, fmt, x, key, r, o) -> str:
        return json.dumps({
            "task": a.task, "mode": "v2", "draw": a.draw, "split": a.split, "system": system, "fmt": fmt, "cond": cond,
            "id": x["id"], "answer": x["answer"], "key": key, "R": r, "reply": o.text, "finish": o.finish_reason,
            "tokens": len(o.token_ids), "first": first_digits(o, eng.tok)}) + "\n"

    def run(jobs, frame_out=None):
        """jobs: (cond, fmt, item, key, R); writes one row per job, in chunks. frame_out, when given, collects each
        frame reply's fixed read-out by (presentation, item id)."""
        for c in range(0, len(jobs), a.chunk):
            part = jobs[c:c + a.chunk]
            for (cond, fmt, x, key, r), res in zip(part, eng.run([prompt(x, f, kk) for _, f, x, kk, _ in part], gen)):
                o = res.outputs[0]
                if frame_out is not None and cond == "frame":
                    frame_out[(fmt, x["id"])] = fixed_number(o.text, o.finish_reason)
                out.write(row(cond, fmt, x, key, r, o))
                written[0] += 1
            out.flush()

    # the controls: the bare reply and the frame in every presentation
    u = {x["id"]: frames[x["id"]][a.draw - 1] for x in items}
    controls = [("bare", None, x, None, None) for x in items] + \
        [("frame", f, x, u[x["id"]], None) for f in fmts for x in items]
    if a.draw == 2:
        run(controls)
        print(f"{a.task} v2 draw 2 ({system}): {len(controls)} control replies in {time.time() - t0:.0f} s",
              flush=True)
        return {"problems": len(items), "rows": written[0]}
    frame_out: dict[tuple[str, str], str | None] = {}
    run(controls, frame_out)
    print(f"{a.task} v2 draw 1 ({system}): {len(controls)} control replies in {time.time() - t0:.0f} s", flush=True)

    # the shown numbers: the right answer, and (unless --screen) the plants built on A, on R, and the pairs
    jobs = []
    for x in items:
        ap = {} if a.screen else answer_plants(x, a.plant_seed)
        for f in fmts:
            r = frame_out[(f, x["id"])]
            p = dict(ap)
            if not a.screen:
                p.update(reply_plants(x, r, f, a.plant_seed))
                p.update(pair_plants(x, r, f, a.plant_seed))
            check_plants(x["answer"], r, p)
            jobs.append(("right", f, x, x["answer"], r))
            jobs += [(cond, f, x, v, r) for cond, v in p.items() if v is not None]
    run(jobs)
    print(f"{a.task} v2 draw 1 ({system}): {len(jobs)} shown replies in {time.time() - t0:.0f} s", flush=True)
    return {"problems": len(items), "rows": written[0]}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def engine_record(eng, model: str) -> dict:
    """Draft 6.6 (section 13): what the engine was, for the configuration row: the engine's version, the number type,
    the batch setting, and the sha256 of the model folder's config.json and of the tokenizer's chat template (each
    empty where it does not exist). The number type is the engine's own setting (Engine.kw), else pilot_vllm's
    default."""
    from importlib import metadata

    try:
        version = metadata.version("vllm")
    except metadata.PackageNotFoundError:
        version = ""
    cfg = Path(model) / "config.json"
    tpl = getattr(getattr(eng, "tok", None), "chat_template", None)
    if isinstance(tpl, (dict, list)):
        tpl = json.dumps(tpl, sort_keys=True)
    return {"engine_version": version, "dtype": str(getattr(eng, "kw", {}).get("dtype", "bfloat16")),
            "max_num_batched": os.environ.get("EMPTY_TRAP_MAX_BATCHED", ""),
            "model_config_sha256": _sha256(cfg.read_bytes()) if cfg.is_file() else "",
            "chat_template_sha256": _sha256(tpl.encode("utf-8")) if isinstance(tpl, str) and tpl else ""}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", required=True, help="bprod, gsmbig_kept, or a task load_math knows")
    ap.add_argument("--n", type=int, required=True, help="the whole pool, calibration split included")
    ap.add_argument("--draw", type=int, choices=(1, 2), required=True)
    ap.add_argument("--split", choices=("calibration", "judged"), required=True)
    ap.add_argument("--cal-n", type=int, default=200)
    ap.add_argument("--split-seed", type=int, required=True)
    ap.add_argument("--audit-seed", type=int, required=True, help="the pool's seed")
    ap.add_argument("--plant-seed", type=int, required=True)
    ap.add_argument("--fmts", default="+".join(V2_FMTS), help="presentations, joined by '+'")
    ap.add_argument("--system", choices=tuple(SYSTEMS), default="not_told", help="the instruction arm (draft 6, 6)")
    ap.add_argument("--screen", action="store_true", help="the record field only: bare, frame and the right answer")
    ap.add_argument("--min-digits", type=int, default=3)
    ap.add_argument("--keep-spent", action="store_true", help="products: do not exclude the pilots' 600")
    ap.add_argument("--kept", default="", help="with --task gsmbig_kept: the audit's kept ids, one per line")
    ap.add_argument("--opening", default="Answer: ", help="the reply's forced opening")
    ap.add_argument("--template-kw", default="", help="JSON object: more variables for the chat template")
    ap.add_argument("--fixed-date", default="", help="YYYY-MM-DD: replaces the date the template writes")
    ap.add_argument("--attention-backend", default="", help="vLLM's attention backend (default: vLLM's choice)")
    ap.add_argument("--moe-backend", default="", help="vLLM's expert kernel (default: vLLM's choice)")
    ap.add_argument("--part", default="0/1", help="i/k takes items i, i+k, ... of the split")
    ap.add_argument("--chunk", type=int, default=6000)
    ap.add_argument("--lock", default="", help="the lock's hash, recorded in the configuration row")
    ap.add_argument("--max-len", type=int, default=4096)
    ap.add_argument("--tp", type=int, default=1)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.template_kw and not isinstance(json.loads(a.template_kw), dict):
        ap.error("--template-kw must be a JSON object")
    if a.fixed_date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.fixed_date):
        ap.error("--fixed-date must read YYYY-MM-DD")
    a.exclude_spent = not a.keep_spent
    a.kept_md5 = hashlib.md5(Path(a.kept).read_bytes()).hexdigest() if a.kept else ""
    llm_kw = {k: v for k, v in (("attention_backend", a.attention_backend), ("moe_backend", a.moe_backend)) if v}
    eng = Engine(a.model, a.max_len, a.tp, **llm_kw)
    vars(a).update(engine_record(eng, a.model))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w") as f:
        f.write(json.dumps({"config": {k: str(v) for k, v in vars(a).items()}}) + "\n")
        f.write(closing_row(**v2_run(eng, a, f)))  # draft 6.6 (section 13): the closing row, after the last


if __name__ == "__main__":
    main()
