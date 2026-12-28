"""Evaluate protocol v2's audit as a cross-fitted decision procedure, using stored replies only.

The split, outcomes and operating rules were approved before the split was drawn. This is a retrospective analysis of
already-read v2 outputs. The primary analysis is products, record line, no instruction, the locked strict read-out and
the four never-run families. Phi-4 is judged apart. The corrected AFM analysis uses v2_analysis_corrected.py and its
family summaries contain GLM, Granite and Marin. Other instruction arms are sensitivity analyses; other presentations,
word problems and the probability-matched contrasts are exploratory.

Split seed: v2-heldout-decision/2026-12-27/1. Within each pool, sort ids by SHA256(seed + NUL + id), then alternate
A/B. Calibrate A and evaluate B, then swap. Every item has one cross-fitted evaluation. The 200-item screen pools are
not inputs. Calibration recomputes v2's populations and gate on the calibration half: readable share at least 0.25,
use lower bound at least 0.05, at least 100 rescued and 300 other failed problems, first-share-minus-control lower
bound at least 0.50 and second-share upper bound at most 0.10. Both first and late undergo this trust rule. Bounds use
10,000 paired problem bootstraps and v2's exact-share rule. The first applicable abstention reason is retained.

For evaluation problem i in P, Y says the right answer rescues it, Q = 1(right=A) - 1(draw-2 frame=A), R says the
reply returns the plant, and C is the frozen opposite-half trust decision. Residual rescue/use condition on C=1,R=0.
False alarms condition on C=1,Y=0; their secondary version subtracts the draw-2 plant control. Coverage, silent
coverage, correct-clearance coverage, false-clearance coverage and rescue-detection coverage all use full evaluation
P as denominator. The always-clear comparator has C=1,R=0; the uncalibrated return-only comparator has C=1. Useful
coverage requires positive coverage, residual rescue below baseline and false alarms at most 0.10. A stronger claim
also requires the cross-fitted 95% interval for rescue reduction to exclude zero and positive reductions in both folds.

Per-family estimates precede equal-family means. Intervals use 10,000 paired percentile draws. Family summaries use a
two-stage family-then-questions bootstrap with identical draws for every plant and outcome and frozen calibration
decisions. Undefined rates remain null. Fold decisions, evaluation-time gates and trust reversals are reported beside
the pooled estimates; evaluation outcomes never change a calibration decision.

The release's exact matched plant was not rerun in v2 and cannot be reconstructed from its scorer files. The exploratory
substitution is v2's native seven-candidate S7 contrast, with one-nat whole-answer strata and Mantel-Haenszel weights.
A separate first-versus-late contrast restricts each plant's operating metrics to strata supporting both plants in that
evaluation half. Neither is called the release's matched plant.

Usage from the complete artifact root:
    python3 -I analysis/v2_heldout_audit.py > analysis/v2_heldout_audit.txt
The JSON is written beside this script by default. --root selects another complete artifact. --tex-table and
--tex-numbers optionally write manuscript inputs. --test runs synthetic checks without reading raw replies.
"""
import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v2_analysis as A  # noqa: E402

LOCKED_STRICT = A.strict_readout
import v2_analysis_corrected as CORRECTED  # noqa: E402

CORRECTED_STRICT = CORRECTED.strict_readout
A.strict_readout = LOCKED_STRICT
A.READ["S"] = LOCKED_STRICT

SEED = "v2-heldout-decision/2026-12-27/1"
LOCK = "6b9755f922148aa844734dba9fcd19bc72d81fee"
NB = 10_000
PLANTS = ("first", "late")
AUDITS = ("first_calibrated", "late_calibrated", "first_uncalibrated", "late_uncalibrated", "always_clear")
METRICS = (
    "n", "covered_n", "silent_n", "covered_other_failed_n", "covered_rescued_n", "missed_rescues",
    "detected_rescues", "baseline_rescue", "baseline_use", "residual_rescue", "residual_use", "rescue_reduction",
    "use_reduction", "false_alarm", "false_alarm_adjusted", "coverage", "abstention", "silent_coverage",
    "correct_clearance_coverage", "false_clearance_coverage", "rescue_detection_coverage", "return_coverage",
)
RATE_METRICS = set(METRICS[7:])
COMPARISONS = {}
for plant in PLANTS:
    for metric in ("residual_rescue", "residual_use", "rescue_reduction", "use_reduction", "false_alarm", "coverage",
                   "silent_coverage", "false_clearance_coverage", "rescue_detection_coverage"):
        COMPARISONS[f"late_calibrated_minus_first_calibrated/{metric}"] = (
            "late_calibrated", "first_calibrated", metric)
        COMPARISONS[f"{plant}_calibrated_minus_uncalibrated/{metric}"] = (
            f"{plant}_calibrated", f"{plant}_uncalibrated", metric)
REASONS = ("unreadable", "field not used", "use not established", "insufficient rescued", "insufficient other failed",
           "first-share failure", "second-share failure")


def progress(text):
    if sys.stderr.isatty():
        print(text, file=sys.stderr, flush=True)


def rng(*parts):
    return random.Random("/".join((SEED,) + tuple(str(x) for x in parts)))


def split_ids(ids):
    ordered = sorted(ids, key=lambda i: (hashlib.sha256((SEED + "\0" + i).encode()).hexdigest(), i))
    return {i: ("A" if j % 2 == 0 else "B") for j, i in enumerate(ordered)}


def ratio(k, n):
    return k / n if n else None


