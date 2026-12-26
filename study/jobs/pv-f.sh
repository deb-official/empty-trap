#!/bin/bash
#SBATCH --job-name=pv-f --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:h200:1 --time=5:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/pv/%x_%j.log
set -uo pipefail
cd /scratch/saharoy.d/empty-trap/code/7727eede880f2d55
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True; export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID; mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
P=/projects/MLIRLab/mistill/envs/opd/bin/python; O=/scratch/saharoy.d/empty-trap/runs/explore/pv/pv-f; mkdir -p $O
run() { n=$1; M=$2; shift 2; if [ -s "$O/$n.jsonl" ] && [ "$(wc -l < $O/$n.jsonl)" -gt 1 ]; then return; fi; echo "[$(date +%T)] $n"; $P -m empty_trap.pilot_vllm --model $M --tp 1 --out $O/$n.jsonl "$@" || echo "FAILED $n"; }
run q0.6 /scratch/saharoy.d/empty-trap-models/Qwen3-0.6B --agreement --task mul3x3+mul4x4+born+hash3x3 --header ref+said --think off --n 500 --max-len 4096
run q1.7 /scratch/saharoy.d/empty-trap-models/Qwen3-1.7B --agreement --task mul3x3+mul4x4+born+hash3x3 --header ref+said --think off --n 500 --max-len 4096
run q4 /scratch/saharoy.d/empty-trap-models/Qwen3-4B --agreement --task mul3x3+mul4x4+born+hash3x3 --header ref+said --think off --n 500 --max-len 4096
run q8 /scratch/saharoy.d/empty-trap-models/Qwen3-8B --agreement --task mul3x3+mul4x4+born+hash3x3 --header ref+said --think off --n 500 --max-len 4096
run mis /scratch/saharoy.d/empty-trap-models/Mistral-7B-Instruct-v0.3 --agreement --task mul3x3+mul4x4+born+hash3x3 --header ref+said --think off --n 500 --max-len 4096
run fal /scratch/saharoy.d/empty-trap-models/Falcon3-7B-Instruct --agreement --task mul3x3+mul4x4+born+hash3x3 --header ref+said --think off --n 500 --max-len 4096
run q14 /scratch/saharoy.d/empty-trap-models/Qwen3-14B --agreement --task mul3x3+mul4x4+born+hash3x3 --header ref+said --think off --n 500 --max-len 4096
run q32 /projects/MLIRLab/mistill/models/Qwen3-32B --agreement --task mul3x3+mul4x4+born+hash3x3 --header ref+said --think off --n 500 --max-len 4096
echo "[$(date +%T)] ALL_DONE"
