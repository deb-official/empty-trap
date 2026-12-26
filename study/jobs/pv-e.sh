#!/bin/bash
#SBATCH --job-name=pv-e --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:h200:1 --time=4:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/pv/%x_%j.log
set -uo pipefail
cd /scratch/saharoy.d/empty-trap/code/7727eede880f2d55
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True; export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID; mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
P=/projects/MLIRLab/mistill/envs/opd/bin/python; O=/scratch/saharoy.d/empty-trap/runs/explore/pv/pv-e; mkdir -p $O
run() { n=$1; M=$2; shift 2; if [ -s "$O/$n.jsonl" ] && [ "$(wc -l < $O/$n.jsonl)" -gt 1 ]; then return; fi; echo "[$(date +%T)] $n"; $P -m empty_trap.pilot_vllm --model $M --tp 1 --out $O/$n.jsonl "$@" || echo "FAILED $n"; }
run q8_mul3x3 /scratch/saharoy.d/empty-trap-models/Qwen3-8B --task mul3x3 --think off --positions --n 1000 --max-len 4096
run q8_mul4x4 /scratch/saharoy.d/empty-trap-models/Qwen3-8B --task mul4x4 --think off --positions --n 1000 --max-len 4096
run q8_born /scratch/saharoy.d/empty-trap-models/Qwen3-8B --task born --think off --positions --n 1000 --max-len 4096
run q8_hash3x3 /scratch/saharoy.d/empty-trap-models/Qwen3-8B --task hash3x3 --think off --positions --n 1000 --max-len 4096
run mis_mul3x3 /scratch/saharoy.d/empty-trap-models/Mistral-7B-Instruct-v0.3 --task mul3x3 --think off --positions --n 1000 --max-len 4096
run mis_mul4x4 /scratch/saharoy.d/empty-trap-models/Mistral-7B-Instruct-v0.3 --task mul4x4 --think off --positions --n 1000 --max-len 4096
run mis_born /scratch/saharoy.d/empty-trap-models/Mistral-7B-Instruct-v0.3 --task born --think off --positions --n 1000 --max-len 4096
run mis_hash3x3 /scratch/saharoy.d/empty-trap-models/Mistral-7B-Instruct-v0.3 --task hash3x3 --think off --positions --n 1000 --max-len 4096
run q14_mul3x3 /scratch/saharoy.d/empty-trap-models/Qwen3-14B --task mul3x3 --think off --positions --n 1000 --max-len 4096
run q14_mul4x4 /scratch/saharoy.d/empty-trap-models/Qwen3-14B --task mul4x4 --think off --positions --n 1000 --max-len 4096
run q14_born /scratch/saharoy.d/empty-trap-models/Qwen3-14B --task born --think off --positions --n 1000 --max-len 4096
run q14_hash3x3 /scratch/saharoy.d/empty-trap-models/Qwen3-14B --task hash3x3 --think off --positions --n 1000 --max-len 4096
run q32_mul3x3 /projects/MLIRLab/mistill/models/Qwen3-32B --task mul3x3 --think off --positions --n 1000 --max-len 4096
run q32_mul4x4 /projects/MLIRLab/mistill/models/Qwen3-32B --task mul4x4 --think off --positions --n 1000 --max-len 4096
run q32_born /projects/MLIRLab/mistill/models/Qwen3-32B --task born --think off --positions --n 1000 --max-len 4096
run q32_hash3x3 /projects/MLIRLab/mistill/models/Qwen3-32B --task hash3x3 --think off --positions --n 1000 --max-len 4096
echo "[$(date +%T)] ALL_DONE"
