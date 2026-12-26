#!/bin/bash
# Fills jobs/v9-run.sh's sha256 list from the local files (for protocol v9's lock step; rerun after any change to a listed file).
# Node path -> local file: $C/jobs/X -> jobs/X, $C/analysis/X -> analysis/X, $C/src/empty_trap/pilot_vllm.py -> lock/v3-node/pilot_vllm.py
# (the node layout of protocol v7), $C/src/empty_trap/induction.py -> lock/v9-node/induction.py (the release v0.1.0's file; the node's
# tree is 090286d's archive, whose copy is the same), $C/src/empty_trap/{__init__,audit,lm,models,problems}.py ->
# lock/v9-node/<module>.py (090286d's files, the node's tree), $C/release-induction/Qwen3-8B/knockout.jsonl.gz ->
# lock/v9-node/Qwen3-8B-knockout.jsonl.gz (the release v0.1.0's results/induction/Qwen3-8B/knockout.jsonl.gz). Prints each file's
# hash; refuses if a listed file is missing.
#     bash local/icml2027/jobs/v9_fill_hashes.sh
set -eu
D=$(cd "$(dirname "$0")/.." && pwd)
RUN=$D/jobs/v9-run.sh
for rel in jobs/start_test9.py jobs/gate_heads9.py jobs/start_test8.py jobs/order_pilot.py analysis/v9_read.py analysis/v8_read.py \
           src/empty_trap/pilot_vllm.py src/empty_trap/induction.py src/empty_trap/__init__.py src/empty_trap/audit.py \
           src/empty_trap/lm.py src/empty_trap/models.py src/empty_trap/problems.py release-induction/Qwen3-8B/knockout.jsonl.gz; do
  case $rel in
    src/empty_trap/pilot_vllm.py) f=$D/lock/v3-node/pilot_vllm.py ;;
    src/empty_trap/induction.py) f=$D/lock/v9-node/induction.py ;;
    src/empty_trap/*.py) f=$D/lock/v9-node/${rel#src/empty_trap/} ;;
    release-induction/Qwen3-8B/knockout.jsonl.gz) f=$D/lock/v9-node/Qwen3-8B-knockout.jsonl.gz ;;
    *) f=$D/$rel ;;
  esac
  [ -f "$f" ] || { echo "missing: $f" >&2; exit 1; }
  h=$(shasum -a 256 "$f" | cut -d' ' -f1)
  grep -Eq "^([0-9a-f]{64}|TO_BE_FILLED_AT_LOCK)  \\\$C/$rel\$" "$RUN" || { echo "no hash line for $rel in $RUN" >&2; exit 1; }
  REL=$rel H=$h perl -i -pe 's/^([0-9a-f]{64}|TO_BE_FILLED_AT_LOCK)(  \$C\/\Q$ENV{REL}\E)$/$ENV{H}$2/' "$RUN"
  echo "$h  $rel"
done
