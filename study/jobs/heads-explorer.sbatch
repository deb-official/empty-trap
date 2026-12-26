#!/bin/bash
# Protocol v8 on Explorer: one model per array task (0-10), one H200 each.
#   sbatch --array=0-10 v8-explorer.sbatch            judged run (seeds 801/802)
#   SMOKE=1 sbatch --array=3 v8-explorer.sbatch       smoke (seeds 901/902, n 16; never read for a verdict)
# If no H200 is free, submit with --gres=gpu:a100:1 (never a bare gpu:1: it can land on a 16 GB card).
# A failed task is rerun once by hand, unchanged: remove its output folder, then resubmit that array index.
#SBATCH --partition=gpu --gres=gpu:h200:1 --nodes=1 --ntasks=1 --cpus-per-task=4 --mem=64G --time=04:00:00 --job-name=v8
#SBATCH --output=/scratch/saharoy.d/empty-trap/v8/logs/%x_%A_%a.log
set -uo pipefail
E=/scratch/saharoy.d/empty-trap/v8
MODELS=(Qwen3-0.6B Qwen3-1.7B Qwen3-4B Qwen3-8B Qwen3-14B SmolLM3-3B Llama-3.1-8B-Instruct Falcon3-7B-Instruct
        OLMo-2-7B-Instruct Mistral-7B-Instruct-v0.3 Phi-4-mini-instruct)
M=${MODELS[$SLURM_ARRAY_TASK_ID]}
PY=/projects/MLIRLab/mistill/envs/opd/bin/python
export PYTHONPATH=$E/code/src HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
export EMPTY_TRAP_MODELS=/scratch/saharoy.d/empty-trap-models PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
# the lock's hashes (filled in at the lock; the code is refused if any differs)
sha256sum -c --quiet $E/lock-hashes.txt || { echo "CODE DIFFERS FROM THE LOCK"; exit 1; }
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
if [ "${SMOKE:-}" = 1 ]; then OUT=$E/smoke/$M; X=--smoke; else OUT=$E/runs/$M; X=; fi
[ -e $OUT/done ] && { echo "already done: $M"; exit 0; }
[ -e $OUT ] && { echo "REFUSED: $OUT exists without done (remove it by hand to rerun once)"; exit 1; }
$PY -W ignore $E/heads_draft.py --model $M --release $E/release-induction --out $OUT $X </dev/null \
  && echo "V8_DONE $M" || echo "FAILED $M"
