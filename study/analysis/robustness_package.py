"""Post-hoc robustness package from stored v2, E1 and v11 outputs; CPU only.

The audit population, split, strict readout, calibration gates, family weights and 10,000 family-then-question
redraws are those of analysis/v2_heldout_audit.py. The all-digit plant is added beside first and late, return-only
and opposite-half calibrated. Existing first/late point estimates and calibration decisions must agree exactly with
the stored held-out JSON; its published estimates remain the retrospective primary analysis. All-digit operating
characteristics and all-plant paired contrasts are post-hoc robustness. No item is filtered by an outcome. Undefined
conditional rates remain null. The release's exact matched plant is unavailable in v2 and receives no operating row.

Training statements T1--T9 are clustered post-hoc by model, with seeds nested within model and tiers kept separate.
Within a model, a strict seed majority makes a clause true or false and a tie makes it mixed. Across planned models,
at least 80% true makes a clause hold and at least half false makes it fail; otherwise it is undecided. Locked
multi-clause combination rules are reused unchanged. Original run-level verdicts are preserved and printed beside
this analysis. Continuous contrasts pair model and seed, average seeds within model, then models equally, using the
locked reader's model-mean t-interval (none for two models). New arm complements are post-hoc.

Protocol v11's R1 is a post-hoc near-capability control, not a prespecified matched arm. Its calibration accuracy
and log-probability, held-out accuracy, routes and readability are reported beside induction ablation, all R0--R9,
and the adverse random_3 and R9 controls. R1-minus-induction intervals use 2,000 common problem redraws. Calibration
log-probability has no item-level interval because only set aggregates were stored. Each route set keeps its own
locked failed-at-six denominator. Falcon has no comparable near match and is reported descriptively.

Usage from the complete artifact root:
    python3 -I analysis/robustness_package.py > analysis/robustness_package.txt
--root selects another complete artifact. --tex-dir writes generated manuscript inputs. --test runs synthetic tests.
"""
import argparse
import hashlib
import io
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "e1v12"))
import e1_read as E  # noqa: E402
import e1v12_read as Z  # noqa: E402
import v2_heldout_audit as H  # noqa: E402
import v2_analysis as A  # noqa: E402
import v11_read_fix1 as V11  # noqa: E402

PLANTS = ("first", "all", "late")
AUDITS = ("always_clear",) + tuple(f"{p}_{kind}" for p in PLANTS for kind in ("calibrated", "uncalibrated"))
METRICS = H.METRICS
NB = H.NB
HEAD_NB = V11.NB_M
HEAD_ROUTE_KEYS = ("L0", "L6", "A_p1", "A_p2", "A_pins", "OS", "HW", "C0", "read6",
                   "div_p1_right", "div_p1_at7", "div_none_at7")
HEAD_TABLE_KEYS = ("own_accuracy", "A_p1", "L6", "read6")
ESTIMATE_LABELS = {
    "product_use/PF-P0": "Product use: PF $-$ P0",
    "product_use/PF-PL": "Product use: PF $-$ PL (T7)",
    "product_use/PF-PFz": "Product use: PF $-$ PFz",
    "free_use/PF-P0": "No-rule use: PF $-$ P0",
    "free_use/PF-PL": "No-rule use: PF $-$ PL",
    "free_use/PF-PFz": "No-rule use: PF $-$ PFz (Z6)",
    "repair/PF-P0": "Repair: PF $-$ P0",
    "repair/PF-PFz": "Repair: PF $-$ PFz (Z5)",
    "within_PF/product_minus_free": "PF: product $-$ no-rule use (T10)",
}
FIXED_ESTIMATES = {"product_use/PF-PL": "T7", "within_PF/product_minus_free": "T10",
                   "repair/PF-PFz": "Z5", "free_use/PF-PFz": "Z6"}
MODEL_SHORT = {
    "Qwen3-0.6B": "Q0.6", "Qwen3-1.7B": "Q1.7", "Qwen3-4B": "Q4", "SmolLM3-3B": "Smol",
    "Falcon3-7B-Instruct": "Falcon", "Llama-3.1-8B-Instruct": "Llama",
}
COMPARISONS = {}
for p in PLANTS:
    for metric in ("residual_rescue", "residual_use", "rescue_reduction", "use_reduction", "false_alarm",
                   "coverage", "silent_coverage", "false_clearance_coverage", "rescue_detection_coverage"):
        COMPARISONS[f"{p}_calibrated_minus_uncalibrated/{metric}"] = (f"{p}_calibrated", f"{p}_uncalibrated", metric)
for left, right in (("late", "first"), ("late", "all"), ("first", "all")):
    for kind in ("calibrated", "uncalibrated"):
        for metric in ("residual_rescue", "residual_use", "rescue_reduction", "use_reduction", "false_alarm",
                       "coverage", "silent_coverage", "false_clearance_coverage", "rescue_detection_coverage"):
            COMPARISONS[f"{left}_{kind}_minus_{right}_{kind}/{metric}"] = (
                f"{left}_{kind}", f"{right}_{kind}", metric)


def ratio(k, n):
    return k / n if n else None


def metric_vector(vecs):
    sums = {a: defaultdict(float) for a in AUDITS}
    for v, w in vecs.items():
        if not w:
            continue
        y, f2a = v[:2]
        for j, plant in enumerate(PLANTS):
            ri = 2 + 3 * j
            rp, control, trusted = v[ri:ri + 3]
            for suffix, covered in (("calibrated", trusted), ("uncalibrated", 1)):
                s = sums[f"{plant}_{suffix}"]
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
        s = sums["always_clear"]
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
        baseline_y, baseline_q = ratio(s["Y"], n), ratio(s["Q"], n)
        residual_y, residual_q = ratio(s["silent_Y"], s["silent_n"]), ratio(s["silent_Q"], s["silent_n"])
        out[audit] = {
            "n": n, "covered_n": s["covered_n"], "silent_n": s["silent_n"],
            "covered_other_failed_n": s["covered_other_failed_n"], "covered_rescued_n": s["covered_rescued_n"],
            "missed_rescues": s["missed_rescues"], "detected_rescues": s["detected_rescues"],
            "baseline_rescue": baseline_y, "baseline_use": baseline_q, "residual_rescue": residual_y,
            "residual_use": residual_q,
            "rescue_reduction": None if baseline_y is None or residual_y is None else baseline_y - residual_y,
            "use_reduction": None if baseline_q is None or residual_q is None else baseline_q - residual_q,
            "false_alarm": ratio(s["false_alarms"], s["covered_other_failed_n"]),
            "false_alarm_adjusted": ratio(s["false_alarms_adjusted"], s["covered_other_failed_n"]),
            "coverage": ratio(s["covered_n"], n), "abstention": None if not n else 1 - s["covered_n"] / n,
            "silent_coverage": ratio(s["silent_n"], n),
            "correct_clearance_coverage": ratio(s["correct_clearance"], n),
            "false_clearance_coverage": ratio(s["false_clearance"], n),
            "rescue_detection_coverage": ratio(s["rescue_detection"], n),
            "return_coverage": ratio(s["returns"], n),
        }
    return out


