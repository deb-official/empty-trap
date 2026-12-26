#!/bin/bash
# Fills jobs/v8-run.sh's sha256 list from the local files (for protocol v8's lock step; rerun after any change to a listed file).
# Node path -> local file: $C/jobs/X -> jobs/X, $C/analysis/X -> analysis/X, $C/src/empty_trap/pilot_vllm.py -> lock/v3-node/pilot_vllm.py
# (the node layout of protocol v7). Prints each file's hash; refuses if a listed file is missing.
#     bash local/icml2027/jobs/v8_fill_hashes.sh
set -eu
D=$(cd "$(dirname "$0")/.." && pwd)
RUN=$D/jobs/v8-run.sh
for rel in jobs/think_v8s.py jobs/think_v7m.py jobs/think_screen.py jobs/think_pilot.py jobs/start_test8.py jobs/order_pilot.py \
           analysis/v8_read.py src/empty_trap/pilot_vllm.py; do
  case $rel in src/empty_trap/pilot_vllm.py) f=$D/lock/v3-node/pilot_vllm.py ;; *) f=$D/$rel ;; esac
  [ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
  h=$(shasum -a 256 "$f" | cut -d' ' -f1)
  grep -Eq "^([0-9a-f]{64}|TO_BE_FILLED_AT_LOCK)  \\\$C/$rel\$" "$RUN" || { echo "no hash line for $rel in $RUN" >&2; exit 1; }
  REL=$rel H=$h perl -i -pe 's/^([0-9a-f]{64}|TO_BE_FILLED_AT_LOCK)(  \$C\/\Q$ENV{REL}\E)$/$ENV{H}$2/' "$RUN"
  echo "$h  $rel"
done
