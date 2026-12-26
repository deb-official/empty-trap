#!/bin/bash
# Pilot N: one array task takes its share of jobs/signal.tsv's lines that ONLY matches (the release's slurm/runs.sbatch).
#SBATCH --nodes=1 --ntasks=1 --cpus-per-task=4 --mem=64G --gres=gpu:1
#SBATCH --output=logs/%x_%A_%a.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"
exec bash slurm/runs.sbatch
