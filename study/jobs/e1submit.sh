#!/bin/bash
# E1 protocol v1.1 (section 2.7): submits one model's array, or one rerun, after the pre-run checks pass on the login
# node (their output is kept in logs/e1-precheck-*.txt). Run from the code worktree on AICR at the lock commit:
#
#   LOCK=<published lock commit> bash e1/e1submit.sh TAG            TAG: 0.6B 1.7B 4B SmolLM3 (Tier 1), Falcon3-7B Llama-8B (Tier 2)
#   LOCK=<...> bash e1/e1submit.sh TAG NAME                         a rerun of run NAME (section 11.3), after its
#                                                                   folder was moved to OUT/failed/NAME_<k> with its log
#   CARDS=b200 LOCK=<...> bash e1/e1submit.sh TAG NAME              the rerun of a run that ran out of memory on an RTX card
#
# Tier 1: any one GPU on the four partitions, 1:00:00 (1:30:00 for 4B), 10 tasks at a time. Tier 2: B200 cards only,
# 2:00:00. Nothing here is run by the protocol's draft; the first use is after the lock and its published hash.
set -euo pipefail
: "${LOCK:?the published lock commit}"
[ $# -ge 1 ] && [ $# -le 2 ] || { echo "usage: LOCK=<hash> e1submit.sh TAG [RERUN_NAME]"; exit 3; }
tag=$1 rerun=${2:-}
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
case "$tag" in
  0.6B|1.7B|SmolLM3) tier=1 time=1:00:00 n=12 ;;
  4B) tier=1 time=1:30:00 n=12 ;;
  Falcon3-7B|Llama-8B) tier=2 time=2:00:00 n=8 ;;
  *) echo "unknown tag $tag"; exit 3 ;;
esac
if [ "$tier" = 2 ] || [ "${CARDS:-}" = b200 ]; then parts=b200-batch,b200-devel; else parts=rtx-batch,b200-batch,rtx-devel,b200-devel; fi
export LOCK RUNS=e1/e1tier$tier.tsv OUT=$R/runs/e1tier$tier PYTHON=$E/bin/python EMPTY_TRAP_MODELS=$R/e1models
if [ -n "$rerun" ]; then export ONLY=$rerun RERUN=$rerun; array=0-0; else export ONLY="${tag}_*"; array=0-$((n - 1))%10; fi
mkdir -p logs "$OUT"
log=logs/e1-precheck-${rerun:-$tag}-$(TZ=America/New_York date +%Y%m%d-%H%M%S).txt
if ! "$PYTHON" -I -B e1/e1_precheck.py submit --lock-file e1/e1-lock.json --commit "$LOCK" --runs "$RUNS" --out "$OUT" \
  --models "$EMPTY_TRAP_MODELS" --only "$ONLY" ${rerun:+--rerun "$rerun"} > "$log" 2>&1; then
  cat "$log"; echo "checks failed: nothing submitted ($log)"; exit 1
fi
cat "$log"
sbatch --export=ALL -J "e1t$tier-${rerun:-$tag}" --account=p2026_0105_neu --partition="$parts" --gres=gpu:1 \
  --cpus-per-task=4 --mem=64G --time="$time" --array="$array" e1/e1.sbatch