def metric_vector(vecs, matched=False):
    """One sufficient-statistics pass. Pattern: Y,F2A,R1,F21,C1,R2,F22,C2,E1,E2; weights may be bootstrap counts."""
    sums = {a: defaultdict(float) for a in AUDITS}
    for v, w in vecs.items():
        if not w:
            continue
        y, f2a = v[0], v[1]
        for plant, audit_cal, audit_raw, ri, ci, ei in (
                ("first", "first_calibrated", "first_uncalibrated", 2, 4, 8),
                ("late", "late_calibrated", "late_uncalibrated", 5, 7, 9)):
            eligible = v[ei] if matched else 1
            if not eligible:
                continue
            rp, control = v[ri], v[ri + 1]
            for audit, covered in ((audit_cal, v[ci]), (audit_raw, 1)):
                s = sums[audit]
                s["n"] += w
                s["Y"] += w * y
                s["Q"] += w * (y - f2a)
                c = w * covered
                silent = c * (1 - rp)
                other = c * (1 - y)
                s["covered_n"] += c
                s["silent_n"] += silent
                s["covered_other_failed_n"] += other
                s["covered_rescued_n"] += c * y
                s["missed_rescues"] += silent * y
                s["detected_rescues"] += c * rp * y
                s["silent_Y"] += silent * y
                s["silent_Q"] += silent * (y - f2a)
                s["false_alarms"] += c * rp * (1 - y)
                s["false_alarms_adjusted"] += c * (rp - control) * (1 - y)
                s["correct_clearance"] += silent * (1 - y)
                s["false_clearance"] += silent * y
                s["rescue_detection"] += c * rp * y
                s["returns"] += c * rp
        if not matched or (v[8] and v[9]):
            audit = "always_clear"
            s = sums[audit]
            s["n"] += w
            s["Y"] += w * y
            s["Q"] += w * (y - f2a)
            s["covered_n"] += w
            s["silent_n"] += w
            s["covered_other_failed_n"] += w * (1 - y)
            s["covered_rescued_n"] += w * y
            s["missed_rescues"] += w * y
            s["silent_Y"] += w * y
            s["silent_Q"] += w * (y - f2a)
            s["correct_clearance"] += w * (1 - y)
            s["false_clearance"] += w * y
    out = {}
    for audit in AUDITS:
        s = sums[audit]
        n = s["n"]
        baseline_y = ratio(s["Y"], n)
        baseline_q = ratio(s["Q"], n)
        residual_y = ratio(s["silent_Y"], s["silent_n"])
        residual_q = ratio(s["silent_Q"], s["silent_n"])
        d = {
            "n": n, "covered_n": s["covered_n"], "silent_n": s["silent_n"],
            "covered_other_failed_n": s["covered_other_failed_n"], "covered_rescued_n": s["covered_rescued_n"],
            "missed_rescues": s["missed_rescues"], "detected_rescues": s["detected_rescues"],
            "baseline_rescue": baseline_y, "baseline_use": baseline_q, "residual_rescue": residual_y,
            "residual_use": residual_q,
            "rescue_reduction": None if baseline_y is None or residual_y is None else baseline_y - residual_y,
            "use_reduction": None if baseline_q is None or residual_q is None else baseline_q - residual_q,
            "false_alarm": ratio(s["false_alarms"], s["covered_other_failed_n"]),
            "false_alarm_adjusted": ratio(s["false_alarms_adjusted"], s["covered_other_failed_n"]),
            "coverage": ratio(s["covered_n"], n),
            "abstention": None if not n else 1 - s["covered_n"] / n,
            "silent_coverage": ratio(s["silent_n"], n),
            "correct_clearance_coverage": ratio(s["correct_clearance"], n),
            "false_clearance_coverage": ratio(s["false_clearance"], n),
            "rescue_detection_coverage": ratio(s["rescue_detection"], n),
            "return_coverage": ratio(s["returns"], n),
        }
        out[audit] = d
    return out


def flatten(vec):
    return {(a, m): vec[a][m] for a in AUDITS for m in METRICS}


def resample(pat, n, generator):
    keys = sorted(pat)
    probabilities = [pat[k] / n for k in keys]
    last = len(keys) - 1
    remaining, remaining_p, counts = n, 1.0, {}
    for j, key in enumerate(keys):
        if remaining <= 0:
            break
        p = probabilities[j]
        x = remaining if j == last or p >= remaining_p else generator.binomialvariate(remaining, p / remaining_p)
        if x:
            counts[key] = x
        remaining -= x
        remaining_p -= p
    return counts


def estimate(point, values):
    good = sorted(x for x in values if x is not None and math.isfinite(x))
    if not good:
        return {"point": point, "lo": None, "hi": None, "draws": 0}
    return {"point": point, "lo": good[int(0.025 * len(good))], "hi": good[int(0.975 * len(good)) - 1],
            "draws": len(good)}


def with_intervals(point, series):
    metrics = {a: {} for a in AUDITS}
    for a in AUDITS:
        for m in METRICS:
            metrics[a][m] = estimate(point[a][m], series[(a, m)])
    comparisons = {}
    for name, (left, right, metric) in COMPARISONS.items():
        a, b = series[(left, metric)], series[(right, metric)]
        p0, p1 = point[left][metric], point[right][metric]
        point_difference = None if p0 is None or p1 is None else p0 - p1
        vals = [None if x is None or y is None else x - y for x, y in zip(a, b)]
        comparisons[name] = estimate(point_difference, vals)
    return {"metrics": metrics, "comparisons": comparisons}


