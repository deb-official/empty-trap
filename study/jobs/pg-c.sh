#!/bin/bash
#SBATCH --job-name=pg-c --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:h200:1 --time=6:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/pg/%x_%j.log
set -uo pipefail
cd /scratch/saharoy.d/empty-trap/code/7727eede880f2d55
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True; export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID; mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
P=/projects/MLIRLab/mistill/envs/opd/bin/python; O=/scratch/saharoy.d/empty-trap/runs/explore/pg; mkdir -p $O; M=/scratch/saharoy.d/empty-trap-models
run() { n=$1; Mo=$2; shift 2; if [ -s "$O/$n.jsonl" ] && [ "$(wc -l < $O/$n.jsonl)" -gt 1 ]; then return; fi; echo "[$(date +%T)] $n"; $P -m empty_trap.pilot_vllm --model $Mo --tp 1 --out $O/$n.jsonl "$@" || echo "FAILED $n"; }
for m in "q32:/projects/MLIRLab/mistill/models/Qwen3-32B" "q14:$M/Qwen3-14B" "q4:$M/Qwen3-4B" "mis:$M/Mistral-7B-Instruct-v0.3" "ol:$M/OLMo-2-7B-Instruct" "fal:$M/Falcon3-7B-Instruct" "phi:$M/Phi-4-mini-instruct" "smol:$M/SmolLM3-3B"; do
  name=${m%%:*}; path=${m#*:}
  for t in gsmhard aime gsm8k; do run ${name}_direct_$t $path --task $t --mode direct --n 500 --max-len 4096; done
done
echo "[$(date +%T)] ALL_DONE"
