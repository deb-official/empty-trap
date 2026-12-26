#!/bin/bash
# Fills the sha256 lists of jobs/v11-run.sh (the Lambda node's; v11 runs there) and of the unused Explorer files jobs/v11-explorer.sbatch
# and jobs/v11-read.sbatch from the local files (protocol v11's lock step: run
# once before the screens, and again after the screens' picks are written into analysis/v11_read.py and the sbatch task lists;
# rerun after any change to a listed file). Node path -> local file: $C/jobs/X -> jobs/X, $C/analysis/X -> analysis/X,
# $C/lock/X -> lock/X, $C/src/empty_trap/pilot_vllm.py -> lock/v3-node/pilot_vllm.py,
# $C/src/empty_trap/{__init__,audit,lm,models,problems,induction}.py -> lock/v9-node/<module>.py (protocol v9's node tree).
# Prints each file's hash; refuses if a listed file is missing or a script has no line for it.
#     bash local/icml2027/jobs/v11_fill_hashes.sh
set -eu
D=$(cd "$(dirname "$0")/.." && pwd)
fill() {  # fill RUN REL...
  local run=$1; shift
  for rel in "$@"; do
    case $rel in
      src/empty_trap/pilot_vllm.py) f=$D/lock/v3-node/pilot_vllm.py ;;
      src/empty_trap/*.py) f=$D/lock/v9-node/${rel#src/empty_trap/} ;;
      *) f=$D/$rel ;;
    esac
    [ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
    h=$(shasum -a 256 "$f" | cut -d' ' -f1)
    grep -Eq "^([0-9a-f]{64}|TO_BE_FILLED_AT_LOCK)  \\\$C/$rel\$" "$run" || { echo "no hash line for $rel in $run" >&2; exit 1; }
    REL=$rel H=$h perl -i -pe 's/^([0-9a-f]{64}|TO_BE_FILLED_AT_LOCK)(  \$C\/\Q$ENV{REL}\E)$/$ENV{H}$2/' "$run"
    echo "$h  $rel  ($(basename "$run"))"
  done
}
fill "$D/jobs/v11-explorer.sbatch" jobs/think_v11.py jobs/heads11.py jobs/popqa11.py jobs/think_screen.py jobs/think_pilot.py \
  jobs/think_long2.py jobs/order_pilot.py analysis/v11_read.py analysis/v10_read.py analysis/v9_read.py analysis/v8_read.py \
  src/empty_trap/pilot_vllm.py src/empty_trap/__init__.py src/empty_trap/audit.py src/empty_trap/lm.py src/empty_trap/models.py \
  src/empty_trap/problems.py src/empty_trap/induction.py lock/v9-node/Qwen3-8B-knockout.jsonl.gz \
  lock/v11-node/Falcon3-7B-Instruct-knockout.jsonl.gz
fill "$D/jobs/v11-run.sh" jobs/think_v11.py jobs/heads11.py jobs/popqa11.py jobs/think_screen.py jobs/think_pilot.py \
  jobs/think_long2.py jobs/order_pilot.py analysis/v11_read.py analysis/v10_read.py analysis/v9_read.py analysis/v8_read.py \
  src/empty_trap/pilot_vllm.py src/empty_trap/__init__.py src/empty_trap/audit.py src/empty_trap/lm.py src/empty_trap/models.py \
  src/empty_trap/problems.py src/empty_trap/induction.py lock/v9-node/Qwen3-8B-knockout.jsonl.gz \
  lock/v11-node/Falcon3-7B-Instruct-knockout.jsonl.gz
# Written at the lock (absent before it: their lines keep TO_BE_FILLED_AT_LOCK, and the lock helper refuses until they are filled)
for rel in lock/v11-picks.json lock/v11-node/M-cal-q8.jsonl lock/v11-node/M-cal-falcon.jsonl; do
  [ -f "$D/$rel" ] && fill "$D/jobs/v11-run.sh" $rel || echo "not yet written: $rel"
done
fill "$D/jobs/v11-read.sbatch" analysis/v11_read.py analysis/v10_read.py analysis/v9_read.py analysis/v8_read.py jobs/think_v11.py \
  jobs/think_long2.py jobs/popqa11.py
