#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=02:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/v2/%x_%j.log
# Protocol v2 (draft 6.6), the whole-number sample (9.3; the runner's v2_whole), judged or the rehearsal's: the
# runner's engine scores a sample of S7's plant-problem pairs of one cell, drawn among the scorer's rows by the lock
# file's sample seed, with the lock file's size and end term (jobs/v2-common.sh). Only the cells the lock file names
# (whole.cells) are sampled. It never writes over an output.
# Usage: NOTES=<notes checkout> CODE=<code checkout> sbatch -J v2w-NAME v2-whole.sh LOCKFILE NAME CELL RUNS MARGINS
#   CELL is POOL/ARM (bprod/not_told); RUNS and MARGINS are that cell's draw-1 files and scorer files, comma-separated.
set -uo pipefail
[ $# -eq 5 ] || { echo "usage: v2-whole.sh LOCKFILE NAME CELL RUNS MARGINS"; exit 3; }
lockfile=$1; n=$2; cell=$3; runs=$4; margins=$5
. "$NOTES/local/icml2027/jobs/v2-common.sh" "$lockfile" whole "$n"
case " $WHOLE_CELLS " in *" $cell "*) ;; *) die "$cell is not a cell the lock file samples ($WHOLE_CELLS)" ;; esac
out=$OUTDIR/${n}_${cell%/*}_${cell#*/}_whole${RERUN:+_rerun$RERUN}.jsonl
[ -e "$out" ] && { echo "$out exists: a job's first output is kept (section 13)"; exit 3; }
nvidia-smi -L; echo "[$(date +%T)] $n $MODEL_DIR $cell"
md5sum src/empty_trap/v2_whole.py src/empty_trap/v2_runner.py
$E/bin/python -m empty_trap.v2_whole --model "$MODEL_DIR" --runs "$runs" --margins "$margins" --n "$WHOLE_N" \
    --seed "$SAMPLE_SEED" --end-k "$WHOLE_END_K" --out "$out" || echo "FAILED $n whole $cell"
md5sum "$out"; echo "rows $(wc -l < "$out")"
echo "[$(date +%T)] ALL_DONE"
