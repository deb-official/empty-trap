#!/bin/bash
#SBATCH --job-name=sym-scr --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --time=01:30:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/sym/%x_%j.log
# The symbol test's screen (outcome-blind; rule in pilots.md "Symbol screen") on Explorer: models not used in Pilot S or S2.
set -uo pipefail
S=/scratch/saharoy.d/empty-trap
cd $S/code-sq
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True EMPTY_TRAP_MAX_BATCHED=8192
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
O=$S/runs/explore/sym; M=/projects/MLIRLab/mistill/models
nvidia-smi -L
for x in smol:$M/SmolLM3-3B q1:$M/Qwen3-1.7B r8:$M/DeepSeek-R1-Distill-Llama-8B r14:$M/DeepSeek-R1-Distill-Qwen-14B q32:$M/Qwen3-32B; do
  echo "[$(date +%T)] $x"
  /projects/MLIRLab/mistill/envs/opd/bin/python sym_screen.py --model ${x#*:} --name ${x%%:*} --n 400 --seed 301 --out $O/${x%%:*}.jsonl || echo "FAILED $x"
done
echo "[$(date +%T)] ALL_DONE"
