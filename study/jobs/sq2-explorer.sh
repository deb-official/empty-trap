#!/bin/bash
#SBATCH --job-name=sq2-all --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --time=01:30:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/sq2/%x_%j.log
# Pilot S2 (exploratory; predictions in pilots.md "Pilot S2") on Explorer: the five models one after another, the same
# settings as Pilot S. The study's own copy of Llama-3.1-8B (/scratch/saharoy.d/empty-trap-llama), not MISTILL's.
set -uo pipefail
S=/scratch/saharoy.d/empty-trap
cd $S/code-sq
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True EMPTY_TRAP_MAX_BATCHED=8192
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
O=$S/runs/explore/sq2; M=/projects/MLIRLab/mistill/models
nvidia-smi -L
for x in q8:$M/Qwen3-8B q4:$M/Qwen3-4B fal:$M/Falcon3-7B-Instruct ll:/scratch/saharoy.d/empty-trap-llama/Llama-3.1-8B-Instruct q14:$M/Qwen3-14B; do
  echo "[$(date +%T)] $x"
  /projects/MLIRLab/mistill/envs/opd/bin/python sq2_pilot.py --model ${x#*:} --name ${x%%:*} --n 1000 --seed 2 --out $O/${x%%:*}.jsonl || echo "FAILED $x"
done
echo "[$(date +%T)] ALL_DONE"
