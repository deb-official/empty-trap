#!/bin/bash
# E1 addendum v1.2: submits one model's three runs, or one rerun, after the pre-run checks pass on the login node. As
# v1.1's e1submit.sh (Tier 1), with the addendum's run list, lock file and output folder.
#   LOCK=<published lock commit> bash e1/e1v12submit.sh TAG          TAG: 0.6B 1.7B 4B SmolLM3
#   [CARDS=b200] LOCK=<...> bash e1/e1v12submit.sh TAG NAME          a rerun (v1.1, section 11.3)
set -euo pipefail
: "${LOCK:?the published lock commit}"
[ $# -ge 1 ] && [ $# -le 2 ] || { echo "usage: LOCK=<hash> e1v12submit.sh TAG [RERUN_NAME]"; exit 3; }
tag=$1 rerun=${2:-}
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
case "$tag" in
  0.6B|1.7B|SmolLM3) time=1:00:00 ;;
  4B) time=1:30:00 ;;
  *) echo "unknown tag $tag"; exit 3 ;;
esac
if [ "${CARDS:-}" = b200 ]; then parts=b200-batch,b200-devel; else parts=rtx-batch,b200-batch,rtx-devel,b200-devel; fi
export LOCK RUNS=e1/e1v12.tsv OUT=$R/runs/e1v12 PYTHON=$E/bin/python EMPTY_TRAP_MODELS=$R/e1models
if [ -n "$rerun" ]; then export ONLY=$rerun RERUN=$rerun; array=0-0; else export ONLY="${tag}_*"; array=0-2; fi
# a second array of the same runs could reopen the files of the first (train.py writes them anew and keeps "done")
queued=$(squeue -h -u "$USER" -n "e1v12-${rerun:-$tag}" -o %i)
if [ -n "$queued" ]; then echo "e1v12-${rerun:-$tag} is already queued or running: nothing submitted"; exit 1; fi
mkdir -p logs "$OUT"
log=logs/e1v12-precheck-${rerun:-$tag}-$(TZ=America/New_York date +%Y%m%d-%H%M%S).txt
if ! "$PYTHON" -I -B e1/e1v12_precheck.py submit --lock-file e1/e1v12-lock.json --commit "$LOCK" --runs "$RUNS" \
  --out "$OUT" --models "$EMPTY_TRAP_MODELS" --only "$ONLY" ${rerun:+--rerun "$rerun"} > "$log" 2>&1; then
  cat "$log"; echo "checks failed: nothing submitted ($log)"; exit 1
fi
cat "$log"
sbatch --export=ALL -J "e1v12-${rerun:-$tag}" --account=p2026_0105_neu --partition="$parts" --gres=gpu:1 \
  --cpus-per-task=4 --mem=64G --time="$time" --array="$array" e1/e1v12.sbatch
