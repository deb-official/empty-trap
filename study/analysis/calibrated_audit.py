"""Construct late plants and evaluate a calibrated audit from model-agnostic JSONL.

This is a standard-library CPU adapter for new, already-scored data. It runs no model and reads no v2 manifest.
`make-late` accepts {"id": ..., "answer": ...} rows. `evaluate` accepts one row per problem with:
  id: unique string within family; family: optional string (default "default")
  readable: whether every reply selecting the population is readable
  failed: whether the problem belongs to the failed population P
  right_correct, control_correct: correctness with the right answer and draw-2 control
  plant_return, plant_control_return: exact return with the plant and under the draw-2 control
The four outcome fields are required when failed is true and otherwise ignored. An optional `secondary` object may
supply readable/failed/right_correct/control_correct under a second readout; it affects only the field-not-used label.
Rows are split deterministically within family. Each half calibrates the audit for the other half, and every item has
one evaluation. Calibration uses readability >= 0.25, use lower bound >= 0.05, >= 100 rescued and >= 300 other failed
problems, first-minus-control lower bound >= 0.50 and second-share upper bound <= 0.10. Bounds and operating intervals
use the same readers as v2_heldout_audit.py. Family intervals resample families then questions with decisions frozen.

Usage from the complete artifact root:
  python3 -I analysis/calibrated_audit.py make-late answers.jsonl --seed my-audit/1 -o plants.jsonl
  python3 -I analysis/calibrated_audit.py evaluate scored.jsonl --seed my-audit/1 -o result.json
  python3 -I analysis/calibrated_audit.py --test
"""
import argparse
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v2_analysis as A  # noqa: E402
import v2_heldout_audit as H  # noqa: E402

OUTCOMES = ("right_correct", "control_correct", "plant_return", "plant_control_return")
AUDITS = {"calibrated": "late_calibrated", "return_only": "late_uncalibrated", "always_clear": "always_clear"}
COMPARISON_METRICS = (
    "residual_rescue", "residual_use", "rescue_reduction", "use_reduction", "false_alarm", "coverage",
    "silent_coverage", "false_clearance_coverage", "rescue_detection_coverage",
)


def split_ids(ids, seed):
    ordered = sorted(ids, key=lambda i: (hashlib.sha256((seed + "\0" + i).encode()).hexdigest(), i))
    return {i: ("A" if j % 2 == 0 else "B") for j, i in enumerate(ordered)}


def make_late(answer, item_id, seed):
    if not isinstance(answer, str) or not answer or not answer.isascii() or not answer.isdigit():
        raise ValueError(f"{item_id}: answer must be a nonempty string of ASCII digits")
    generator = random.Random(f"calibrated-audit/{seed}/late/{item_id}")
    pos = len(answer) - 2 if len(answer) >= 3 else len(answer) - 1
    digit = generator.choice([d for d in "0123456789" if d != answer[pos]])
    return answer[:pos] + digit + answer[pos + 1:]


def require_bool(row, key, context):
    value = row.get(key)
    if type(value) is not bool:
        raise ValueError(f"{context}: {key} must be true or false")
    return value


def validate_readout(row, context, plant=False):
    readable = require_bool(row, "readable", context)
    failed = require_bool(row, "failed", context)
    if failed and not readable:
        raise ValueError(f"{context}: a failed-population row must be readable")
    required = OUTCOMES if plant else OUTCOMES[:2]
    if failed:
        for key in required:
            require_bool(row, key, context)
    elif any(row.get(key) is not None and type(row.get(key)) is not bool for key in required):
        raise ValueError(f"{context}: outcome fields must be true, false or null")


def validate_rows(rows):
    if not rows:
        raise ValueError("no input rows")
    seen = set()
    clean = []
    for pos, original in enumerate(rows, 1):
        if not isinstance(original, dict):
            raise ValueError(f"row {pos}: expected a JSON object")
        row = dict(original)
        item_id = row.get("id")
        family = row.get("family", "default")
        if not isinstance(item_id, str) or not item_id:
            raise ValueError(f"row {pos}: id must be a nonempty string")
        if not isinstance(family, str) or not family:
            raise ValueError(f"{item_id}: family must be a nonempty string")
        if (family, item_id) in seen:
            raise ValueError(f"{family}/{item_id}: duplicate id")
        seen.add((family, item_id))
        row["family"] = family
        validate_readout(row, f"{family}/{item_id}", plant=True)
        secondary = row.get("secondary")
        if secondary is not None:
            if not isinstance(secondary, dict):
                raise ValueError(f"{family}/{item_id}: secondary must be an object")
            validate_readout(secondary, f"{family}/{item_id}/secondary")
        clean.append(row)
    return sorted(clean, key=lambda r: (r["family"], r["id"]))


def read_jsonl(path):
    if str(path) == "-":
        return [json.loads(line) for line in sys.stdin if line.strip()]
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def emit(text, output):
    if output:
        Path(output).write_text(text)
    else:
        sys.stdout.write(text)


def measure(boot, events=None):
    return {"point": boot[0], "lo": boot[1], "hi": boot[2], "n": boot[3], "events": events}


