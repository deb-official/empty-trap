#!/bin/bash
#SBATCH --job-name=think --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --time=02:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/think/%x_%j.log
# Pilot R (exploratory; predictions in pilots.md "Pilot R") on Explorer: reasoning cut at 0, 512 and 2048 tokens. Usage: sbatch think-explorer.sh NAME:DIR ...
set -uo pipefail
S=/scratch/saharoy.d/empty-trap
cd $S/code-sq
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True EMPTY_TRAP_MAX_BATCHED=16384
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
O=$S/runs/explore/think; M=/projects/MLIRLab/mistill/models
nvidia-smi -L
for x in "$@"; do
  echo "[$(date +%T)] $x"
  /projects/MLIRLab/mistill/envs/opd/bin/python think_pilot.py --model ${x#*:} --name ${x%%:*} --n 800 --seed 401 --out $O/${x%%:*}.jsonl || echo "FAILED $x"
done
echo "[$(date +%T)] ALL_DONE"