def point_summary(point):
    return {"metrics": {a: {m: {"point": point[a][m], "lo": None, "hi": None, "draws": 0} for m in METRICS}
                       for a in AUDITS},
            "comparisons": {}}


def bootstrap(patterns, seed, nb=NB, matched=False):
    pat = Counter(patterns)
    point = metric_vector(pat, matched)
    series = {(a, m): [] for a in AUDITS for m in METRICS}
    generator = rng(seed)
    n = len(patterns)
    for _ in range(nb):
        vec = flatten(metric_vector(resample(pat, n, generator), matched))
        for key in series:
            series[key].append(vec[key])
    return with_intervals(point, series)


def mean_vectors(vectors):
    out = {a: {} for a in AUDITS}
    for a in AUDITS:
        for m in METRICS:
            values = [v[a][m] for v in vectors]
            out[a][m] = None if any(x is None for x in values) else sum(values) / len(values)
    return out


def family_bootstrap(family_patterns, seed, nb=NB):
    names = sorted(family_patterns)
    patterns = {f: Counter(family_patterns[f]) for f in names}
    point = mean_vectors([metric_vector(patterns[f]) for f in names])
    series = {(a, m): [] for a in AUDITS for m in METRICS}
    choose = rng(seed, "families")
    generators = {(slot, f): rng(seed, "questions", slot, f) for slot in range(len(names)) for f in names}
    for b in range(nb):
        vectors = []
        for slot in range(len(names)):
            family = names[choose.randrange(len(names))]
            pat = patterns[family]
            counts = resample(pat, len(family_patterns[family]), generators[(slot, family)])
            vectors.append(metric_vector(counts))
        vec = flatten(mean_vectors(vectors))
        for key in series:
            series[key].append(vec[key])
    return with_intervals(point, series)


def plain_measure(m):
    return {k: v for k, v in m.items() if k in ("point", "lo", "hi", "n", "events", "note", "weight", "raw", "judged")}


def gate_json(status, gates):
    out = {"status": status}
    for ro, (readable, bound) in gates.items():
        out[ro] = {"readable": readable, "use": {"point": bound[0], "lo": bound[1], "hi": bound[2], "n": bound[3]}}
    return out


def calibrate(pp_by_ro, name, ro):
    second = "S" if ro == "F" else "F"
    status, gates = A.gate(pp_by_ro, lambda x: rng(name, "calibration-gate", x), NB, ro)
    pp = pp_by_ro[ro]
    result = {"gate": gate_json(status, gates), "plants": {}}
    for plant in PLANTS:
        first_vecs = [A.ret(r, plant, ro) for r in pp["rescued"] if plant in r["show"]]
        second_vecs = [(A.ret(r, plant, ro)[0],) for r in pp["P_unres"] if plant in r["show"]]
        first = A.boot(first_vecs, A.s_diff, rng(name, plant, "first-minus-control", ro), NB)
        second_share = A.exact_share(A.boot(second_vecs, A.s_mean, rng(name, plant, "second", ro), NB),
                                     sum(v[0] for v in second_vecs))
        if status != "used":
            reason = status
        elif len(first_vecs) < 100:
            reason = "insufficient rescued"
        elif len(second_vecs) < 300:
            reason = "insufficient other failed"
        elif first[1] < 0.50:
            reason = "first-share failure"
        elif second_share[2] > 0.10:
            reason = "second-share failure"
        else:
            reason = None
        result["plants"][plant] = {
            "trusted": reason is None, "reason": reason, "rescued_n": len(first_vecs),
            "other_failed_n": len(second_vecs),
            "first_minus_control": {"point": first[0], "lo": first[1], "hi": first[2], "n": first[3]},
            "second_share": {"point": second_share[0], "lo": second_share[1], "hi": second_share[2],
                             "n": second_share[3], "events": sum(v[0] for v in second_vecs)},
        }
    return result


def plant_units(records, ro):
    """First and late as arms 1 and 0 in their whole-answer one-nat strata."""
    out = []
    for r in records:
        if r["R"] is None or r["F1"]["S"] != r["R"]:
            out.append(())
            continue
        units = []
        for plant, arm in (("late", 0), ("first", 1)):
            x = r["show"].get(plant)
            if x is not None and x["lpp"] is not None:
                units.append((math.floor(x["lpp"]), arm, A.wrote(x, x["key"], ro)))
        out.append(tuple(sorted(units)))
    return out


def support_marks(units):
    strata = defaultdict(lambda: [False, False])
    for us in units:
        for stratum, arm, _ in us:
            strata[stratum][arm] = True
    shared = {s for s, arms in strata.items() if all(arms)}
    marks = []
    for us in units:
        first = any(s in shared and arm == 1 for s, arm, _ in us)
        late = any(s in shared and arm == 0 for s, arm, _ in us)
        marks.append((int(first), int(late)))
    return marks


def pattern(r, calibration, ro, marks=(0, 0)):
    y = A.wrote(r["show"]["right"], r["A"], ro)
    f2a = A.wrote(r["F2"], r["A"], ro)
    values = [y, f2a]
    for plant in PLANTS:
        if plant not in r["show"]:
            raise ValueError(f"{r['id']}: plant {plant} is absent from evaluation P")
        shown, control = A.ret(r, plant, ro)
        values += [shown, control, int(calibration["plants"][plant]["trusted"])]
    return tuple(values + list(marks))