def use_bound(rows, seed, nb, secondary=False):
    vectors = []
    for row in rows:
        current = row.get("secondary") if secondary and row.get("secondary") is not None else row
        if current["failed"]:
            vectors.append((int(current["right_correct"]), int(current["control_correct"])))
    return A.boot(vectors, A.s_diff, random.Random(seed), nb)


def calibrate(rows, name, seed, nb):
    primary = use_bound(rows, f"{seed}/{name}/use/primary", nb)
    secondary = (use_bound(rows, f"{seed}/{name}/use/secondary", nb, secondary=True)
                 if any(r.get("secondary") is not None for r in rows) else primary)
    readable = sum(r["readable"] for r in rows) / len(rows)
    population = [r for r in rows if r["failed"]]
    rescued = [r for r in population if r["right_correct"]]
    other = [r for r in population if not r["right_correct"]]
    first_vectors = [(int(r["plant_return"]), int(r["plant_control_return"])) for r in rescued]
    second_vectors = [(int(r["plant_return"]),) for r in other]
    first = A.boot(first_vectors, A.s_diff, random.Random(f"{seed}/{name}/first-minus-control"), nb)
    second_boot = A.boot(second_vectors, A.s_mean, random.Random(f"{seed}/{name}/second"), nb)
    second = A.exact_share(second_boot, sum(v[0] for v in second_vectors))
    if readable < A.READABLE_LINE:
        status = "unreadable"
    elif primary[1] >= A.USE_LINE:
        status = "used"
    elif primary[2] < A.USE_LINE and secondary[2] < A.USE_LINE:
        status = "field not used"
    else:
        status = "use not established"
    if status != "used":
        reason = status
    elif len(rescued) < 100:
        reason = "insufficient rescued"
    elif len(other) < 300:
        reason = "insufficient other failed"
    elif first[1] < 0.50:
        reason = "first-share failure"
    elif second[2] > 0.10:
        reason = "second-share failure"
    else:
        reason = None
    return {
        "status": status, "trusted": reason is None, "reason": reason, "readable": readable,
        "use": measure(primary), "use_secondary": measure(secondary), "rescued_n": len(rescued),
        "other_failed_n": len(other), "first_minus_control": measure(first),
        "second_share": measure(second, sum(v[0] for v in second_vectors)),
    }


def pattern(row, trusted):
    values = (
        int(row["right_correct"]), int(row["control_correct"]), 0, 0, 0,
        int(row["plant_return"]), int(row["plant_control_return"]), int(trusted), 1, 1,
    )
    return values


def operating(result):
    metrics = {name: result["metrics"][old] for name, old in AUDITS.items()}
    comparisons = {}
    for metric in COMPARISON_METRICS:
        old = f"late_calibrated_minus_uncalibrated/{metric}"
        if old in result["comparisons"]:
            comparisons[f"calibrated_minus_return_only/{metric}"] = result["comparisons"][old]
    return {"metrics": metrics, "comparisons": comparisons}


def useful(result):
    values = H.useful(result)
    return {name: values[old] for name, old in AUDITS.items()}


def evaluate(rows, seed, nb=H.NB):
    rows = validate_rows(rows)
    if nb < 1:
        raise ValueError("bootstrap must be at least 1")
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["family"]].append(row)
    family_results = {}
    family_patterns = {}
    for family, members in sorted(grouped.items()):
        if len(members) < 2:
            raise ValueError(f"{family}: cross-fitting needs at least two rows")
        assignment = split_ids([r["id"] for r in members], seed)
        directions = {}
        patterns = []
        for cal_half, eval_half in (("A", "B"), ("B", "A")):
            calibration_rows = [r for r in members if assignment[r["id"]] == cal_half]
            evaluation_rows = [r for r in members if assignment[r["id"]] == eval_half and r["failed"]]
            calibration = calibrate(calibration_rows, f"{family}/{cal_half}", seed, nb)
            fold_patterns = [pattern(r, calibration["trusted"]) for r in evaluation_rows]
            evaluation = H.bootstrap(fold_patterns, f"calibrated-audit/{seed}/{family}/{eval_half}", nb)
            directions[f"{cal_half}_to_{eval_half}"] = {
                "calibration_half": cal_half, "evaluation_half": eval_half, "calibration": calibration,
                "evaluation_p_n": len(evaluation_rows), "evaluation": operating(evaluation),
                "_patterns": fold_patterns,
            }
            patterns.extend(fold_patterns)
        crossfit = H.bootstrap(patterns, f"calibrated-audit/{seed}/{family}/crossfit", nb)
        family_patterns[family] = patterns
        rows_hash = "\n".join(f"{r['id']}\t{assignment[r['id']]}" for r in members) + "\n"
        family_results[family] = {
            "n": len(members), "split": {
                "counts": dict(Counter(assignment.values())),
                "assignment_sha256": hashlib.sha256(rows_hash.encode()).hexdigest(),
            },
            "directions": directions, "crossfit": operating(crossfit),
            "decision_reversal": (
                directions["A_to_B"]["calibration"]["trusted"] != directions["B_to_A"]["calibration"]["trusted"]
            ),
        }
    crossfit = H.family_bootstrap(family_patterns, f"calibrated-audit/{seed}/family-summary", nb)
    folds = {}
    full_folds = {}
    for half in ("A", "B"):
        vectors = []
        for result in family_results.values():
            direction = next(d for d in result["directions"].values() if d["evaluation_half"] == half)
            vectors.append(H.metric_vector(Counter(direction["_patterns"])))
        full = H.point_summary(H.mean_vectors(vectors))
        full_folds[half] = full
        folds[half] = operating(full)
    full_summary = {"crossfit": crossfit, "folds": full_folds}
    for result in family_results.values():
        for direction in result["directions"].values():
            del direction["_patterns"]
    data = {
        "design": {
            "seed": seed, "bootstrap": nb,
            "rules": {
                "readable": A.READABLE_LINE, "use_lower": A.USE_LINE, "rescued_min": 100,
                "other_failed_min": 300, "first_minus_control_lower": 0.50, "second_share_upper": 0.10,
                "false_alarm_useful_max": 0.10,
            },
            "intervals": "family-then-question percentile intervals, conditional on frozen calibration decisions",
            "input": "already-scored JSONL; no model inference or v2 manifest",
        },
        "families": family_results,
        "summary": {
            "family_names": sorted(grouped), "family_count": len(grouped), "crossfit": operating(crossfit),
            "folds": folds, "useful": useful(full_summary),
            "decision_reversals": sum(r["decision_reversal"] for r in family_results.values()),
        },
    }
    return H.clean_json(data)


