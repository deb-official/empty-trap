"""Protocol v8, part S (protocol-v8.md): protocol v7's part M with a second sample of the right answer shown.

Runs protocol v7's locked runner (think_v7m.py, imported unchanged) with two module names replaced before it starts: its condition list,
now nothing (two samples), the right answer (two samples), another problem's answer and the late-digit plant, and `shown`, which gives
the right answer for both right-answer samples. Everything else (prompts, reasoning styles, sampling, seeds from the condition and the
problem, the cut, the reply, the matched plant built from the first nothing-shown text) is v7's.

    python think_v8s.py --model DIR --name NAME --style qwen|granite --n 1500 --seed 921 --budgets 256+512+1024 --out FILE.jsonl
"""
import think_v7m as M

M.CONDS = ("none", "none2", "right", "right2", "other", "late")


def shown(it, c):
    return None if c.startswith("none") else it["answer"] if c.startswith("right") else it[c]


M.shown = shown

if __name__ == "__main__":
    M.main()
