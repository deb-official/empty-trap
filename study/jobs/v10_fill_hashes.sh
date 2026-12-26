#!/bin/bash
# Fills the sha256 lists of jobs/v10-explorer.sbatch and jobs/v10-read.sbatch from the local files (for protocol v10's lock step;
# rerun after any change to a listed file). Node path -> local file: $C/jobs/X -> jobs/X, $C/analysis/X -> analysis/X,
# $C/src/empty_trap/pilot_vllm.py -> lock/v3-node/pilot_vllm.py, $C/src/empty_trap/{__init__,audit,lm,models,problems}.py ->
# lock/v9-node/<module>.py (090286d's files, protocol v9's node tree). Prints each file's hash; refuses if a listed file is missing
# or a script has no line for it.
#     bash local/icml2027/jobs/v10_fill_hashes.sh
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
fill "$D/jobs/v10-explorer.sbatch" jobs/start_test10.py jobs/code_print10.py jobs/think_v10h.py jobs/think_v7m.py jobs/think_screen.py \
  jobs/think_pilot.py jobs/order_pilot.py analysis/v10_read.py analysis/v9_read.py analysis/v8_read.py src/empty_trap/pilot_vllm.py \
  src/empty_trap/__init__.py src/empty_trap/audit.py src/empty_trap/lm.py src/empty_trap/models.py src/empty_trap/problems.py
fill "$D/jobs/v10-read.sbatch" analysis/v10_read.py analysis/v9_read.py analysis/v8_read.py jobs/start_test10.py jobs/code_print10.py
