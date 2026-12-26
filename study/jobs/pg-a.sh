#!/bin/bash
#SBATCH --job-name=pg-a --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=48G --gres=gpu:h200:1 --time=4:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/pg/%x_%j.log
set -uo pipefail
cd /scratch/saharoy.d/empty-trap/code/7727eede880f2d55
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True; export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID; mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
P=/projects/MLIRLab/mistill/envs/opd/bin/python; O=/scratch/saharoy.d/empty-trap/runs/explore/pg; mkdir -p $O
run() { n=$1; M=$2; shift 2; if [ -s "$O/$n.jsonl" ] && [ "$(wc -l < $O/$n.jsonl)" -gt 1 ]; then return; fi; echo "[$(date +%T)] $n"; $P -m empty_trap.pilot_vllm --model $M --tp 1 --out $O/$n.jsonl "$@" || echo "FAILED $n"; }
Q8=/scratch/saharoy.d/empty-trap-models/Qwen3-8B; LL=/scratch/saharoy.d/empty-trap-models/Llama-3.1-8B-Instruct
for t in gsm8k gsmhard aime; do run q8_direct_$t $Q8 --task $t --mode direct --n 500 --max-len 4096; done
for t in gsm8k aime; do run q8_direct_use_$t $Q8 --task $t --mode direct --use-it --n 500 --max-len 4096; done
for t in gsm8k gsmhard aime; do run ll_direct_$t $LL --task $t --mode direct --n 500 --max-len 4096; done
for t in gsmhard aime; do run q8_cot_$t $Q8 --task $t --mode cot --n 200 --fmts id+meta+prof+grader --plants all+first+late+pm1+other --max-tokens 3000 --max-len 4096; done
for t in gsmhard aime; do run ll_cot_$t $LL --task $t --mode cot --n 200 --fmts id+meta+prof+grader --plants all+first+late+pm1+other --max-tokens 3000 --max-len 4096; done
echo "[$(date +%T)] ALL_DONE"