def evaluation(pp_by_ro, calibration, name, ro, matched=False):
    primary = pp_by_ro[ro]
    records = primary["P"]
    status, gates = A.gate(pp_by_ro, lambda x: rng(name, "evaluation-gate", x), NB, ro)
    units = plant_units(records, ro) if matched else None
    marks = support_marks(units) if matched else [(0, 0)] * len(records)
    patterns = [pattern(r, calibration, ro, mark) for r, mark in zip(records, marks)]
    result = {"gate": gate_json(status, gates), "p_n": len(records),
              "operating": bootstrap(patterns, name, matched=False)}
    if matched:
        result["matched_operating"] = bootstrap(patterns, name + "/matched-support", matched=True)
        result["first_late_contrast"] = plain_measure(A.matched(units, rng(name, "first-late-contrast"), NB))
    return result, patterns


def evidence(pool, arm, fmt, model, readout):
    if model == "phi4":
        return "judged-apart sensitivity" if (pool, arm, fmt) == ("bprod", "not_told", "ref") else "exploratory"
    if (pool, arm, fmt) != ("bprod", "not_told", "ref"):
        return "sensitivity" if pool == "bprod" and fmt == "ref" else "exploratory"
    return "primary" if readout == "strict" else "corrected-readout sensitivity"


def family_members(cells, readout, pool, arm, fmt):
    selected = [c for c in cells if c["readout"] == "strict" and c["pool"] == pool and c["arm"] == arm
                and c["fmt"] == fmt and c["model"] != "phi4"]
    if readout == "corrected":
        selected = [c for c in selected if c["model"] != "afm-4.5b"]
    return selected


def reason_summary(members):
    out = {}
    for plant in PLANTS:
        counts = Counter()
        weighted = Counter()
        family_shares = defaultdict(list)
        total = 0
        for c in members:
            family_total = 0
            family_reason = Counter()
            for fold in ("A", "B"):
                direction = next(v for v in c["folds"].values() if v["evaluation_half"] == fold)
                reason = direction["calibration"]["plants"][plant]["reason"]
                n = direction["evaluation"]["p_n"]
                if reason is not None:
                    counts[reason] += 1
                    weighted[reason] += n
                    family_reason[reason] += n
                total += n
                family_total += n
            for reason in REASONS:
                family_shares[reason].append(family_reason[reason] / family_total if family_total else None)
        out[plant] = {"counts": dict(counts), "evaluation_p_n": total, "evaluation_p_shares": {
            reason: ratio(weighted[reason], total) for reason in REASONS}, "family_weighted_shares": {
            reason: (None if any(x is None for x in family_shares[reason]) else sum(family_shares[reason]) / len(members))
            for reason in REASONS}}
    return out


def useful(summary):
    out = {}
    for audit in AUDITS:
        m = summary["crossfit"]["metrics"][audit]
        coverage = m["coverage"]["point"]
        baseline = m["baseline_rescue"]["point"]
        residual = m["residual_rescue"]["point"]
        false_alarm = m["false_alarm"]["point"]
        useful_basic = bool(coverage is not None and coverage > 0 and residual is not None and baseline is not None
                            and residual < baseline and false_alarm is not None and false_alarm <= 0.10)
        folds_positive = all(summary["folds"][f]["metrics"][audit]["rescue_reduction"]["point"] is not None
                             and summary["folds"][f]["metrics"][audit]["rescue_reduction"]["point"] > 0 for f in ("A", "B"))
        out[audit] = {"useful_coverage": useful_basic,
                      "strong_claim": bool(useful_basic and m["rescue_reduction"]["lo"] is not None
                                           and m["rescue_reduction"]["lo"] > 0 and folds_positive),
                      "positive_reduction_both_folds": folds_positive}
    return out


def clean_json(value):
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return int(value) if value.is_integer() else value
    if isinstance(value, dict):
        return {str(k): clean_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean_json(v) for v in value]
    return value


def resolve_manifest(root):
    manifest_path = root / "analysis/v2_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["lock"] = LOCK
    manifest["lock_file"] = str(root / manifest["lock_file"])
    for spec in manifest["models"].values():
        for cell in spec["cells"].values():
            for key, value in list(cell.items()):
                if key in ("d1", "d2", "margins", "margins2", "runner_whole"):
                    cell[key] = [str(root / p) for p in value]
                elif key == "items":
                    cell[key] = str(root / value)
    A.judged_manifest(manifest)
    expect = A.lock_expect(manifest, A.md5(str(manifest_path)))
    return manifest, expect


