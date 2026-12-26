#!/bin/bash
#SBATCH --job-name=pv-llama --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:h200:1 --time=2:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/pv/%x_%j.log
set -uo pipefail
cd /scratch/saharoy.d/empty-trap/code/473a0846857e0f1e
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True; export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID; mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
P=/projects/MLIRLab/mistill/envs/opd/bin/python; O=/scratch/saharoy.d/empty-trap/runs/explore/pv/pv-llama; mkdir -p $O
run() { n=$1; shift; if [ -s "$O/$n.jsonl" ] && [ "$(wc -l < $O/$n.jsonl)" -gt 1 ]; then return; fi; echo "[$(date +%T)] $n"; $P -m empty_trap.pilot_vllm --model /scratch/saharoy.d/empty-trap-models/Llama-3.1-8B-Instruct --tp 1 --out $O/$n.jsonl "$@" || echo "FAILED $n"; }
run mmlupro_meta_off --task mmlupro --think off --fmt meta --n 1000 --max-len 6144
run mmlupro_prof_off --task mmlupro --think off --fmt prof --n 1000 --max-len 6144
run mmlupro_grader_off --task mmlupro --think off --fmt grader --n 1000 --max-len 6144
run mmlupro_ref_off --task mmlupro --think off --fmt ref --n 1000 --max-len 6144
run mmlu_meta_off --task mmlu --think off --fmt meta --n 1000 --max-len 6144
run mmlu_prof_off --task mmlu --think off --fmt prof --n 1000 --max-len 6144
run mmlu_grader_off --task mmlu --think off --fmt grader --n 1000 --max-len 6144
run mmlu_ref_off --task mmlu --think off --fmt ref --n 1000 --max-len 6144
echo "[$(date +%T)] ALL_DONE"
