#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=04:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/v2/%x_%j.log
# Protocol v2 (draft 6.6), a judged run, or the rehearsal's: one control draw (1 or 2) of one model on one pool under
# one instruction arm, part I of K (v2_runner; the draft's sections 5-8, 13 and 14, item 9c). Every setting comes from
# the lock file (jobs/v2-common.sh): the model folder, its engine settings, opening, template variables and fixed
# date, the pool's size, calibration split, kept list and seeds, the presentations of that pool and arm, and the batch
# setting. It never writes over an output, because a job's first output is kept (section 13): a voided job's rerun is
# named by RERUN=1 (sbatch --export=ALL,RERUN=1 ...) and logged as a deviation.
# Usage: NOTES=<notes checkout> CODE=<code checkout> sbatch -J v2-NAME-TASK-ARM-dDRAW-pI v2.sh LOCKFILE NAME TASK ARM DRAW I/K
set -uo pipefail
[ $# -eq 6 ] || { echo "usage: v2.sh LOCKFILE NAME TASK ARM DRAW I/K"; exit 3; }
lockfile=$1; n=$2; task=$3; arm=$4; draw=$5; part=$6
case "$draw" in 1|2) ;; *) echo "draw $draw"; exit 3 ;; esac
. "$NOTES/local/icml2027/jobs/v2-common.sh" "$lockfile" run "$n" "$task" "$arm"
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p "$TORCHINDUCTOR_CACHE_DIR" "$VLLM_CACHE_ROOT"
out=$OUTDIR/${n}_${task}_${arm}_d${draw}_p${part%/*}of${part#*/}${RERUN:+_rerun$RERUN}.jsonl
[ -e "$out" ] && { echo "$out exists: a job's first output is kept (section 13)"; exit 3; }
args=(--model "$MODEL_DIR" --tp "$TP" --max-len "$MAX_LEN" --task "$task" --n "$N" --draw "$draw" --split judged
      --cal-n "$CAL_N" --split-seed "$SPLIT_SEED" --audit-seed "$AUDIT_SEED" --plant-seed "$PLANT_SEED"
      --fmts "$FMTS" --system "$arm" --min-digits "$MIN_DIGITS" --opening "$OPENING" --part "$part" --lock "$LOCK"
      --out "$out")
[ -n "$KEPT" ] && args+=(--kept "$KEPT")
[ -n "$KEEP_SPENT" ] && args+=(--keep-spent)
[ -n "$TEMPLATE_KW" ] && args+=(--template-kw "$TEMPLATE_KW")
[ -n "$FIXED_DATE" ] && args+=(--fixed-date "$FIXED_DATE")
[ -n "$ATTENTION_BACKEND" ] && args+=(--attention-backend "$ATTENTION_BACKEND")
[ -n "$MOE_BACKEND" ] && args+=(--moe-backend "$MOE_BACKEND")
nvidia-smi -L; echo "[$(date +%T)] $n $MODEL_DIR $task $arm draw $draw part $part"
md5sum src/empty_trap/v2_runner.py src/empty_trap/pilot_vllm.py
$E/bin/python -m empty_trap.v2_runner "${args[@]}" || echo "FAILED $n $task $arm d$draw p$part"
md5sum "$out"; echo "rows $(wc -l < "$out")"
echo "[$(date +%T)] ALL_DONE"
