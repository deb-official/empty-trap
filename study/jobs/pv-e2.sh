#!/bin/bash
#SBATCH --job-name=pv-e2 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=48G --gres=gpu:h200:1 --time=3:00:00
#SBATCH --output=/scratch/saharoy.d/empty-trap/runs/explore/pv/%x_%j.log
set -uo pipefail
cd /scratch/saharoy.d/empty-trap/code/7727eede880f2d55
export PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 VLLM_LOGGING_LEVEL=WARNING
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True; export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID; mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
P=/projects/MLIRLab/mistill/envs/opd/bin/python; M=/scratch/saharoy.d/empty-trap-models
run() { O=$1; n=$2; shift 2; mkdir -p $O; if [ -s "$O/$n.jsonl" ] && [ "$(wc -l < $O/$n.jsonl)" -gt 1 ]; then return; fi; echo "[$(date +%T)] $n"; $P -m empty_trap.pilot_vllm --tp 1 --out $O/$n.jsonl "$@" || echo "FAILED $n"; }
E=/scratch/saharoy.d/empty-trap/runs/explore/pv/pv-e2; L=/scratch/saharoy.d/empty-trap/runs/explore/pv/pv-llama2
# pilot E for the one-digit-per-token models that the digit lookup missed (Mistral) or that were not run (Falcon3)
for t in mul3x3 mul4x4 born hash3x3; do run $E mis_$t --model $M/Mistral-7B-Instruct-v0.3 --task $t --think off --positions --n 1000 --max-len 4096; done
for t in mul3x3 mul4x4 born hash3x3; do run $E fal_$t --model $M/Falcon3-7B-Instruct --task $t --think off --positions --n 1000 --max-len 4096; done
# Llama multiple choice again with one BOS token (pv-llama had two)
for f in meta prof ref; do run $L mmlu_${f}_off --model $M/Llama-3.1-8B-Instruct --task mmlu --think off --fmt $f --n 1000 --max-len 6144; done
run $L mmlupro_meta_off --model $M/Llama-3.1-8B-Instruct --task mmlupro --think off --fmt meta --n 1000 --max-len 6144
echo "[$(date +%T)] ALL_DONE"
