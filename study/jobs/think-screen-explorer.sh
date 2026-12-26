#!/bin/bash
#SBATCH --partition=gpu-short --gres=gpu:h200:1 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --time=02:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/v3screen/%x_%j.log
# Protocol v3's reasoning screen on Explorer (exploratory; jobs/think_screen.py). Usage: sbatch -J v3s-NAME think-screen-explorer.sh NAME MODEL_DIR STYLE EFFORT N BUDGETS
set -uo pipefail
S=/scratch/saharoy.d/empty-trap
cd $S/code-sq
export PYTHONPATH=src:. HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True EMPTY_TRAP_MAX_BATCHED=16384
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
nvidia-smi -L; echo "[$(date +%T)] $*"
/projects/MLIRLab/mistill/envs/opd/bin/python think_screen.py --model $2 --name $1 --style $3 --effort $4 --n $5 --seed 501 --budgets $6 --conds none+none2+right+other --out $S/runs/explore/v3screen/$1.jsonl || echo "FAILED $1"
echo "[$(date +%T)] ALL_DONE"
