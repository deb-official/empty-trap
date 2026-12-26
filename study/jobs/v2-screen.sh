#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=01:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/v2screen/%x_%j.log
# Protocol v2 (draft 6.6), the screen (section 4): one candidate model on the products pool's calibration split, in the
# record field, both control draws and the right answer shown, no plant (v2_runner --screen). Outcome-blind, before
# the lock is dated. Every setting comes from the screen's lock file, lock/v2-screen.json (jobs/v2-common.sh, kind
# screen): the model folder and its engine settings, opening, template variables and fixed date (gpt-oss's included),
# the pool's size, calibration split and seeds, and the batch setting; the same checks as the judged scripts (a clean
# notes checkout with the file tracked at its HEAD, the code checkout at its commit, the environment, the model's
# config and the data files). Item 9b's comparison (analysis/v2_paths.py) reads these files, so each model runs with
# its own settings. It never writes over an output.
# Usage: NOTES=<notes checkout> CODE=<code checkout> sbatch -J v2s-NAME v2-screen.sh lock/v2-screen.json NAME
set -uo pipefail
[ $# -eq 2 ] || { echo "usage: v2-screen.sh LOCKFILE NAME"; exit 3; }
lockfile=$1; n=$2
. "$NOTES/local/icml2027/jobs/v2-common.sh" "$lockfile" screen "$n"
[ "$LOCK_KIND" = screen ] || { echo "the screen runs only from a screen lock file"; exit 3; }
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p "$TORCHINDUCTOR_CACHE_DIR" "$VLLM_CACHE_ROOT"
nvidia-smi -L; echo "[$(date +%T)] screen $n $MODEL_DIR"
md5sum src/empty_trap/v2_runner.py src/empty_trap/pilot_vllm.py
for draw in 1 2; do
  out=$OUTDIR/${n}_bprod_d${draw}.jsonl
  [ -e "$out" ] && { echo "$out exists: kept, not rerun"; continue; }
  args=(--model "$MODEL_DIR" --tp "$TP" --max-len "$MAX_LEN" --task bprod --n "$N" --draw "$draw" --split calibration
        --cal-n "$CAL_N" --split-seed "$SPLIT_SEED" --audit-seed "$AUDIT_SEED" --plant-seed "$PLANT_SEED"
        --min-digits "$MIN_DIGITS" --opening "$OPENING" --screen --lock "$LOCK" --out "$out")
  [ -n "$KEEP_SPENT" ] && args+=(--keep-spent)
  [ -n "$TEMPLATE_KW" ] && args+=(--template-kw "$TEMPLATE_KW")
  [ -n "$FIXED_DATE" ] && args+=(--fixed-date "$FIXED_DATE")
  [ -n "$ATTENTION_BACKEND" ] && args+=(--attention-backend "$ATTENTION_BACKEND")
  [ -n "$MOE_BACKEND" ] && args+=(--moe-backend "$MOE_BACKEND")
  $E/bin/python -m empty_trap.v2_runner "${args[@]}" || echo "FAILED $n screen d$draw"
  md5sum "$out"; echo "rows $(wc -l < "$out")"
done
echo "[$(date +%T)] ALL_DONE"
