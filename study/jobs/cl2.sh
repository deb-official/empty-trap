#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:1 --time=02:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/cl/%x_%j.log
# Held-out models (exploratory; predictions in pilots.md "Held-out models, ClashEval with a wrapper control and margins"):
# ClashEval as in cl.sh, plus the wrapper controls ref-ctl, id-ctl, prof-ctl (one row a question, an unrelated number).
# with --clash; the other jobs keep $R/code). Items and prompts: $R/data/clash (built by jobs/clash_items.py).
# Usage: sbatch -J NAME cl.sh SHORTNAME MODEL_DIR
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-clash
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/cl
n=$1; M=$2
nvidia-smi -L; echo "[$(date +%T)] $n $M"
$E/bin/python -m empty_trap.pilot_vllm --model $M --tp 1 --clash --task clash --fmts passage+ref+id+prof+ref-ctl+id-ctl+prof-ctl \
    --clash-items $R/data/clash/items-56e7e08.jsonl --clash-prompts $R/data/clash/prompts-56e7e08.json \
    --chunk 8000 --max-len 16384 --out $R/runs/cl/${n}_clash.jsonl || echo "FAILED $n"
echo "[$(date +%T)] ALL_DONE"