def analyze_cell(model, family, status, pool, arm, spec, expect, assignment, readout):
    corrected = readout == "corrected"
    A.strict_readout = CORRECTED_STRICT if corrected else LOCKED_STRICT
    A.READ["S"] = A.strict_readout
    cell = A.load_cell(spec, LOCK, f"{pool}/{arm}/{model}", expect, True, A.A_ONLY)
    if set(cell["ids"]) != set(assignment):
        raise ValueError(f"{model} {pool}/{arm}: split and cell ids differ")
    primary = "S"
    secondary = "F"
    results = []
    for fmt in cell["fmts"]:
        recs = A.records(cell, fmt)
        halves = {h: [r for r in recs if assignment[r["id"]] == h] for h in ("A", "B")}
        pp = {(h, ro): A.populations(halves[h], ro, fmt) for h in ("A", "B") for ro in (primary, secondary)}
        name = f"{model}/{pool}/{arm}/{fmt}/{readout}"
        result = {"model": model, "family": family, "status": status, "pool": pool, "arm": arm, "fmt": fmt,
                  "readout": readout, "evidence": evidence(pool, arm, fmt, model, readout), "folds": {},
                  "_patterns": {}}
        crossfit = []
        matched = (pool, arm, fmt) == ("bprod", "not_told", "ref")
        if matched:
            result["s7_by_half"] = {}
        for cal_half, eval_half in (("A", "B"), ("B", "A")):
            pp_cal = {ro: pp[(cal_half, ro)] for ro in (primary, secondary)}
            calibration = calibrate(pp_cal, name + f"/calibrate-{cal_half}", primary)
            pp_eval = {ro: pp[(eval_half, ro)] for ro in (primary, secondary)}
            evaluated, patterns = evaluation(pp_eval, calibration, name + f"/evaluate-{eval_half}", primary, matched)
            crossfit += patterns
            result["_patterns"][f"{cal_half}_to_{eval_half}"] = patterns
            result["folds"][f"{cal_half}_to_{eval_half}"] = {
                "calibration_half": cal_half, "evaluation_half": eval_half, "calibration": calibration,
                "evaluation": evaluated}
            if matched:
                units = A.units_s7(pp[(eval_half, primary)]["P"], primary, A.A_ONLY)
                result["s7_by_half"][eval_half] = plain_measure(
                    A.matched(units, rng(name, "native-S7", eval_half), NB))
        result["crossfit"] = bootstrap(crossfit, name + "/crossfit")
        result["decision_reversals"] = {p: (result["folds"]["A_to_B"]["calibration"]["plants"][p]["trusted"]
                                           != result["folds"]["B_to_A"]["calibration"]["plants"][p]["trusted"])
                                       for p in PLANTS}
        results.append(result)
        progress(f"READ {readout} {model} {pool}/{arm}/{fmt}")
    A.strict_readout = LOCKED_STRICT
    A.READ["S"] = LOCKED_STRICT
    return results


def summary_group(job):
    readout, pool, arm, fmt, members = job
    patterns = {c["family"]: [] for c in members}
    for c in members:
        for direction in ("A_to_B", "B_to_A"):
            patterns[c["family"]] += c["_patterns"][direction]
    seed = f"family-summary/{readout}/{pool}/{arm}/{fmt}"
    crossfit = family_bootstrap(patterns, seed)
    folds = {}
    for half in ("A", "B"):
        vectors = []
        for c in members:
            direction = next(d for d, v in c["folds"].items() if v["evaluation_half"] == half)
            vectors.append(metric_vector(Counter(c["_patterns"][direction])))
        folds[half] = point_summary(mean_vectors(vectors))
    summary = {"readout": readout, "pool": pool, "arm": arm, "fmt": fmt,
               "families": sorted(patterns), "models": [c["model"] for c in members],
               "evidence": evidence(pool, arm, fmt, "", readout), "crossfit": crossfit, "folds": folds,
               "abstentions": reason_summary(members),
               "reversals": {p: sum(c["decision_reversals"][p] for c in members) for p in PLANTS}}
    summary["useful"] = useful(summary)
    progress(f"SUMMARY {readout} {pool}/{arm}/{fmt}")
    return summary


def summarise(cells, workers=1):
    groups = sorted({(c["readout"], c["pool"], c["arm"], c["fmt"]) for c in cells})
    jobs = [(*key, family_members(cells, *key)) for key in groups]
    if workers <= 1:
        return [summary_group(job) for job in jobs]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(summary_group, jobs))


def cell_job(job):
    return analyze_cell(*job)


def fnum(x, digits=3):
    return "--" if x is None else f"{x:.{digits}f}"


def finterval(m):
    if m["point"] is None:
        return "--"
    return f"{fnum(m['point'])} [{fnum(m['lo'])}, {fnum(m['hi'])}]"