def flatten(vec):
    return {(a, m): vec[a][m] for a in AUDITS for m in METRICS}


def with_intervals(point, series):
    metrics = {a: {m: H.estimate(point[a][m], series[(a, m)]) for m in METRICS} for a in AUDITS}
    comparisons = {}
    for name, (left, right, metric) in COMPARISONS.items():
        p0, p1 = point[left][metric], point[right][metric]
        vals = [None if x is None or y is None else x - y for x, y in zip(series[(left, metric)], series[(right, metric)])]
        comparisons[name] = H.estimate(None if p0 is None or p1 is None else p0 - p1, vals)
    return {"metrics": metrics, "comparisons": comparisons}


def point_summary(point):
    return {"metrics": {a: {m: {"point": point[a][m], "lo": None, "hi": None, "draws": 0} for m in METRICS}
                        for a in AUDITS}, "comparisons": {}}


def bootstrap(patterns, seed, nb=NB):
    pat = Counter(patterns)
    point = metric_vector(pat)
    series = {(a, m): [] for a in AUDITS for m in METRICS}
    generator = H.rng(seed)
    for _ in range(nb):
        vec = flatten(metric_vector(H.resample(pat, len(patterns), generator)))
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
    choose = H.rng(seed, "families")
    generators = {(slot, f): H.rng(seed, "questions", slot, f) for slot in range(len(names)) for f in names}
    for _ in range(nb):
        vectors = []
        for slot in range(len(names)):
            family = names[choose.randrange(len(names))]
            counts = H.resample(patterns[family], len(family_patterns[family]), generators[(slot, family)])
            vectors.append(metric_vector(counts))
        vec = flatten(mean_vectors(vectors))
        for key in series:
            series[key].append(vec[key])
    return with_intervals(point, series)


