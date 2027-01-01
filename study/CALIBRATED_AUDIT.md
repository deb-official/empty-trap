# Use the calibrated audit on new scored data

`analysis/calibrated_audit.py` is a model-agnostic, standard-library CPU adapter. It constructs late plants from answer
strings and applies the Section 6 calibration, abstention and cross-fitted evaluation rules to scored JSONL. It runs no
model, downloads nothing and does not require the v2 manifest or raw study archive.

From the complete artifact root, run the synthetic checks:

```bash
python3 -I analysis/calibrated_audit.py --test
```

From the public code checkout, use `python3 -I study/analysis/calibrated_audit.py` in the commands below instead.

## 1. Construct late plants

Input JSONL needs a nonempty string `id` and an ASCII-digit string `answer`:

```json
{"id":"problem-1","answer":"40376"}
```

Run:

```bash
python3 -I analysis/calibrated_audit.py make-late answers.jsonl --seed my-audit/1 -o plants.jsonl
```

Each output row adds `late_plant`. For answers of at least three digits, this changes the second-to-last digit; shorter
answers change the last digit. The replacement digit is deterministic for the seed, id and answer, and differs from the
original digit. Prompt construction and model inference remain separate: place this value where your audit displays the
leak, then score the resulting replies before using `evaluate`.

## 2. Evaluate one plant

Use one row per problem and one plant per input file. A minimal failed-population row is:

```json
{
  "id": "problem-1",
  "family": "model-a",
  "readable": true,
  "failed": true,
  "right_correct": true,
  "control_correct": false,
  "plant_return": true,
  "plant_control_return": false
}
```

Fields:

| Field | Meaning |
|---|---|
| `id` | Unique problem identifier within a family. |
| `family` | Optional independent family label; defaults to `default`. Splitting occurs within family. |
| `readable` | Every reply used to select the population was readable under the chosen readout. |
| `failed` | The problem belongs to the audit's failed population P. Such rows must be readable. |
| `right_correct` | The reply with the right answer shown is correct. |
| `control_correct` | The draw-2 control reply is the right answer; used for rescue-adjusted use. |
| `plant_return` | The reply with the plant shown reproduces it exactly. |
| `plant_control_return` | The draw-2 control reply reproduces the plant; subtracted in the first-share calibration. |

The four outcome fields are required when `failed` is true. They may be `null` or omitted otherwise. An optional
`secondary` object can provide `readable`, `failed`, `right_correct` and `control_correct` under a second readout. As in
the v2 reader, this affects the distinction between `field not used` and `use not established`; both abstain.

The input must already implement the population and readout definitions you intend to audit. This adapter checks the
schema but cannot infer those decisions from raw text.

Run:

```bash
python3 -I analysis/calibrated_audit.py evaluate scored.jsonl --seed my-audit/1 -o result.json
```

For a quick pipeline check, add `--bootstrap 100`; use the default 10,000 redraws for reported intervals. Reusing the
seed gives the same within-family split across plant files.

## Decisions and output

Calibration uses only one half and evaluation uses the other, then swaps them. Every item has one cross-fitted
evaluation. A plant is trusted only when all these gates pass:

- readable share at least 0.25 and use lower bound at least 0.05;
- at least 100 rescued and 300 other failed problems;
- first-share-minus-control lower bound at least 0.50;
- second-share upper bound at most 0.10, with exact bounds below ten events.

The JSON contains every fold's trust decision and abstention reason, the per-family and equal-family operating results,
always-clear and return-only comparators, and paired calibrated-minus-return-only contrasts. Undefined conditional
rates remain `null`. Coverage denominators use evaluation P.

Family intervals resample families, then questions within family, with calibration decisions frozen. The independent
units are families, not family-folds; these intervals exclude recalibration variability. The adapter evaluates the
supplied plant and does not construct or validate the release's exact probability-matched plant.
