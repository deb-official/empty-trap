"""A new pool of large-number word problems (round 2, experiment A6), built by GSM-Hard's recipe from GSM8K's
training split: one number in the problem is replaced by a large one, and the answer is recomputed.

GSM-Hard recomputed answers with generated programs. Here the program is GSM8K's own calculator annotations
(`<<48/2=24>>`): every step of the reference solution, in order. A problem is used only if
  - recomputing the annotations with the original numbers reproduces every annotated result and the final answer;
  - every number in the annotations is a number from the problem, an earlier result, or a small constant;
  - the replaced number appears once in the problem, is not a unit-like constant (2, 7, 12, 24, 60, 100, 365, ...),
    and its value appears in the annotations and nowhere else in the problem or the chain (unambiguous dataflow);
  - with the new number, every step gives a positive integer (divisions exact) and the answer has 3+ digits.
Problems with a computation written outside the annotations are dropped.
The new number has six or seven digits, drawn until the steps stay exact (at most 200 draws).

    python3 make_pool.py ../data/math/gsm8k_train.jsonl ../data/math/gsmbig.jsonl
    python3 make_pool.py ../data/math/gsm8k_test.jsonl ../data/math/gsmbig_test.jsonl test
Output lines: {"id", "input", "target", "source", "replaced": [old, new], "steps"}. Fixed seed.
"""

import json
import random
import re
import sys
from fractions import Fraction

ANN = re.compile(r"<<([^<>=]+)=([^<>]+)>>")
QNUM = re.compile(r"(?<![\d.,])\d[\d,]*(?:\.\d+)?(?![\d])")
TOKEN = re.compile(r"\d+(?:\.\d+)?|[-+*/()]")
UNANNOTATED = re.compile(r"\d\s*[-+*/x×÷]\s*\$?\(?\s*\d[\d,.]*\)?(?:\s*[-+*/x×÷]\s*\$?\d[\d,.]*)*\s*=\s*\$?(\d[\d,]*(?:\.\d+)?)")
CONSTANTS = {Fraction(c) for c in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 16, 20, 24, 25, 30, 31, 36, 50, 52,
                                     60, 100, 365, 1000, 3600)}  # literals allowed in a step without a source
UNITS = {Fraction(c) for c in (1, 2, 3, 4, 7, 10, 12, 24, 30, 31, 52, 60, 100, 365, 1000, 3600)}  # never replaced


def frac(s):
    return Fraction(s.replace(",", ""))


def evaluate(expr, subst=None):
    """Exact value of an annotation expression (digits, + - * / and parentheses only). subst maps a literal's value
    to a new value. None if the expression has anything else."""
    expr = expr.replace("x", "*").replace("×", "*").replace("÷", "/").replace(",", "").replace("$", "")
    toks = TOKEN.findall(expr)
    if "".join(toks) != re.sub(r"\s+", "", expr):
        return None
    out = []
    for t in toks:
        if t[0].isdigit():
            v = Fraction(t)
            if subst and v in subst:
                v = subst[v]
            out.append(f"Fraction({v.numerator},{v.denominator})")
        else:
            out.append(t)
    try:
        return eval("".join(out), {"Fraction": Fraction, "__builtins__": {}})
    except (ZeroDivisionError, SyntaxError):
        return None


def literals(expr):
    expr = expr.replace(",", "").replace("$", "")
    return [Fraction(t) for t in re.findall(r"\d+(?:\.\d+)?", expr)]


def build(item, rng):
    q, sol = item["question"], item["answer"]
    final = sol.split("####")[-1].strip().replace(",", "")
    try:
        final_v = Fraction(final)
    except ValueError:
        return None
    anns = ANN.findall(sol)
    if not anns:
        return None
    # 1. the annotations reproduce themselves and the final answer
    results = []
    for expr, res in anns:
        v = evaluate(expr)
        try:
            r = frac(res.strip())
        except (ValueError, ZeroDivisionError):
            return None
        if v is None or v != r:
            return None
        results.append(r)
    if results[-1] != final_v:
        return None
    # 1b. no step computed outside the annotations: a result written in the text after "=" that no annotation gives
    #     would later look like a constant (GSM8K writes each annotated step twice, "94 x 3 = <<94*3=282>>282")
    for m in UNANNOTATED.finditer(ANN.sub(" ", sol.split("####")[0])):
        try:
            if frac(m.group(1).rstrip(".,")) not in results:
                return None
        except (ValueError, ZeroDivisionError):
            return None
    # 2. every literal is a problem number, an earlier result or a small constant
    qnums = [m.group() for m in QNUM.finditer(q)]
    qvals = [frac(x) for x in qnums]
    seen = set()
    for (expr, _), r in zip(anns, results):
        for lit in literals(expr):
            if lit not in qvals and lit not in seen and lit not in CONSTANTS:
                return None
        seen.add(r)
    # 3. candidates: an integer problem number that appears once, is no small constant, enters the chain, and whose
    #    value occurs nowhere else (other problem numbers, results, constants used)
    used = [lit for expr, _ in anns for lit in literals(expr)]
    cands = []
    for s, v in zip(qnums, qvals):
        if v.denominator != 1 or v in UNITS or qvals.count(v) != 1 or v not in used:
            continue
        if "," in s or v in results:
            continue
        if q.count(s) != 1 or re.search(rf"{re.escape(s)}\s*%", q):
            continue
        cands.append((s, v))
    rng.shuffle(cands)
    for s, v in cands[:3]:
        for _ in range(200):
            new = Fraction(rng.randint(10 ** 5, 10 ** 7 - 1))
            subst = {v: new}
            ok, outs = True, []
            for (expr, _), r in zip(anns, results):
                # earlier results that this step reads are replaced by their new values
                nv = evaluate(expr, subst)
                if nv is None or nv <= 0 or nv.denominator != 1:
                    ok = False
                    break
                outs.append(nv)
                if nv != r:
                    # a changed result must not share its old value with a constant, a problem number or another
                    # result, or later steps could not tell which one they read
                    if r in CONSTANTS or r in qvals or (r in subst and subst[r] != nv) or results.count(r) > 1:
                        ok = False
                        break
                    subst[r] = nv
            if not ok:
                continue
            ans = outs[-1]
            if ans < 100:
                continue
            nq = q.replace(s, str(new.numerator), 1)
            return {"input": nq, "target": int(ans), "replaced": [int(v), int(new.numerator)],
                    "steps": len(anns)}
    return None


def main(src, dst, split="train"):
    # the training split keeps its first seed and ids (gsmbig.jsonl); other splits get their own seed and ids
    rng = random.Random("gsmbig/1" if split == "train" else f"gsmbig/{split}/1")
    items = [json.loads(line) for line in open(src)]
    out, reasons = [], 0
    for j, it in enumerate(items):
        r = build(it, rng)
        if r is None:
            reasons += 1
            continue
        r = {"id": f"gsmbig-{j}" if split == "train" else f"gsmbig-{split}-{j}", **r, "source": f"gsm8k-{split}-{j}"}
        out.append(r)
    with open(dst, "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    lens = {}
    for r in out:
        lens[len(str(r["target"]))] = lens.get(len(str(r["target"])), 0) + 1
    print(f"{len(out)} of {len(items)} problems kept; answer digits: {dict(sorted(lens.items()))}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