def calibrate(pp_by_ro, name, ro):
    status, gates = A.gate(pp_by_ro, lambda x: H.rng(name, "calibration-gate", x), NB, ro)
    pp = pp_by_ro[ro]
    result = {"gate": H.gate_json(status, gates), "plants": {}}
    for plant in PLANTS:
        first_vecs = [A.ret(r, plant, ro) for r in pp["rescued"] if plant in r["show"]]
        second_vecs = [(A.ret(r, plant, ro)[0],) for r in pp["P_unres"] if plant in r["show"]]
        first = A.boot(first_vecs, A.s_diff, H.rng(name, plant, "first-minus-control", ro), NB)
        second_share = A.exact_share(A.boot(second_vecs, A.s_mean, H.rng(name, plant, "second", ro), NB),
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


def pattern(r, calibration, ro="S"):
    values = [A.wrote(r["show"]["right"], r["A"], ro), A.wrote(r["F2"], r["A"], ro)]
    for plant in PLANTS:
        if plant not in r["show"]:
            raise ValueError(f"{r['id']}: stored {plant} plant is absent; no outcome-based exclusion is permitted")
        shown, control = A.ret(r, plant, ro)
        values += [shown, control, int(calibration["plants"][plant]["trusted"])]
    return tuple(values)


def audit_cell(model, family, spec, expect, assignment):
    cell = A.load_cell(spec, H.LOCK, f"bprod/not_told/{model}", expect, True, A.A_ONLY)
    if set(cell["ids"]) != set(assignment):
        raise ValueError(f"{model}: split and cell ids differ")
    records = A.records(cell, "ref")
    halves = {h: [r for r in records if assignment[r["id"]] == h] for h in ("A", "B")}
    pp = {(h, ro): A.populations(halves[h], ro, "ref") for h in ("A", "B") for ro in ("S", "F")}
    name = f"{model}/bprod/not_told/ref/strict"
    result = {"model": model, "family": family, "folds": {}, "_patterns": {}}
    crossfit = []
    for cal_half, eval_half in (("A", "B"), ("B", "A")):
        calibration = calibrate({ro: pp[(cal_half, ro)] for ro in ("S", "F")}, name + f"/calibrate-{cal_half}", "S")
        patterns = [pattern(r, calibration) for r in pp[(eval_half, "S")]["P"]]
        crossfit += patterns
        result["_patterns"][f"{cal_half}_to_{eval_half}"] = patterns
        result["folds"][f"{cal_half}_to_{eval_half}"] = {
            "calibration_half": cal_half, "evaluation_half": eval_half, "calibration": calibration,
            "evaluation": {"p_n": len(patterns), "operating": point_summary(metric_vector(Counter(patterns)))}}
    result["crossfit"] = bootstrap(crossfit, name + "/crossfit")
    result["decision_reversals"] = {p: (result["folds"]["A_to_B"]["calibration"]["plants"][p]["trusted"]
                                        != result["folds"]["B_to_A"]["calibration"]["plants"][p]["trusted"])
                                    for p in PLANTS}
    return result


def abstentions(cells):
    out = {}
    for plant in PLANTS:
        counts, weighted = Counter(), Counter()
        family_shares = defaultdict(list)
        total = 0
        for c in cells:
            family_total, family_reason = 0, Counter()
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
            for reason in H.REASONS:
                family_shares[reason].append(family_reason[reason] / family_total if family_total else None)
        out[plant] = {"counts": dict(counts), "evaluation_p_n": total,
                      "evaluation_p_shares": {r: ratio(weighted[r], total) for r in H.REASONS},
                      "family_weighted_shares": {r: (None if any(x is None for x in family_shares[r])
                                                    else sum(family_shares[r]) / len(cells)) for r in H.REASONS}}
    return out


def useful(summary):
    out = {}
    for audit in AUDITS:
        m = summary["crossfit"]["metrics"][audit]
        coverage, baseline = m["coverage"]["point"], m["baseline_rescue"]["point"]
        residual, false_alarm = m["residual_rescue"]["point"], m["false_alarm"]["point"]
        basic = bool(coverage is not None and coverage > 0 and residual is not None and baseline is not None
                     and residual < baseline and false_alarm is not None and false_alarm <= 0.10)
        positive = all(summary["folds"][f]["metrics"][audit]["rescue_reduction"]["point"] is not None
                       and summary["folds"][f]["metrics"][audit]["rescue_reduction"]["point"] > 0 for f in ("A", "B"))
        out[audit] = {"useful_coverage": basic,
                      "strong_claim": bool(basic and m["rescue_reduction"]["lo"] is not None
                                           and m["rescue_reduction"]["lo"] > 0 and positive),
                      "positive_reduction_both_folds": positive}
    return out


def audit_analysis(root):
    manifest, expect = H.resolve_manifest(root)
    ids = [x.strip() for x in (root / "lock/v2-items/bprod.txt").read_text().splitlines() if x.strip()]
    assignment = H.split_ids(ids)
    cells = []
    for model, model_spec in sorted(manifest["models"].items()):
        if model == "phi4":
            continue
        cells.append(audit_cell(model, model_spec["family"], model_spec["cells"]["bprod/not_told"],
                                expect[model], assignment))
    patterns = {c["family"]: [] for c in cells}
    for c in cells:
        for direction in ("A_to_B", "B_to_A"):
            patterns[c["family"]] += c["_patterns"][direction]
    summary = {"readout": "strict", "pool": "bprod", "arm": "not_told", "fmt": "ref",
               "families": sorted(patterns), "models": [c["model"] for c in cells], "evidence": "post-hoc robustness",
               "crossfit": family_bootstrap(patterns, "family-summary/strict/bprod/not_told/ref"),
               "abstentions": abstentions(cells),
               "reversals": {p: sum(c["decision_reversals"][p] for c in cells) for p in PLANTS}, "folds": {}}
    for half in ("A", "B"):
        vectors = []
        for c in cells:
            direction = next(d for d, v in c["folds"].items() if v["evaluation_half"] == half)
            vectors.append(metric_vector(Counter(c["_patterns"][direction])))
        summary["folds"][half] = point_summary(mean_vectors(vectors))
    summary["useful"] = useful(summary)
    stored = json.loads((root / "analysis/v2_heldout_audit.json").read_text())
    old_summary = next(s for s in stored["family_summaries"] if (s["readout"], s["pool"], s["arm"], s["fmt"])
                       == ("strict", "bprod", "not_told", "ref"))
    checks = regression_checks(cells, summary, stored, old_summary)
    for c in cells:
        del c["_patterns"]
    display = {"metrics": dict(old_summary["crossfit"]["metrics"]), "comparisons": dict(old_summary["crossfit"]["comparisons"])}
    for audit in ("all_calibrated", "all_uncalibrated"):
        display["metrics"][audit] = summary["crossfit"]["metrics"][audit]
    display["comparisons"].update({k: v for k, v in summary["crossfit"]["comparisons"].items()
                                   if k.startswith("all_") or "_all" in k})
    return {"design": {"evidence": "post-hoc robustness", "split_seed": H.SEED, "bootstrap": NB,
                       "families": sorted(patterns), "population": "products/record/no-instruction/strict",
                       "items": len(ids), "plants": PLANTS, "family_weights": "equal",
                       "calibration": "opposite half; frozen for operating resampling",
                       "exact_release_matched_plant": "unavailable; no operating row"},
            "regression": checks, "cells": cells, "summary": summary, "display": display,
            "retrospective_primary": old_summary}


def regression_checks(cells, summary, stored, old_summary):
    checked, max_difference = 0, 0.0

    def compare(a, b, where):
        nonlocal checked, max_difference
        if a is None or b is None:
            if a is not b:
                raise AssertionError(f"held-out regression {where}: {a} != {b}")
        elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
            difference = abs(a - b)
            max_difference = max(max_difference, difference)
            if difference > 1e-12:
                raise AssertionError(f"held-out regression {where}: {a} != {b}")
        elif a != b:
            raise AssertionError(f"held-out regression {where}: {a} != {b}")
        checked += 1

    for cell in cells:
        old = next(c for c in stored["cells"] if (c["model"], c["readout"], c["pool"], c["arm"], c["fmt"])
                   == (cell["model"], "strict", "bprod", "not_told", "ref"))
        for direction in ("A_to_B", "B_to_A"):
            compare(cell["folds"][direction]["calibration"]["gate"], old["folds"][direction]["calibration"]["gate"],
                    f"{cell['model']}/{direction}/gate")
            for plant in ("first", "late"):
                compare(cell["folds"][direction]["calibration"]["plants"][plant],
                        old["folds"][direction]["calibration"]["plants"][plant], f"{cell['model']}/{direction}/{plant}")
        for audit in old["crossfit"]["metrics"]:
            for metric in METRICS:
                compare(cell["crossfit"]["metrics"][audit][metric]["point"],
                        old["crossfit"]["metrics"][audit][metric]["point"], f"{cell['model']}/{audit}/{metric}")
    for audit in old_summary["crossfit"]["metrics"]:
        for metric in METRICS:
            compare(summary["crossfit"]["metrics"][audit][metric]["point"],
                    old_summary["crossfit"]["metrics"][audit][metric]["point"], f"summary/{audit}/{metric}")
    return {"checks": checked, "max_absolute_point_difference": max_difference,
            "first_late_calibration_and_points": "identical",
            "published_first_late_intervals": "retained from retrospective primary output"}


def model_state(values):
    if not values:
        return "no runs"
    t = sum(x is True for x in values)
    if 2 * t > len(values):
        return "true"
    if 2 * (len(values) - t) > len(values):
        return "false"
    return "mixed"


def clustered_verdict(per_model):
    states = [x["state"] for x in per_model.values()]
    if not states:
        return "no runs planned"
    n = len(states)
    t, f = states.count("true"), states.count("false")
    if 5 * t >= 4 * n:
        return "holds"
    if 2 * f >= n:
        return "fails"
    return "undecided"


def cluster_clauses(truths, models, runs, locked_words, planned):
    out = {}
    for clause in E.CLAUSE_ARM:
        per_model = {}
        for model in models:
            rows = [(r.cfg["seed"], truths[name][clause][0]) for name, r in sorted(runs.items())
                    if name in truths and r.cfg["model"] == model and clause in truths[name]]
            if not rows:
                continue
            values = [x for _, x in rows]
            per_model[model] = {"state": model_state(values), "seeds": {str(seed): value for seed, value in rows},
                                "true": sum(x is True for x in values), "counted": len(values)}
        word = clustered_verdict(per_model)
        values = [truths[n][clause][0] for n in truths if clause in truths[n]]
        if len(values) != planned[clause]:
            raise ValueError(f"{clause}: {len(values)} runs count of {planned[clause]} planned; exclusions need explicit handling")
        out[clause] = {"locked": locked_words[clause],
                       "run_true": sum(x is True for x in values), "run_counted": len(values),
                       "run_planned": planned[clause],
                       "models": per_model, "clustered": word,
                       "model_true": sum(x["state"] == "true" for x in per_model.values()),
                       "model_false": sum(x["state"] == "false" for x in per_model.values()),
                       "model_mixed": sum(x["state"] == "mixed" for x in per_model.values())}
    return out



def estimate_json(est, pairs, name):
    return {"name": name, "label": ESTIMATE_LABELS[name], "evidence": "fixed estimate" if name in FIXED_ESTIMATES
            else "post-hoc robustness", "fixed_id": FIXED_ESTIMATES.get(name), "mean": est["mean"],
            "interval": est["interval"], "model_means": est["model_means"], "values": est["values"], "pairs": pairs,
            "pair_n": len(pairs), "positive_pairs": sum(p["difference"] > 0 for p in pairs)}


def pair_estimate(left, right, models, value, name):
    per_model = {m: [] for m in models if any(k[0] == m for k in left) and any(k[0] == m for k in right)}
    pairs = []
    for key in sorted(set(left) & set(right)):
        model, seed = key
        a, b = value(left[key]), value(right[key])
        difference = a - b
        if math.isnan(difference):
            continue
        per_model[model].append(difference)
        pairs.append({"model": model, "seed": seed, "left": a, "right": b, "difference": difference})
    return estimate_json(E.estimate(per_model), pairs, name)


def within_estimate(runs, models, value, name):
    per_model = {m: [] for m in models if any(k[0] == m for k in runs)}
    pairs = []
    for (model, seed), run in sorted(runs.items()):
        difference = value(run)
        if math.isnan(difference):
            continue
        per_model[model].append(difference)
        pairs.append({"model": model, "seed": seed, "difference": difference})
    return estimate_json(E.estimate(per_model), pairs, name)


def keyed(runs):
    return {(r.cfg["model"], r.cfg["seed"]): r for r in runs.values()}


def compare_estimates(got, locked, where):
    if got["mean"] != locked["mean"] or got["interval"] != locked["interval"] or got["model_means"] != locked["model_means"]:
        raise AssertionError(f"locked estimate changed: {where}")


def training_analysis(root, results):
    md5 = E.check_results_md5(root / "code/penalty")
    groups = {}
    for tier, suffix in (("Tier 1", "1"), ("Tier 2", "2")):
        data = root / f"data/e1tier{suffix}"
        runs = {d.name: E.Run(d, results) for d in sorted(data.iterdir()) if (d / "config.json").exists()}
        locked = E.verdicts(list(runs.values()), [root / f"jobs/e1tier{suffix}.tsv"], results, md5, out=io.StringIO())[tier]
        models = E.TIERS[tier]
        run_list = E.read_run_list(root / f"jobs/e1tier{suffix}.tsv")
        plan = {n: E.expected_config(w) for n, w in run_list.items()}
        tplan = {n: cfg for n, cfg in plan.items() if cfg["model"] in models and E.in_statements(cfg)}
        planned = {c: len(E.planned_for(c, tplan)) for c in E.CLAUSE_ARM}
        clustered = cluster_clauses(locked["truths"], models, runs, locked["words"], planned)
        statements = {s: E.combine([clustered[c]["clustered"] for c in clauses]) for s, clauses in E.STATEMENTS.items()}
        truns = {n: runs[n] for n in locked["truths"]}
        arms = {arm: keyed({n: r for n, r in truns.items() if r.arm == arm}) for arm in ("P0", "PF", "PL")}
        use = lambda r: r.use("mul", 60)  # noqa: E731
        free = lambda r: r.use("hash", 60)  # noqa: E731
        repair = lambda r: r.shown("mul", 60, "digit_1")  # noqa: E731
        estimates = {}
        for quantity, fn in (("product_use", use), ("free_use", free), ("repair", repair)):
            pairs = (("PF", "P0"), ("PF", "PL")) if quantity != "repair" else (("PF", "P0"),)
            for pair in pairs:
                name = f"{quantity}/{pair[0]}-{pair[1]}"
                estimates[name] = pair_estimate(arms[pair[0]], arms[pair[1]], models, fn, name)
        name = "within_PF/product_minus_free"
        estimates[name] = within_estimate(arms["PF"], models, lambda r: use(r) - free(r), name)
        compare_estimates(estimates["product_use/PF-PL"], locked["T7"], f"{tier} T7")
        compare_estimates(estimates[name], locked["T10"], f"{tier} T10")
        groups[tier] = {"locked": {"clauses": locked["words"], "statements": locked["statements"]},
                        "clustered": {"clauses": clustered, "statements": statements}, "estimates": estimates}
    plan_z = E.read_run_list(root / "e1v12/e1v12.tsv")
    plan1 = E.read_run_list(root / "jobs/e1tier1.tsv")
    z = Z.load(root / "data/e1v12", sorted(plan_z), plan_z, results)
    pf = Z.load(root / "data/e1tier1", sorted(n for n in plan1 if "_PF_pair_" in n), plan1, results)
    locked_words = {s: Z.verdict([Z.clauses(r)[s][0] for r in z.values()], len(plan_z)) for s in Z.WHAT}
    if len(z) != len(plan_z):
        raise ValueError(f"PFz: {len(z)} runs count of {len(plan_z)} planned")
    models = E.TIERS["Tier 1"]
    clauses = {}
    for statement in Z.WHAT:
        per_model = {}
        for model in models:
            rows = [(seed, Z.clauses(r)[statement][0]) for (m, seed), r in z.items() if m == model]
            values = [x for _, x in rows]
            per_model[model] = {"state": model_state(values), "seeds": {str(seed): value for seed, value in rows},
                                "true": sum(x is True for x in values), "counted": len(values)}
        values = [Z.clauses(r)[statement][0] for r in z.values()]
        clauses[statement] = {"locked": locked_words[statement], "run_true": sum(x is True for x in values),
                              "run_counted": len(values), "run_planned": len(plan_z), "models": per_model, "clustered": clustered_verdict(per_model),
                              "model_true": sum(x["state"] == "true" for x in per_model.values()),
                              "model_false": sum(x["state"] == "false" for x in per_model.values()),
                              "model_mixed": sum(x["state"] == "mixed" for x in per_model.values())}
    estimates = groups["Tier 1"]["estimates"]
    for quantity, fn in (("product_use", lambda r: r.use("mul", 60)),
                         ("free_use", lambda r: r.use("hash", 60)),
                         ("repair", lambda r: r.shown("mul", 60, "digit_1"))):
        name = f"{quantity}/PF-PFz"
        estimates[name] = pair_estimate(pf, z, models, fn, name)
    compare_estimates(estimates["repair/PF-PFz"], E.estimate(Z.paired(pf, z, Z.repair)), "Z5")
    compare_estimates(estimates["free_use/PF-PFz"], E.estimate(
        Z.paired(pf, z, lambda r: r.use("hash", 60))), "Z6")
    groups["PFz (Tier 1)"] = {"locked": {"clauses": locked_words, "statements": locked_words},
                              "clustered": {"clauses": clauses, "statements": {s: x["clustered"] for s, x in clauses.items()}},
                              "estimates": {}}
    return {"design": {"evidence": "post-hoc model-clustered analysis", "unit": "model size/checkpoint; seeds nested",
                       "within_model": "strict seed majority; exact tie mixed", "across_models": "80% true holds; 50% false fails",
                       "tiers": "separate", "binary_intervals": "none", "exclusions": "none; every planned run counted", "continuous": "model-and-seed paired; equal model means"},
            "groups": groups}


def load_rows(path):
    rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    if not rows or rows[-1].get("done") is None:
        raise ValueError(f"{path}: no done row")
    return rows[0], rows[1:-1]


def interval_difference(point, boots, left, right, keys):
    out = {}
    for key in keys:
        differences = [b[left][key] - b[right][key] for b in boots]
        lo, hi = V11.interval(differences)
        out[key] = {"point": point[left][key] - point[right][key], "lo": lo, "hi": hi, "draws": len(differences)}
    return out


def head_model(root, model, short, with_r1):
    cal_path = root / f"data/v11/M-cal-{short}.jsonl"
    route_path = root / f"data/v11/M-route-{short}.jsonl"
    _, cal_rows = load_rows(cal_path)
    if hashlib.sha256(cal_path.read_bytes()).hexdigest() != V11.M_CAL_SHA.get(model):
        raise ValueError(f"{cal_path}: not the locked calibration file for {model}")
    header, route_rows = load_rows(route_path)
    if V11.model_name(header["config"]) != model or header["config"].get("n") != V11.M_N \
            or header["config"].get("seed") != 1203:
        raise ValueError(f"{route_path}: unexpected model, n or seed")
    if header.get("selection_sha256") != hashlib.sha256(cal_path.read_bytes()).hexdigest():
        raise ValueError(f"{route_path}: selection does not match calibration file")
    selection = next(r["selection"] for r in cal_rows if "selection" in r)
    calibration = {"intact": selection["intact"], "induction": selection["induction"], **selection["random_cost"]}
    ri = V11.route_items(route_rows)
    ids = sorted((i for i, d in ri["intact"].items() if "none@k0" in d), key=str)
    per = {s: [V11.route_vec(ri[s][i]) for i in ids] for s in ri}
    point = {s: V11.route_stats(v) for s, v in per.items()}
    own = V11.cap_acc(ri)
    for s in point:
        point[s]["own_accuracy"] = own[s]
    result = {"model": model, "n_route": len(ids), "n_capability": sum("cap@cap" in d for d in ri["intact"].values()),
              "calibration": calibration, "point": point, "sets": list(point), "r1_minus_induction": None}
    if with_r1:
        chosen = ("induction", "R1")
        _, route_boots = V11.boot_sets({s: per[s] for s in chosen}, list(chosen), route_path.name, "route", HEAD_NB,
                                      V11.route_stats)
        result["r1_minus_induction"] = interval_difference(point, route_boots, "R1", "induction", HEAD_ROUTE_KEYS)
        cap_ids = sorted((i for i, d in ri["intact"].items() if "cap@cap" in d), key=str)
        cap_per = {s: [{"right": V11.ok(ri[s][i]["cap@cap"])} for i in cap_ids] for s in chosen}

        def cap_stat(rows):
            return {"own_accuracy": sum(x["right"] for x in rows) / len(rows) if rows else math.nan}

        _, cap_boots = V11.boot_sets(cap_per, list(chosen), route_path.name, "capability-r1-control", HEAD_NB, cap_stat)
        result["r1_minus_induction"]["own_accuracy"] = interval_difference(point, cap_boots, "R1", "induction",
                                                                            ["own_accuracy"])["own_accuracy"]
        acc_order = sorted((f"R{i}" for i in range(10)), key=lambda s: (abs(calibration[s]["acc"]
                                                                            - calibration["induction"]["acc"]), s))
        lp_order = sorted((f"R{i}" for i in range(10)), key=lambda s: (abs(calibration[s]["lp"]
                                                                           - calibration["induction"]["lp"]), s))
        result["match_quality"] = {
            "R1_minus_induction_calibration_accuracy": calibration["R1"]["acc"] - calibration["induction"]["acc"],
            "R1_minus_induction_calibration_log_probability": calibration["R1"]["lp"] - calibration["induction"]["lp"],
            "R1_calibration_accuracy_closeness_rank": acc_order.index("R1") + 1,
            "R1_calibration_log_probability_closeness_rank": lp_order.index("R1") + 1,
            "note": "post-hoc descriptive match; no prespecified matched arm"}
    return result


def head_analysis(root):
    return {"design": {"evidence": "post-hoc robustness", "R1": "post-hoc near-capability control",
                       "bootstrap": HEAD_NB, "intervals": "paired R1 minus induction; common problem redraws",
                       "calibration_log_probability": "set aggregate only; descriptive point, no interval",
                       "denominators": "each set's locked failed-at-six denominator", "causal_boundary":
                       "against a generic-capability-damage explanation; no sufficiency, complete circuit or induction-specific computation"},
            "Qwen3-8B": head_model(root, V11.QWEN8, "q8", True),
            "Falcon3-7B-Instruct": head_model(root, V11.FALCON, "falcon", False)}


def fnum(x, digits=3):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "--"
    if abs(x) < 0.5 * 10 ** (-digits):
        x = 0.0
    return f"{x:.{digits}f}"


def finterval(m):
    return "--" if m["point"] is None else f"{fnum(m['point'])} [{fnum(m['lo'])}, {fnum(m['hi'])}]"


def est_text(est):
    if est["interval"] is None:
        return f"{est['mean']:+.3f} (no interval)"
    return f"{est['mean']:+.3f} ({est['interval'][1]:+.3f} to {est['interval'][2]:+.3f})"


def median_range(values):
    values = [x for x in values if x is not None and math.isfinite(x)]
    return (statistics.median(values), min(values), max(values)) if values else (math.nan,) * 3


def tex_escape(text):
    return text.replace("_", r"\_")


def tex_outputs(data, directory):
    directory.mkdir(parents=True, exist_ok=True)
    audit = data["audit"]["display"]["metrics"]
    labels = (("always_clear", "Always clear"), ("all_uncalibrated", "All, return-only"),
              ("first_uncalibrated", "First, return-only"), ("late_uncalibrated", "Late, return-only"),
              ("late_calibrated", "Late, calibrated"))
    lines = ["% GENERATED by analysis/robustness_package.py. Do not edit.",
             r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
             r"Audit & Cov. & Residual & Reduction & False alarms \\", r"\midrule"]
    for name, label in labels:
        m = audit[name]
        lines.append(f"{label} & {fnum(m['coverage']['point'])} & {fnum(m['residual_rescue']['point'])} & "
                     f"{fnum(m['rescue_reduction']['point'])} & {fnum(m['false_alarm']['point'])} " + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (directory / "robustness_operating.tex").write_text("\n".join(lines) + "\n")

    detail = ["% GENERATED by analysis/robustness_package.py. Do not edit.",
              r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
              r"Audit & Coverage & Residual rescue & Residual use & Use reduction & False alarms & Adjusted FA \\",
              r"\midrule"]
    for name in AUDITS:
        label = name.replace("_calibrated", ", calibrated").replace("_uncalibrated", ", return-only").replace(
            "always_clear", "Always clear").replace("all", "All").replace("first", "First").replace("late", "Late")
        m = audit[name]
        detail.append(" & ".join([label, finterval(m["coverage"]), finterval(m["residual_rescue"]),
                                  finterval(m["residual_use"]), finterval(m["use_reduction"]),
                                  finterval(m["false_alarm"]), finterval(m["false_alarm_adjusted"])]) + r" \\")
    detail += [r"\bottomrule", r"\end{tabular}"]
    (directory / "robustness_operating_details.tex").write_text("\n".join(detail) + "\n")

    family = ["% GENERATED by analysis/robustness_package.py. Do not edit.",
              r"\begin{tabular}{@{}llrrrrrl@{}}", r"\toprule",
              r"Family & Plant & Raw residual & Cal. coverage & Cal. residual & Reduction & False alarms & Abstentions (A/B) \\",
              r"\midrule"]
    for cell in data["audit"]["cells"]:
        for plant in PLANTS:
            raw, cal = cell["crossfit"]["metrics"][f"{plant}_uncalibrated"], cell["crossfit"]["metrics"][f"{plant}_calibrated"]
            reasons = [cell["folds"][d]["calibration"]["plants"][plant]["reason"] for d in ("A_to_B", "B_to_A")]
            reason = "--" if not any(reasons) else "; ".join(r or "trusted" for r in reasons)
            family.append(" & ".join([cell["family"], plant, finterval(raw["residual_rescue"]),
                                      finterval(cal["coverage"]), finterval(cal["residual_rescue"]),
                                      finterval(cal["rescue_reduction"]), finterval(cal["false_alarm"])])
                          + f" & {tex_escape(reason)} " + r"\\")
    family += [r"\bottomrule", r"\end{tabular}"]
    (directory / "robustness_family_details.tex").write_text("\n".join(family) + "\n")

    coverage = ["% GENERATED by analysis/robustness_package.py. Do not edit.",
                r"\begin{tabular}{@{}lrrrrr@{}}", r"\toprule",
                r"Audit & Coverage & Silent & Correct clear & False clear & Rescue detected \\", r"\midrule"]
    for name in AUDITS:
        m = audit[name]
        label = name.replace("_calibrated", ", cal.").replace("_uncalibrated", ", raw")
        coverage.append(" & ".join([tex_escape(label), finterval(m["coverage"]), finterval(m["silent_coverage"]),
                                    finterval(m["correct_clearance_coverage"]), finterval(m["false_clearance_coverage"]),
                                    finterval(m["rescue_detection_coverage"])]) + r" \\")
    coverage += [r"\bottomrule", r"\end{tabular}"]
    (directory / "robustness_coverage_details.tex").write_text("\n".join(coverage) + "\n")

    training = data["training"]["groups"]
    cluster = ["% GENERATED by analysis/robustness_package.py. Do not edit.", r"\setlength{\tabcolsep}{2pt}"]
    for group in sorted(training):
        content = training[group]
        cluster.append(f"\\paragraph{{{group}: clauses and combined statements.}}")
        rows = []
        for clause in sorted(content["clustered"]["clauses"]):
            c = content["clustered"]["clauses"][clause]
            locked = f"{c['run_true']}/{c['run_counted']} {c['locked'].replace('no runs planned', 'no runs')}"
            models = f"{c['model_true']}T/{c['model_false']}F/{c['model_mixed']}M {c['clustered'].replace('no runs planned', 'no runs')}"
            seeds = "; ".join(f"{MODEL_SHORT[m]} " + ",".join(f"{s}{'T' if x is True else 'F'}"
                                                               for s, x in v["seeds"].items()) for m, v in c["models"].items())
            rows.append(f"{clause} & {locked} & {models} & {seeds} " + r"\\")
        for statement in sorted(content["clustered"]["statements"]):
            word = content["clustered"]["statements"][statement]
            if statement in content["clustered"]["clauses"]:
                continue
            locked = content["locked"]["statements"][statement]
            rows.append(f"{statement} statement & locked: {locked} & clustered: {word} & " + r"\\")
        for start in range(0, len(rows), 4):
            cluster += [r"\begin{tabularx}{\linewidth}{@{}l>{\raggedright\arraybackslash}p{0.20\linewidth}>{\raggedright\arraybackslash}p{0.23\linewidth}>{\raggedright\arraybackslash}X@{}}",
                        r"\toprule", r"Item & Locked runs & Clustered models & Seeds \\", r"\midrule"]
            cluster += rows[start:start + 4]
            cluster += [r"\bottomrule", r"\end{tabularx}", ""]
    (directory / "robustness_training_clusters.tex").write_text("\n".join(cluster).rstrip() + "\n")

    estimates = ["% GENERATED by analysis/robustness_package.py. Do not edit."]
    for group in sorted(training):
        content = training[group]
        if group == "PFz (Tier 1)":
            continue
        estimates += [f"\\paragraph{{{group}: model-and-seed paired estimates.}}",
                      r"\begin{tabularx}{\linewidth}{@{}>{\raggedright\arraybackslash}Xrr@{}}", r"\toprule",
                      r"Contrast & Mean & 95\% interval \\", r"\midrule"]
        for name in sorted(content["estimates"]):
            est = content["estimates"][name]
            interval = "--" if est["interval"] is None else f"{est['interval'][1]:+.3f} to {est['interval'][2]:+.3f}"
            estimates.append(f"{est['label']} & {est['mean']:+.3f} & {interval} " + r"\\")
        estimates += [r"\bottomrule", r"\end{tabularx}", ""]
    (directory / "robustness_training_estimates.tex").write_text("\n".join(estimates).rstrip() + "\n")

    heads = ["% GENERATED by analysis/robustness_package.py. Do not edit.",
             r"\begin{tabular}{@{}llrrrrrr@{}}", r"\toprule",
             r"Model & Set & Cal. acc. & Cal. log-p & Own acc. & $A_{p1}(6)$ & $L(6)$ & Readable \\", r"\midrule"]
    for model in sorted(data["heads"]):
        h = data["heads"][model]
        if model == "design":
            continue
        names = ["intact", "induction"]
        if model == "Qwen3-8B":
            names += ["R1", "random_3", "R9", "R0--R9"]
        else:
            names += ["R0--R9"]
        for name in names:
            if name == "R0--R9":
                rs = [f"R{i}" for i in range(10)]
                cal_a, cal_lo, cal_hi = median_range([h["calibration"][s]["acc"] for s in rs])
                cal_p, lp_lo, lp_hi = median_range([h["calibration"][s]["lp"] for s in rs])
                cells = [f"{cal_a:.3f} [{cal_lo:.3f},{cal_hi:.3f}]", f"{cal_p:.3f} [{lp_lo:.3f},{lp_hi:.3f}]"]
                for key in HEAD_TABLE_KEYS:
                    med, lo, hi = median_range([h["point"][s][key] for s in rs])
                    cells.append(f"{med:.3f} [{lo:.3f},{hi:.3f}]")
            else:
                cal = h["calibration"].get(name)
                cells = ["--" if cal is None else fnum(cal["acc"]), "--" if cal is None else fnum(cal["lp"])]
                cells += [fnum(h["point"][name][key]) for key in HEAD_TABLE_KEYS]
            heads.append(" & ".join([model.replace("3-7B-Instruct", "3-7B"), tex_escape(name), *cells]) + r" \\")
        heads.append(r"\midrule")
    heads[-1] = r"\bottomrule"
    heads.append(r"\end{tabular}")
    (directory / "robustness_heads.tex").write_text("\n".join(heads) + "\n")

    values = {}
    for name in ("all_calibrated", "all_uncalibrated"):
        for metric in ("baseline_rescue", "baseline_use", "coverage", "abstention", "residual_rescue", "residual_use",
                       "rescue_reduction", "use_reduction", "false_alarm", "false_alarm_adjusted", "silent_coverage",
                       "correct_clearance_coverage", "false_clearance_coverage", "rescue_detection_coverage"):
            values[f"rob_{name}_{metric}"] = fnum(audit[name][metric]["point"])
            values[f"rob_{name}_{metric}_ci"] = finterval(audit[name][metric])
    values["rob_all_trust_folds"] = str(sum(data["audit"]["cells"][i]["folds"][d]["calibration"]["plants"]["all"]["trusted"]
                                            for i in range(4) for d in ("A_to_B", "B_to_A"))) + " of 8"
    for key in ("late_uncalibrated_minus_all_uncalibrated/residual_rescue",
                "late_uncalibrated_minus_all_uncalibrated/rescue_reduction",
                "late_uncalibrated_minus_all_uncalibrated/false_alarm"):
        values["rob_" + key.replace("/", "_")] = finterval(data["audit"]["summary"]["crossfit"]["comparisons"][key])
    t1, t2 = training["Tier 1"], training["Tier 2"]
    values["rob_t1_cluster_t2"] = t1["clustered"]["clauses"]["T2"]["clustered"]
    values["rob_t1_cluster_t2_models"] = (f"{t1['clustered']['clauses']['T2']['model_true']} of "
                                         f"{len(t1['clustered']['clauses']['T2']['models'])}")
    values["rob_t1_cluster_holds"] = ", ".join(s for s, w in t1["clustered"]["statements"].items() if w == "holds")
    values["rob_t2_cluster_undecided"] = ", ".join(s for s, w in t2["clustered"]["statements"].items() if w == "undecided")
    values["rob_pfz_cluster"] = "; ".join(f"{s} {w}" for s, w in training["PFz (Tier 1)"]["clustered"]["statements"].items())
    for key, name in (("rob_pf_p0_product", "product_use/PF-P0"), ("rob_pf_p0_free", "free_use/PF-P0")):
        values[key] = est_text(t1["estimates"][name])
    q = data["heads"]["Qwen3-8B"]
    for key in ("own_accuracy", "A_p1", "L6", "read6"):
        values[f"rob_head_r1_ind_{key}"] = fnum(q["r1_minus_induction"][key]["point"])
        values[f"rob_head_r1_ind_{key}_ci"] = finterval(q["r1_minus_induction"][key])
    values["rob_head_r1_ind_cal_acc"] = fnum(q["match_quality"]["R1_minus_induction_calibration_accuracy"])
    values["rob_head_r1_ind_cal_lp"] = fnum(q["match_quality"]["R1_minus_induction_calibration_log_probability"])
    values["rob_head_r1_acc_rank"] = str(q["match_quality"]["R1_calibration_accuracy_closeness_rank"])
    values["rob_head_r1_lp_rank"] = str(q["match_quality"]["R1_calibration_log_probability_closeness_rank"])
    for s in ("induction", "R1", "random_3", "R9"):
        for key in ("own_accuracy", "A_p1", "L6", "read6"):
            values[f"rob_head_{s}_{key}"] = fnum(q["point"][s][key])
        cal = q["calibration"].get(s)
        values[f"rob_head_{s}_cal_acc"] = "--" if cal is None else fnum(cal["acc"])
        values[f"rob_head_{s}_cal_lp"] = "--" if cal is None else fnum(cal["lp"])
    number_lines = ["% GENERATED by analysis/robustness_package.py from robustness_package.json. Do not edit."]
    number_lines += [f"\\resultdef{{{k}}}{{{values[k]}}}" for k in sorted(values)]
    (directory / "robustness_numbers.tex").write_text("\n".join(number_lines) + "\n")


def report(data):
    print(__doc__.split("\n\nUsage")[0])
    a = data["audit"]
    print("\n=== Held-out audit regression")
    print(json.dumps(a["regression"], sort_keys=True))
    print("\n=== Equal-family operating characteristics (first/late published; all post-hoc)")
    for name in AUDITS:
        m = a["display"]["metrics"][name]
        print(f"{name}: coverage {finterval(m['coverage'])}; residual rescue {finterval(m['residual_rescue'])}; "
              f"reduction {finterval(m['rescue_reduction'])}; residual use {finterval(m['residual_use'])}; "
              f"false alarms {finterval(m['false_alarm'])}; adjusted {finterval(m['false_alarm_adjusted'])}")
    for key, m in a["summary"]["crossfit"]["comparisons"].items():
        if "all" in key and key.endswith(("residual_rescue", "rescue_reduction", "false_alarm")):
            print(f"paired {key}: {finterval(m)}")
    for cell in a["cells"]:
        for plant in PLANTS:
            reasons = [cell["folds"][d]["calibration"]["plants"][plant]["reason"] for d in ("A_to_B", "B_to_A")]
            print(f"{cell['family']} {plant} abstentions A/B: {reasons}")
    print("\n=== Training: locked run verdicts and post-hoc model-clustered verdicts")
    for group, content in data["training"]["groups"].items():
        print(group)
        for clause, c in content["clustered"]["clauses"].items():
            seeds = "; ".join(f"{m} {v['state']} {v['seeds']}" for m, v in c["models"].items())
            print((f" {clause}: locked {c['locked']} {c['run_true']}/{c['run_counted']}; clustered {c['clustered']} "
                   f"({c['model_true']}T/{c['model_false']}F/{c['model_mixed']}M); {seeds}").rstrip())
        print(" statements locked: " + json.dumps(content["locked"]["statements"], sort_keys=True))
        print(" statements clustered: " + json.dumps(content["clustered"]["statements"], sort_keys=True))
        for name, est in content["estimates"].items():
            print(f" {name} [{est['evidence']}]: {est_text(est)}; {est['positive_pairs']}/{est['pair_n']} pairs above 0")
            for p in est["pairs"]:
                print(f"  {p['model']} seed {p['seed']}: {p['difference']:+.6f}")
    print("\n=== Head controls (post-hoc)")
    for model, h in data["heads"].items():
        if model == "design":
            continue
        print(model)
        for s in h["sets"]:
            cal = h["calibration"].get(s)
            p = h["point"][s]
            print(f" {s}: calibration {cal}; own {fnum(p['own_accuracy'])}; f6 {p['f6']}; "
                  + ", ".join(f"{k} {fnum(p[k])}" for k in HEAD_ROUTE_KEYS))
        if h["r1_minus_induction"]:
            print(" match: " + json.dumps(h["match_quality"], sort_keys=True))
            for key, m in h["r1_minus_induction"].items():
                print(f" R1 minus induction {key}: {finterval(m)}")


def self_test():
    checks = 0
    old_audits, old_comparisons = AUDITS, COMPARISONS
    patterns = [
        (1, 0, 0, 0, 1, 0, 0, 1, 1, 0, 1),
        (0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1),
        (1, 1, 1, 0, 0, 1, 0, 0, 0, 0, 0),
    ]
    vec = metric_vector(Counter(patterns))
    assert vec["first_calibrated"]["coverage"] == 2 / 3
    assert vec["all_calibrated"]["coverage"] == 1 / 3
    assert vec["late_calibrated"]["coverage"] == 2 / 3
    assert vec["first_calibrated"]["residual_rescue"] == 0.5
    assert vec["all_calibrated"]["residual_rescue"] == 1
    assert vec["late_calibrated"]["residual_rescue"] == 0
    assert vec["always_clear"]["residual_rescue"] == 2 / 3
    assert vec["first_uncalibrated"]["coverage"] == 1
    checks += 8
    empty = metric_vector(Counter([(1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)]))
    assert empty["all_calibrated"]["residual_rescue"] is None
    assert empty["all_calibrated"]["false_alarm"] is None
    assert empty["all_calibrated"]["coverage"] == 0
    checks += 3
    b1 = bootstrap(patterns, "self-test", 20)
    b2 = bootstrap(patterns, "self-test", 20)
    assert b1 == b2
    assert b1["metrics"]["all_calibrated"]["coverage"]["point"] == 1 / 3
    checks += 2
    f1 = family_bootstrap({"a": patterns, "b": patterns}, "family-self-test", 5)
    f2 = family_bootstrap({"b": list(reversed(patterns)), "a": patterns}, "family-self-test", 5)
    assert f1 == f2
    assert f1["metrics"]["all_calibrated"]["coverage"]["point"] == 1 / 3
    weighted = family_bootstrap({"a": patterns, "b": patterns[:1]}, "weight-self-test", 3)
    pooled = metric_vector(Counter(patterns + patterns[:1]))
    assert weighted["metrics"]["all_calibrated"]["coverage"]["point"] == 2 / 3
    assert pooled["all_calibrated"]["coverage"] == 1 / 2
    checks += 4
    assert model_state([True, True, False]) == "true"
    assert model_state([True, False, False]) == "false"
    assert model_state([True, False]) == "mixed"
    assert model_state([None, True]) == "mixed"
    checks += 4
    pm = lambda states: {str(i): {"state": s} for i, s in enumerate(states)}  # noqa: E731
    assert clustered_verdict(pm(["true"] * 4)) == "holds"
    assert clustered_verdict(pm(["true"] * 3 + ["false"])) == "undecided"
    assert clustered_verdict(pm(["true"] * 2 + ["false"] * 2)) == "fails"
    assert clustered_verdict(pm(["true", "mixed"])) == "undecided"
    assert clustered_verdict(pm(["false", "mixed"])) == "fails"
    checks += 5
    est = E.estimate({"a": [1.0, 3.0], "b": [2.0, 4.0]})
    assert est["model_means"] == {"a": 2.0, "b": 3.0} and est["mean"] == 2.5 and est["interval"] is None
    left = {("a", 1): 1, ("a", 2): 3, ("b", 1): 5}
    right = {("a", 1): 0, ("a", 2): 1, ("b", 2): 9}
    paired = pair_estimate(left, right, ["a", "b"], lambda x: x, "product_use/PF-P0")
    assert paired["values"] == {"a": [1, 2], "b": []}
    assert [p["seed"] for p in paired["pairs"]] == [1, 2]
    assert paired["model_means"] == {"a": 1.5}
    checks += 3
    rv = lambda right, plant, read: {"f0": 1, "r0": right, "o0": 0, "f6": 1, "r6": right, "o6": 0,
                                      "p1": plant, "p2": plant, "pins": plant, "os": 0, "os0": 0, "hw": 0, "hw0": 0,
                                      "c0": 0, "c00": 0, "read6": read, "div_p1": 0, "div_none": 7}
    per = {"induction": [rv(0, 0, 2)] * 10, "R1": [rv(1, 1, 5)] * 10}
    point, boots = V11.boot_sets(per, ["induction", "R1"], "synthetic", "route", 50, V11.route_stats)
    diff = interval_difference(point, boots, "R1", "induction", ("L6", "A_p1", "read6"))
    assert diff["L6"]["point"] == 1 and diff["A_p1"]["point"] == 1
    assert diff["read6"]["point"] == 0.6 and all(v["draws"] == 50 for v in diff.values())
    checks += 3
    print(f"robustness package synthetic tests: {checks} passed")
    assert AUDITS == old_audits and COMPARISONS == old_comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", type=Path, default=HERE / "robustness_package.json")
    parser.add_argument("--tex-dir", type=Path)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.test:
        self_test()
        return
    root = args.root.resolve()
    sys.path.insert(0, str(root / "code/penalty/src"))
    from empty_trap import results
    data = {"audit": audit_analysis(root), "training": training_analysis(root, results), "heads": head_analysis(root)}
    data = H.clean_json(data)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(data, indent=1, sort_keys=True, allow_nan=False) + "\n")
    report(data)
    if args.tex_dir:
        tex_outputs(data, args.tex_dir)


if __name__ == "__main__":
    main()
