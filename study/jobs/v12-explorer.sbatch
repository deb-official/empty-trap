#!/bin/bash
# Protocol v12 DRAFT on Explorer. One A100 80 GB task; never request a bare gpu:1.
# Deploy, then submit at most eight array tasks (four running) within the account's existing limits:
#   V12_MODE=smoke sbatch --array=0-1 jobs/v12-explorer.sbatch       # before the lock, Falcon only
#   V12_MODE=screen sbatch --array=0-5 jobs/v12-explorer.sbatch      # after the lock and public hash step
#   sbatch --array=0-(N-1) jobs/v12-explorer.sbatch                  # N admitted judged parts from list-judged
# Use v12-read.sbatch after the corresponding tasks finish. Do not touch any other project's jobs.
#SBATCH --partition=gpu --gres=gpu:a100:1 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --time=08:00:00
#SBATCH --job-name=v12
#SBATCH --output=/scratch/saharoy.d/empty-trap/v12/logs/%x_%A_%a.log
set -uo pipefail
E=/scratch/saharoy.d/empty-trap/v12
export V12_ROOT=$E V12_CODE=$E/${CODE_DIR:-code} V12_DATA=$E/data
export V12_MODELS=/scratch/saharoy.d/empty-trap-models V12_PY=/projects/MLIRLab/mistill/envs/opd/bin/python
MODE=${V12_MODE:-judged}
case $MODE in
  smoke) NAMES=(smoke-falcon-reasoning smoke-falcon-direct) ;;
  screen) NAMES=(screen-falcon-reasoning screen-llama-reasoning screen-mistral-reasoning
                 screen-falcon-direct screen-llama-direct screen-mistral-direct) ;;
  judged)
    mapfile -t NAMES < <(bash "$V12_CODE/jobs/v12-run.sh" list-judged | while read -r name _; do echo "$name"; done) ;;
  *) echo "V12_MODE must be smoke, screen or judged"; exit 2 ;;
esac
NAME=${NAMES[$SLURM_ARRAY_TASK_ID]:-}
[ -n "$NAME" ] || { echo "no task at array index $SLURM_ARRAY_TASK_ID for $MODE"; exit 2; }
GPU=0 bash "$V12_CODE/jobs/v12-run.sh" one "$NAME"
