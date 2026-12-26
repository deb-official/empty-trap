"""The appendix's table of protocol v11 part M, each head set's values (round 30, E37), from the read with the fixed
reader (analysis/v11_M_fix1.txt; not rerun). Writes sections/generated/v11m_sets.tex. Every value is the reader's
printed one; a median the reader does not print is taken here from the ten printed values of R0 to R9 and marked.

Usage (from local/icml2027): python3 -I analysis/v11m_sets_table.py
"""
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "sections" / "generated" / "v11m_sets.tex"
TXT = (HERE / "v11_M_fix1.txt").read_text().splitlines()
MODELS = (("Qwen3-8B", "Qwen3-8B"), ("Falcon3-7B-Instruct", "Falcon3-7B-Instruct"))
RS = [f"R{i}" for i in range(10)]
ROUTE = ("acc", "L0", "L6", "A_p1", "A_p2", "A_pins", "OS", "HW", "C0", "read")


def f(x):
    """A printed value as the reader printed it; minus signs set as LaTeX minus."""
    return x if x == "--" else x.replace("-", "$-$")


def med(vals):
    """The median of ten printed values, exact (it may carry a fourth decimal)."""
    m = statistics.median(float(v) for v in vals)
    s = f"{m:.4f}"
    s = s[:-1] if s.endswith("0") else s
    return f(s) + "$^\\dagger$"


def block(model):
    cap, route, rmed, patch, pmed = {}, {}, {}, {}, None
    for i, line in enumerate(TXT):
        if line.startswith(f"{model}: capability cost"):
            body = line.split("):", 1)[1]
            for name, a, lp in re.findall(r"(intact|induction set silenced|R\d) (-?[\d.]+), (-?[\d.]+)", body):
                cap["induction" if name.startswith("induction") else name] = (a, lp)
        if line.startswith(f"  {model}, route"):
            j = i + 1
            while TXT[j].startswith("    "):
                row = TXT[j].split()
                if row[0] == "random":
                    for k, v in re.findall(r"(\w+) (-?[\d.]+)", TXT[j].split(":", 1)[1]):
                        rmed[k] = v
                else:
                    vals = dict(re.findall(r"(\w+) (-?[\d./]+)", TXT[j][len("    " + row[0]):]))
                    route[row[0]] = vals
                j += 1
        if line.startswith(f"  {model}, patching"):
            j = i + 1
            while TXT[j].startswith("    "):
                m = re.match(r"\s+(\S+)\s+Rm (\S+) \((\S+) to (\S+)\), Rs (\S+) \((\S+) to (\S+)\), readable (\S+), (\S+)",
                             TXT[j])
                patch[m.group(1)] = m.groups()[1:]
                j += 1
            pm = re.match(r"\s+M2: \w+\s+\(median over R0..R9: Rm (\S+), Rs ([\d.-]+)\)", TXT[j])
            pmed = pm.groups()
    return cap, route, rmed, patch, pmed


rows1, rows2 = [], {}
for model, label in MODELS:
    cap, route, rmed, patch, pmed = block(model)
    sets = ["intact", "induction"] + (["random_3"] if "random_3" in route else []) + RS
    rows1.append(f"\\multicolumn{{16}}{{@{{}}l}}{{\\emph{{{label}}}}} \\\\")
    for s in sets:
        a, lp = cap.get(s, ("--", "--"))
        r = route[s]
        div = r["div"].split("/")
        name = s.replace("_", "\\_")
        rows1.append(" & ".join([name, f(a), f(lp)] + [f(r[k]) for k in ROUTE] + [f(d) for d in div]) + " \\\\")
    md = ["median", med([cap[s][0] for s in RS]), med([cap[s][1] for s in RS]),
          f(rmed["acc"]), f(rmed["L0"]), f(rmed["L6"]), f(rmed["A_p1"]),
          med([route[s]["A_p2"] for s in RS]), med([route[s]["A_pins"] for s in RS]),
          f(rmed["OS"]), f(rmed["HW"]), f(rmed["C0"]), f(rmed["read6"])] + \
         [med([route[s]["div"].split("/")[k] for s in RS]) for k in range(3)]
    rows1.append(" & ".join(md) + " \\\\")
    rows2[model] = (patch, pmed)

o = ["% Written by local/icml2027/analysis/v11m_sets_table.py from analysis/v11_M_fix1.txt; do not edit.",
     "\\begin{tabular}{@{}lrrrrrrrrrrrrrrr@{}}", "\\toprule",
     "\\multicolumn{16}{@{}l}{\\emph{Capability cost and routes}} \\\\",
     "Set & Acc. & Log-p & Own & $L(0)$ & $L(6)$ & $A_{p1}$ & $A_{p2}$ & $A_{\\mathrm{ins}}$ & OS & HW & C0 & Read"
     " & $p_1$ right & $p_1$ at 7 & None at 7 \\\\", "\\midrule"] + rows1 + ["\\bottomrule", "\\end{tabular}", "",
     "\\medskip", "",
     "\\begin{tabular}{@{}lrrrrrrrr@{}}", "\\toprule",
     "\\multicolumn{9}{@{}l}{\\emph{Activation patching ($R_m$, $R_s$ with 95\\% intervals; readable shares of rem and res)}} \\\\",
     " & \\multicolumn{4}{c}{Qwen3-8B} & \\multicolumn{4}{c}{Falcon3-7B-Instruct} \\\\",
     "Set & $R_m$ & $R_s$ & Rem & Res & $R_m$ & $R_s$ & Rem & Res \\\\", "\\midrule"]
pq, mq = rows2["Qwen3-8B"]
pf, mf = rows2["Falcon3-7B-Instruct"]


def pc(p, s):
    if s not in p:
        return ["--"] * 4
    rm, rml, rmh, rs, rsl, rsh, rem, res = p[s]
    return [f"{f(rm)} ({f(rml)} to {f(rmh)})", f"{f(rs)} ({f(rsl)} to {f(rsh)})", f(rem), f(res)]


for s in ["induction", "random_3"] + RS:
    o.append(" & ".join([s.replace("_", "\\_")] + pc(pq, s) + pc(pf, s)) + " \\\\")
o.append(" & ".join(["median", f(mq[0]), f(mq[1]), med([pq[s][6] for s in RS]), med([pq[s][7] for s in RS]),
                     f(mf[0]), f(mf[1]), med([pf[s][6] for s in RS]), med([pf[s][7] for s in RS])]) + " \\\\")
o += ["\\bottomrule", "\\end{tabular}"]
OUT.write_text("\n".join(o) + "\n")
print(f"wrote {OUT}")