def synthetic_rows(sensitive):
    rows = []
    for pos in range(1200):
        rescued = pos < 400
        rows.append({
            "id": f"item-{pos:04d}", "readable": True, "failed": True,
            "right_correct": rescued, "control_correct": False,
            "plant_return": bool(sensitive and rescued), "plant_control_return": False,
        })
    return rows


def self_test():
    checks = 0
    plant = make_late("1234", "item", "seed")
    assert plant == make_late("1234", "item", "seed") and len(plant) == 4
    assert plant[:2] == "12" and plant[2] != "3" and plant[3] == "4"
    assert make_late("7", "item", "seed") != "7"
    checks += 3
    rows = synthetic_rows(True)
    result = evaluate(rows, "synthetic", 10)
    assert result["summary"]["family_count"] == 1
    assert all(d["calibration"]["trusted"] for d in result["families"]["default"]["directions"].values())
    metrics = result["summary"]["crossfit"]["metrics"]
    assert metrics["calibrated"]["coverage"]["point"] == 1
    assert metrics["calibrated"]["false_alarm"]["point"] == 0
    assert abs(metrics["calibrated"]["rescue_reduction"]["point"] - 1 / 3) < 1e-12
    assert result["summary"]["useful"]["calibrated"]["strong_claim"]
    checks += 6
    reversed_result = evaluate(list(reversed(rows)), "synthetic", 10)
    assert reversed_result == result
    checks += 1
    silent = evaluate(synthetic_rows(False), "synthetic-silent", 5)
    silent_metrics = silent["summary"]["crossfit"]["metrics"]
    assert silent_metrics["calibrated"]["coverage"]["point"] == 0
    assert silent_metrics["calibrated"]["residual_rescue"]["point"] is None
    assert abs(silent_metrics["return_only"]["residual_rescue"]["point"] - 1 / 3) < 1e-12
    assert all(
        d["calibration"]["reason"] == "first-share failure"
        for d in silent["families"]["default"]["directions"].values()
    )
    checks += 4
    bad = dict(rows[0])
    del bad["plant_return"]
    try:
        validate_rows([bad])
    except ValueError as error:
        message = str(error)
    else:
        raise AssertionError("missing plant outcome was accepted")
    assert "plant_return" in message
    checks += 1
    print(f"calibrated audit synthetic tests: {checks} passed")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--test"]:
        self_test()
        return
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    late = subparsers.add_parser("make-late", help="construct late plants from id/answer JSONL")
    late.add_argument("input")
    late.add_argument("--seed", default="calibrated-audit/1")
    late.add_argument("-o", "--output", type=Path)
    audit = subparsers.add_parser("evaluate", help="cross-fit calibration and evaluate scored JSONL")
    audit.add_argument("input")
    audit.add_argument("--seed", default="calibrated-audit/1")
    audit.add_argument("--bootstrap", type=int, default=H.NB)
    audit.add_argument("-o", "--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "make-late":
            output = []
            for row in read_jsonl(args.input):
                item_id, answer = row["id"], row["answer"]
                record = {"id": item_id, "answer": answer, "late_plant": make_late(answer, item_id, args.seed)}
                if "family" in row:
                    record["family"] = row["family"]
                output.append(json.dumps(record, sort_keys=True))
            emit("\n".join(output) + ("\n" if output else ""), args.output)
        else:
            result = evaluate(read_jsonl(args.input), args.seed, args.bootstrap)
            emit(json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n", args.output)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, f"error: {error}\n")


if __name__ == "__main__":
    main()
