#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=b200-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:b200:1 --time=12:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/pg/%x_%j.log
# Pilot G, reasoning arm with a long budget (the 10,000-token run was cut off). Usage: sbatch -J NAME ar.sh NAME MODEL ARGS...
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
cd $R/code
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
P=/work/neu/p2026_0105_neu/mistill/envs/opd/bin/python
n=$1; M=$2; shift 2
nvidia-smi -L; echo "[$(date +%T)] $n $M $*"
$P -m empty_trap.pilot_vllm --model $M --tp 1 --out $R/runs/pg/$n.jsonl "$@" || echo "FAILED $n"
echo "[$(date +%T)] ALL_DONE"
