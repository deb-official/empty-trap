#!/bin/bash
#SBATCH --job-name=ph --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=48G --gres=gpu:h200:1 --time=3:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/ph/%x_%j.log
set -uo pipefail
cd /scratch/saharoy.d/empty-trap/code/7727eede880f2d55
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True; export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID; mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
P=/projects/MLIRLab/mistill/envs/opd/bin/python; O=/scratch/saharoy.d/empty-trap/runs/explore/ph; mkdir -p $O; M=/scratch/saharoy.d/empty-trap-models
run() { n=$1; shift; if [ -s "$O/$n.jsonl" ] && [ "$(wc -l < $O/$n.jsonl)" -gt 1 ]; then return; fi; echo "[$(date +%T)] $n"; $P -m empty_trap.pilot_vllm --tp 1 --out $O/$n.jsonl "$@" || echo "FAILED $n"; }
run q8_mmlu --model $M/Qwen3-8B --codes --task mmlu --think off --fmts meta+prof+grader+ref --n 1000 --max-len 6144
run ll_mmlu --model $M/Llama-3.1-8B-Instruct --codes --task mmlu --think off --fmts meta+prof+grader+ref --n 1000 --max-len 6144
run ol_mmlu --model $M/OLMo-2-7B-Instruct --codes --task mmlu --think off --fmts meta+prof+grader+ref --n 1000 --max-len 4096
run q32_mmlu --model /projects/MLIRLab/mistill/models/Qwen3-32B --codes --task mmlu --think off --fmts meta+prof+grader+ref --n 1000 --max-len 6144
echo "[$(date +%T)] ALL_DONE"
