#!/bin/bash
# Protocol v3's judged jobs on the Lambda node (A100 80 GB). Usage: v3-lambda.sh GPUS JOB, JOB one of the lines below.
# Part A: jobs/think_screen.py with every condition (nothing twice, the answer, another answer, the all-digit, first-digit and
# second-to-last-digit plants), 1,500 products, seed 511, at the cell's admitted budgets. Part B: jobs/start_test.py, 2,000
# products, seed 701. The files are beside think_pilot.py and order_pilot.py in ~/code-sq, with the code repository's src/ (as in
# the screen). A job is rerun once, unchanged, only if it did not finish or its row count is wrong (the protocol's Validity).
set -uo pipefail
G=$1 J=$2 M=$HOME/models Q4=/scratch/saharoy.d/empty-trap/ctl/models/Qwen3-4B O=$HOME/v3runs
mkdir -p $O; cd ~/code-sq
export CUDA_VISIBLE_DEVICES=$G PYTHONPATH=src:. HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING VLLM_USE_FLASHINFER_SAMPLER=0 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True EMPTY_TRAP_MAX_BATCHED=16384
export TORCHINDUCTOR_CACHE_DIR=/tmp/inductor.$J VLLM_CACHE_ROOT=/tmp/vllm.$J
P=$HOME/envv/bin/python
A() { $P think_screen.py --model $1 --name A-$J --style $2 --effort low --n 1500 --seed 511 --budgets $3 ${4:-} --out $O/A-$J.jsonl; }
B() { $P start_test.py --model $1 --name B-$J --n 2000 --seed 701 --out $O/B-$J.jsonl; }
nvidia-smi -L; echo "[$(date +%T)] $J"
case $J in
  q4) A $Q4 qwen 256+512+1024 ;;
  granite) A $M/granite-3.3-8b-instruct granite 256+512 ;;
  q32) export EMPTY_TRAP_NO_CUSTOM_AR=1; A $M/Qwen3-32B qwen 256+512+1024 "--tp 2" ;;  # GPUS: two ids, e.g. 2,4
  afm) B $M/AFM-4.5B ;;
  glm) B $M/GLM-4-9B-0414 ;;
  granite-b) B $M/granite-3.3-8b-instruct ;;
  marin) B $M/marin-8b-instruct ;;
  *) echo "unknown job $J"; exit 2 ;;
esac || echo "FAILED $J"
echo "[$(date +%T)] ALL_DONE $J"