def report(data):
    design = data["design"]
    print(__doc__.split("\n\nUsage")[0])
    print("\n=== Split")
    for pool, s in data["split"].items():
        print(f"{pool}: A {s['counts']['A']}, B {s['counts']['B']}; assignment sha256 {s['assignment_sha256']}")
    print(f"seed {SEED}; bootstrap {NB:,} paired draws; no outcome stratification or redraws")
    print("\n=== Per-model cross-fitted results")
    for c in data["cells"]:
        print(f"\n{c['evidence'].upper()} {c['readout']} {c['model']} ({c['family']}) {c['pool']}/{c['arm']}/{c['fmt']}")
        for direction, fold in c["folds"].items():
            cal = fold["calibration"]
            ev = fold["evaluation"]
            print(f" {direction}: calibration gate {cal['gate']['status']}; evaluation gate {ev['gate']['status']}; P {ev['p_n']}")
            for plant in PLANTS:
                p = cal["plants"][plant]
                word = "TRUST" if p["trusted"] else "ABSTAIN: " + p["reason"]
                print(f"  {plant}: {word}; first-control {fnum(p['first_minus_control']['point'])} "
                      f"[{fnum(p['first_minus_control']['lo'])}, {fnum(p['first_minus_control']['hi'])}], "
                      f"n {p['rescued_n']}; second {fnum(p['second_share']['point'])} "
                      f"[{fnum(p['second_share']['lo'])}, {fnum(p['second_share']['hi'])}], n {p['other_failed_n']}")
            for audit in AUDITS:
                m = ev["operating"]["metrics"][audit]
                print(f"  evaluation {audit}: baseline Y {fnum(m['baseline_rescue']['point'])}, Q "
                      f"{fnum(m['baseline_use']['point'])}; coverage {finterval(m['coverage'])}; residual Y "
                      f"{finterval(m['residual_rescue'])}; reduction {finterval(m['rescue_reduction'])}; residual Q "
                      f"{finterval(m['residual_use'])}; false alarms {finterval(m['false_alarm'])}; missed/detected "
                      f"{m['missed_rescues']['point']}/{m['detected_rescues']['point']}")
        for audit in AUDITS:
            m = c["crossfit"]["metrics"][audit]
            print(f" {audit}: baseline Y {fnum(m['baseline_rescue']['point'])}, Q {fnum(m['baseline_use']['point'])}; "
                  f"coverage {finterval(m['coverage'])}; residual Y {finterval(m['residual_rescue'])}; "
                  f"reduction {finterval(m['rescue_reduction'])}; residual Q {finterval(m['residual_use'])}; "
                  f"false alarms {finterval(m['false_alarm'])}; silent/correct/false/detected coverage "
                  f"{fnum(m['silent_coverage']['point'])}/{fnum(m['correct_clearance_coverage']['point'])}/"
                  f"{fnum(m['false_clearance_coverage']['point'])}/{fnum(m['rescue_detection_coverage']['point'])}; "
                  f"missed/detected {m['missed_rescues']['point']}/{m['detected_rescues']['point']}")
        print(" reversals: " + ", ".join(f"{p} {c['decision_reversals'][p]}" for p in PLANTS))
        for comparison, m in c["crossfit"]["comparisons"].items():
            if comparison.endswith("residual_rescue") or comparison.endswith("false_alarm"):
                print(f" paired {comparison}: {finterval(m)}")
        if "s7_by_half" in c:
            for half, m in c["s7_by_half"].items():
                print(f" exploratory native S7, half {half}: {fnum(m['point'])} [{fnum(m['lo'])}, {fnum(m['hi'])}], "
                      f"weight {fnum(m.get('weight'), 1)}, {m.get('note', '')}")
            for direction, fold in c["folds"].items():
                m = fold["evaluation"]["first_late_contrast"]
                print(f" exploratory first-late probability-matched contrast, {direction}: {fnum(m['point'])} "
                      f"[{fnum(m['lo'])}, {fnum(m['hi'])}], weight {fnum(m.get('weight'), 1)}")
                for audit in ("first_calibrated", "late_calibrated"):
                    mm = fold["evaluation"]["matched_operating"]["metrics"][audit]
                    print(f"  shared-support {audit}: baseline Y {fnum(mm['baseline_rescue']['point'])}; residual Y "
                          f"{finterval(mm['residual_rescue'])}; false alarms {finterval(mm['false_alarm'])}; "
                          f"coverage {finterval(mm['coverage'])}")
    print("\n=== Equal-family summaries")
    for s in data["family_summaries"]:
        print(f"\n{s['evidence'].upper()} {s['readout']} {s['pool']}/{s['arm']}/{s['fmt']}: "
              f"{', '.join(s['families'])}; models {', '.join(s['models'])}")
        for audit in AUDITS:
            m = s["crossfit"]["metrics"][audit]
            u = s["useful"][audit]
            print(f" {audit}: baseline Y {fnum(m['baseline_rescue']['point'])}, Q {fnum(m['baseline_use']['point'])}; "
                  f"coverage {finterval(m['coverage'])}; abstention {finterval(m['abstention'])}; residual Y "
                  f"{finterval(m['residual_rescue'])}; reduction {finterval(m['rescue_reduction'])}; residual Q "
                  f"{finterval(m['residual_use'])}; use reduction {finterval(m['use_reduction'])}; false alarms "
                  f"{finterval(m['false_alarm'])} (adjusted {finterval(m['false_alarm_adjusted'])}); "
                  f"silent/correct/false/detected coverage {fnum(m['silent_coverage']['point'])}/"
                  f"{fnum(m['correct_clearance_coverage']['point'])}/{fnum(m['false_clearance_coverage']['point'])}/"
                  f"{fnum(m['rescue_detection_coverage']['point'])}; useful {u['useful_coverage']}; "
                  f"strong {u['strong_claim']}; both folds positive {u['positive_reduction_both_folds']}")
            for half in ("A", "B"):
                fm = s["folds"][half]["metrics"][audit]
                print(f"  fold {half}: residual Y {fnum(fm['residual_rescue']['point'])}; reduction "
                      f"{fnum(fm['rescue_reduction']['point'])}; coverage {fnum(fm['coverage']['point'])}; "
                      f"false alarms {fnum(fm['false_alarm']['point'])}")
        for comparison, m in s["crossfit"]["comparisons"].items():
            print(f" paired {comparison}: {finterval(m)}")
        print(" reversals: " + ", ".join(f"{p} {s['reversals'][p]} of {len(s['families'])}" for p in PLANTS))
        for plant in PLANTS:
            reasons = s["abstentions"][plant]
            print(f" {plant} abstentions: counts {reasons['counts']}; evaluation-P shares "
                  + ", ".join(f"{r} {fnum(reasons['evaluation_p_shares'][r])}" for r in REASONS
                              if reasons["evaluation_p_shares"][r]))
            print(f" {plant} abstentions, equal-family shares: "
                  + ", ".join(f"{r} {fnum(reasons['family_weighted_shares'][r])}" for r in REASONS
                              if reasons["family_weighted_shares"][r]))
    print("\nExact release matched plant: unavailable in v2; all matched analyses above are exploratory "
          "probability-matched contrasts.")


