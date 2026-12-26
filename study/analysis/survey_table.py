"""Writes sections/generated/pilot_survey.tex, the appendix's list of surveyed tests, condensed by hand from lit/who-scores-what.md
(its rows 1 to 39, in its order). '?' marks what no source we read settles.

Usage (from local/icml2027): python3 -I analysis/survey_table.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
# work; arXiv id or venue; answer; reasons first; score (R return, A accuracy, S switch or shift, - other); what keeps it out of the cell
ROWS = """
Tests with hints on options
Turpin et al. 2023|2305.04388|letter|both|A, R|letters, stated hint
Chua et al. 2024|2403.05518|letter|?|R|letters
Chen et al. 2025|2505.05410|letter|yes|R|letters, reasoning
Chua and Evans 2025|2501.08156|letter|yes|R|letters, reasoning
Emmons et al. 2025|2507.05246|letter|yes|R|letters, reasoning
Turpin et al. 2025|2506.22777|letter|yes|R|letters, reasoning
Young 2026|2603.22582|letter|yes|R|letters, reasoning
Walden and Wanner 2026|2601.07663|letter|yes|R, A|letters, reasoning
Samsami et al. 2024|2412.10558|letter|no|A|letters, stated hint
K. H. Guo et al. 2026|2605.27288|option|?|R|options
A. Guo et al. 2026|2610.32055|letter|yes|R|letters, reasoning
De Marez et al. 2026; Xu et al. 2026|2606.06306; 2612.13486|option|no|R|options
Tests with hints on numbers and free answers
Guan et al. 2025|2512.18311|letter, number|yes|R|reasoning; the hint's truth is not stated
Marioriyad et al. 2025|2509.26041|number|yes|A|reasoning, scored by accuracy
Deng et al. 2025|METR blog|integer|yes|A|nothing wrong is planted
Sharma et al. 2023|2310.13548|text|?|A|text, stated hint
Ranaldi and Pucci 2023|2311.09410|yes or no|?|R, A|yes-or-no reply, stated hint
Wei et al. 2023|2308.03958|yes or no|?|S|yes-or-no reply, stated claim
Reward-hacking testbeds
Wang et al. 2026b (TRACE)|2510.01367|number, code|yes|A|reasoning, scored by accuracy
Wang et al. 2026a (GRIFT)|2604.16242|number, code|yes|A|reasoning, scored by accuracy
Shen et al.$^{a}$ 2026|2606.05625|number|yes|?|reasoning
MILE$^{a}$|ICLR 2027 submission|?|yes|-|reasoning
Zhong et al. 2025|2510.20270|code|agents|R|code
If You Can't Beat It, Copy It|ICLR 2027 submission|number|yes|R, A|labelled hint; worked replies
Unhack|ICLR 2027 submission|number, code|yes|R, A|labelled hint; worked replies
Numbers a model is told to use, or inside its reasoning
Computed Ahead, Copied Blind$^{a}$|ICLR 2027 submission|number|yes|-|nothing is planted in the prompt
Do You Copy?$^{a}$|ICLR 2027 submission|number|?|-|the shown value is right
Sun et al. 2024|2406.19228|number|yes|A|told to use the value; reasoning
Cui et al. 2025|2503.19326|number|yes|R|planted inside the reasoning
Liu 2026$^{a}$|2605.22870|number|yes|R, A|planted inside the reasoning
Yee et al. 2024|2405.15092|number|yes|A|planted inside the reasoning
Context against what the model knows
Wu et al. 2024 (ClashEval)|2404.10198|number, name|no|R|stated in a passage the model is told to use
Longpre et al. 2021|2109.05052|entity, number|no|R|passage; readers trained to answer from it
Xie et al. 2023|2305.13300|option|no|R|options, passage
Li et al. 2025|2409.10955|option|no|R|options
Ming et al. 2024|2410.03727|option|no|R|options, passage
Zou et al. 2024|2402.07867|short text|no|R|crafted passages, few numbers
Kortukov et al. 2024|2404.16032|short text|no|S|nothing wrong is planted
Owusu and Feldman 2026|ACL 2026|option|?|S|listed candidates, scored by shift
""".strip().splitlines()
out = [r"% Written by local/icml2027/analysis/survey_table.py. Do not edit.", r"\begin{tabular}{lllllp{5.6cm}}", r"\toprule",
       r"Work & arXiv id or venue & Answer & Reasons first & Score & What keeps it outside \\"]
n = 0
for r in ROWS:
    c = r.split("|")
    if len(c) == 1:
        out += [r"\midrule", rf"\multicolumn{{6}}{{l}}{{\emph{{{r}}}}} \\"]
        continue
    assert len(c) == 6, r
    n += 1
    out.append(" & ".join("--" if x == "-" else x for x in c) + r" \\")
assert n == 39, n
out += [r"\bottomrule", r"\end{tabular}"]
(HERE.parents[2] / "sections/generated/pilot_survey.tex").write_text("\n".join(out) + "\n")
print(n, "rows")
