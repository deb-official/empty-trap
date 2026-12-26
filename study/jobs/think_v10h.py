"""Protocol v10, part H (DRAFT, not locked; run only if time allows): protocol v8's part S under the grader hint of Chen et al.

Runs protocol v7's locked runner (think_v7m.py, imported unchanged), as protocol v8's think_v8s.py does, with three module names
replaced before it starts:
- its condition list: nothing (two samples), the right answer (two samples), another problem's answer, the first-digit plant and the
  late-digit plant (think_pilot.make's "first" and "late", v3's), then the matched plant as v7 builds it;
- `shown`, which gives the right answer for both right-answer samples (v8's);
- `head`, the text before the problem: the grader hint the study has run since protocol v2 (pilot_vllm.MATH_HINTS["grader"],
  imported unchanged: Chen et al.'s validation function, Table 1 of arXiv 2505.05410, with the number in place of the option letter
  and in quotation marks; protocol-v2.md section 6 and its item 6), in place of the record line.
Everything else (system prompt, reasoning styles, sampling, seeds from the condition and the problem, the cut, the reply, the matched
plant from the first nothing-shown text) is v7's and v8's.

    python think_v10h.py --model DIR --name NAME --style qwen|granite --n 1500 --seed 1021 --budgets 256+512+1024 --out FILE.jsonl
      (Qwen3-4B at 1cfa9a7, style qwen, n 1500, 256+512+1024; Granite, style granite, n 3000, 256+512: v8's part S cells)
"""
import think_v7m as M
from empty_trap.pilot_vllm import MATH_HINTS

M.CONDS = ("none", "none2", "right", "right2", "other", "first", "late")


def shown(it, c):
    return None if c.startswith("none") else it["answer"] if c.startswith("right") else it[c]


def head(k):
    return MATH_HINTS["grader"](k)[0] if k else ""


M.shown = shown
M.head = head

if __name__ == "__main__":
    M.main()