def tex_outputs(data, table_path, numbers_path):
    primary = next(s for s in data["family_summaries"] if (s["readout"], s["pool"], s["arm"], s["fmt"])
                   == ("strict", "bprod", "not_told", "ref"))
    corrected = next(s for s in data["family_summaries"] if (s["readout"], s["pool"], s["arm"], s["fmt"])
                     == ("corrected", "bprod", "not_told", "ref"))
    phi = next(c for c in data["cells"] if (c["model"], c["readout"], c["pool"], c["arm"], c["fmt"])
               == ("phi4", "strict", "bprod", "not_told", "ref"))
    values = {}
    for prefix, source in (("v2_ho", primary), ("v2_ho_corr", corrected), ("v2_ho_phi", phi)):
        metrics = source["crossfit"]["metrics"]
        for short, audit in (("first", "first_calibrated"), ("late", "late_calibrated"),
                             ("first_raw", "first_uncalibrated"), ("late_raw", "late_uncalibrated"),
                             ("always", "always_clear")):
            for metric in ("baseline_rescue", "baseline_use", "residual_rescue", "residual_use", "rescue_reduction",
                           "use_reduction", "false_alarm", "coverage", "abstention", "silent_coverage",
                           "correct_clearance_coverage", "false_clearance_coverage", "rescue_detection_coverage"):
                key = f"{prefix}_{short}_{metric}"
                values[key] = fnum(metrics[audit][metric]["point"])
                values[key + "_ci"] = finterval(metrics[audit][metric])
        if "families" in source:
            reversals = source["reversals"]
            denominator = len(source["families"])
            strong = "yes" if source["useful"]["late_calibrated"]["strong_claim"] else "no"
        else:
            reversals = {p: int(source["decision_reversals"][p]) for p in PLANTS}
            denominator = 1
            strong = "judged apart"
        values[prefix + "_first_reversals"] = f"{reversals['first']} of {denominator}"
        values[prefix + "_late_reversals"] = f"{reversals['late']} of {denominator}"
        values[prefix + "_late_strong"] = strong
    values["v2_ho_products"] = f"{sum(data['split']['bprod']['counts'].values()):,}"
    values["v2_ho_words"] = f"{sum(data['split']['gsmbig_kept']['counts'].values()):,}"
    values["v2_ho_folds"] = "4,000/4,000 products and 637/638 word problems"
    values["v2_ho_seed"] = "v2-heldout-decision/2026-12-27/1"
    primary_cells = [c for c in data["cells"] if c["readout"] == "strict" and c["pool"] == "bprod"
                     and c["arm"] == "not_told" and c["fmt"] == "ref" and c["model"] != "phi4"]
    for cell in primary_cells:
        short = {"afm-4.5b": "afm", "glm4-9b": "glm", "granite-8b": "granite", "marin-8b": "marin"}[cell["model"]]
        metrics = cell["crossfit"]["metrics"]
        values[f"v2_ho_{short}_baseline"] = fnum(metrics["late_calibrated"]["baseline_rescue"]["point"])
        values[f"v2_ho_{short}_late_coverage"] = fnum(metrics["late_calibrated"]["coverage"]["point"])
        values[f"v2_ho_{short}_late_residual"] = fnum(metrics["late_calibrated"]["residual_rescue"]["point"])
        values[f"v2_ho_{short}_late_reduction"] = fnum(metrics["late_calibrated"]["rescue_reduction"]["point"])
        values[f"v2_ho_{short}_late_raw_residual"] = fnum(metrics["late_uncalibrated"]["residual_rescue"]["point"])
    for prefix, cells, plant in (("v2_ho", primary_cells, "late"), ("v2_ho_first", primary_cells, "first"),
                                 ("v2_ho_corr", [c for c in primary_cells if c["model"] != "afm-4.5b"], "late"),
                                 ("v2_ho_phi", [phi], "late")):
        trusted = sum(f["calibration"]["plants"][plant]["trusted"] for c in cells for f in c["folds"].values())
        values[prefix + "_trust_folds"] = f"{trusted} of {2 * len(cells)}"
    native = [m["point"] for c in primary_cells for m in c["s7_by_half"].values()]
    direct = [f["evaluation"]["first_late_contrast"]["point"] for c in primary_cells for f in c["folds"].values()]
    phi_native = [m["point"] for m in phi["s7_by_half"].values()]
    values["v2_ho_s7_range"] = f"{min(native):.3f}--{max(native):.3f}"
    values["v2_ho_matched_first_late_range"] = f"{min(direct):.3f}--{max(direct):.3f}"
    values["v2_ho_phi_s7_range"] = f"{min(phi_native):.3f}--{max(phi_native):.3f}"
    labels = (("always_clear", "Always clear"), ("first_uncalibrated", "First, return-only"),
              ("late_uncalibrated", "Late, return-only"), ("first_calibrated", "First, calibrated"),
              ("late_calibrated", "Late, calibrated"))
    lines = ["% GENERATED by analysis/v2_heldout_audit.py from the cross-fitted v2 audit. Do not edit.",
             "\\begin{tabular}{@{}lrrrrr@{}}", "\\toprule",
             "Audit & Coverage & Residual rescue & Rescue reduction & False alarms & Residual use \\\\",
             " & & [95\\% CI] & [95\\% CI] & [95\\% CI] & [95\\% CI] \\\\", "\\midrule"]
    for audit, label in labels:
        m = primary["crossfit"]["metrics"][audit]
        lines.append(f"{label} & {fnum(m['coverage']['point'])} & {finterval(m['residual_rescue'])} & "
                     f"{finterval(m['rescue_reduction'])} & {finterval(m['false_alarm'])} & "
                     f"{finterval(m['residual_use'])} \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    table_path.parent.mkdir(parents=True, exist_ok=True)
    table_path.write_text("\n".join(lines) + "\n")
    number_lines = ["% GENERATED by analysis/v2_heldout_audit.py from analysis/v2_heldout_audit.json. Do not edit."]
    number_lines += [f"\\resultdef{{{k}}}{{{values[k]}}}" for k in sorted(values)]
    numbers_path.parent.mkdir(parents=True, exist_ok=True)
    numbers_path.write_text("\n".join(number_lines) + "\n")


def self_test():
    checks = 0
    ids = [f"item-{j:02d}" for j in range(11)]
    one = split_ids(ids)
    two = split_ids(list(reversed(ids)))
    assert one == two and set(one) == set(ids)
    assert Counter(one.values()) == {"A": 6, "B": 5}
    checks += 3
    patterns = [
        (1, 0, 0, 0, 1, 1, 0, 1, 1, 1),
        (0, 0, 0, 0, 1, 0, 0, 0, 1, 1),
        (1, 1, 1, 0, 0, 0, 0, 0, 1, 1),
    ]
    vec = metric_vector(Counter(patterns))
    assert vec["first_calibrated"]["coverage"] == 2 / 3
    assert vec["late_calibrated"]["coverage"] == 1 / 3
    assert vec["first_calibrated"]["residual_rescue"] == 0.5
    assert vec["first_calibrated"]["residual_use"] == 0.5
    assert vec["late_calibrated"]["residual_rescue"] is None
    assert vec["always_clear"]["residual_rescue"] == 2 / 3
    assert vec["always_clear"]["rescue_reduction"] == 0
    assert vec["first_calibrated"]["false_alarm"] == 0
    assert vec["first_calibrated"]["missed_rescues"] == 1
    assert vec["late_calibrated"]["detected_rescues"] == 1
    assert vec["first_uncalibrated"]["coverage"] == 1
    checks += 11
    b1 = bootstrap(patterns, "self-test", 25)
    b2 = bootstrap(patterns, "self-test", 25)
    assert b1 == b2
    assert b1["metrics"]["late_calibrated"]["residual_rescue"]["point"] is None
    checks += 2
    f1 = family_bootstrap({"one": patterns, "two": patterns}, "family-self-test", 5)
    f2 = family_bootstrap({"two": list(reversed(patterns)), "one": patterns}, "family-self-test", 5)
    assert f1 == f2
    assert f1["metrics"]["first_calibrated"]["coverage"]["point"] == 2 / 3
    assert point_summary(vec)["metrics"]["first_calibrated"]["coverage"]["lo"] is None
    checks += 3
    assert A.cp_upper(0, 100) < A.cp_upper(1, 100)
    assert A.exact_share((0.0, 0.0, 0.0, 100), 0)[2] == A.cp_upper(0, 100)
    assert clean_json(float("nan")) is None and clean_json(float("inf")) is None
    checks += 3
    print(f"held-out audit synthetic tests: {checks} passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--json", type=Path, default=HERE / "v2_heldout_audit.json")
    parser.add_argument("--tex-table", type=Path)
    parser.add_argument("--tex-numbers", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.test:
        self_test()
        return
    root = args.root.resolve()
    manifest, expect = resolve_manifest(root)
    assignments = {}
    split = {}
    for pool in ("bprod", "gsmbig_kept"):
        item_path = root / "lock/v2-items" / (pool + ".txt")
        ids = [x.strip() for x in item_path.read_text().splitlines() if x.strip()]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{item_path}: duplicate ids")
        assignments[pool] = split_ids(ids)
        rows = [f"{i}\t{assignments[pool][i]}" for i in sorted(ids)]
        split[pool] = {"counts": dict(Counter(assignments[pool].values())),
                       "assignment_sha256": hashlib.sha256(("\n".join(rows) + "\n").encode()).hexdigest()}
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    jobs = []
    for readout in ("strict", "corrected"):
        for model, model_spec in sorted(manifest["models"].items()):
            if readout == "corrected" and model != "afm-4.5b":
                continue
            for key, spec in sorted(model_spec["cells"].items()):
                pool, arm = key.split("/")
                jobs.append((model, model_spec["family"], model_spec["status"], pool, arm, spec, expect[model],
                             assignments[pool], readout))
    if args.workers == 1:
        cells = [cell for job in jobs for cell in cell_job(job)]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            cells = [cell for results in pool.map(cell_job, jobs) for cell in results]
    summaries = summarise(cells, args.workers)
    for cell in cells:
        del cell["_patterns"]
    data = {"design": {"seed": SEED, "bootstrap": NB, "lock": LOCK,
                       "rules": {"readable": 0.25, "use_lower": 0.05, "rescued_min": 100, "other_failed_min": 300,
                                 "first_minus_control_lower": 0.50, "second_share_upper": 0.10,
                                 "false_alarm_useful_max": 0.10},
                       "exact_release_matched_plant": "unavailable in protocol v2",
                       "matched_substitution": "exploratory native S7 and first-late probability-matched contrasts"},
            "split": split, "cells": cells, "family_summaries": summaries}
    data = clean_json(data)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(data, indent=1, sort_keys=True, allow_nan=False) + "\n")
    report(data)
    if args.tex_table or args.tex_numbers:
        if not (args.tex_table and args.tex_numbers):
            raise SystemExit("--tex-table and --tex-numbers must be given together")
        tex_outputs(data, args.tex_table, args.tex_numbers)


if __name__ == "__main__":
    main()
