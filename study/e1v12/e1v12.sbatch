#!/bin/bash
# E1 addendum v1.2 (e1.sbatch of v1.1 with the addendum's lock file and checks): one array task. It prints the
# pre-run checks into the job's log (e1v12_precheck.py job:
# everything but the output folders, which the array's own tasks create), stops if any fails, and then runs the
# release's slurm/runs.sbatch, unchanged, which takes this task's share of the lines that ONLY matches.
# Submitted by e1/e1v12submit.sh from the code worktree at the lock commit; never by hand.
#SBATCH --job-name=e1
#SBATCH --nodes=1 --ntasks=1 --cpus-per-task=4 --mem=64G --gres=gpu:1
#SBATCH --output=logs/%x_%A_%a.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"
: "${LOCK:?the published lock commit}" "${RUNS:?}" "${OUT:?}" "${PYTHON:?}" "${EMPTY_TRAP_MODELS:?}" "${ONLY:?}"
echo "[$(TZ=America/New_York date '+%F %T %Z')] task ${SLURM_ARRAY_TASK_ID:-0} of ${SLURM_ARRAY_TASK_COUNT:-1} on $(hostname)"
"$PYTHON" -I -B e1/e1v12_precheck.py job --lock-file e1/e1v12-lock.json --commit "$LOCK" --runs "$RUNS" --out "$OUT" \
  --models "$EMPTY_TRAP_MODELS" --only "$ONLY" ${RERUN:+--rerun "$RERUN"}
exec bash slurm/runs.sbatch
