#!/bin/bash
# Protocol v4's judged jobs on one 8-GPU node (protocol-v4.md). Usage: v4-run.sh GPUS JOB.
# Part D (JOB d-q4, d-q32, d-granite): jobs/think_v4.py, 1,500 products, seed 811, low effort, at protocol v3's eight cells; outputs
#   ~/v4runs/D-<model>.jsonl, the names analysis/v4_read.py keys on. Files beside think_screen.py and think_pilot.py in ~/code-sq.
# Part C (JOB c-<n>): GPU worker n of the shared queue over jobs/v4c.tsv, each line through the code branch's slurm/runs.sbatch, unchanged,
#   claimed by an atomic mkdir, largest model first (as the controls' queue.sh). Outputs $E/runs/v4c/<run name>.
# A job is rerun once, unchanged, only if it did not finish or its row count is wrong.
set -uo pipefail
G=$1 J=$2 M=$HOME/models E=/scratch/saharoy.d/empty-trap/ctl O=$HOME/v4runs
mkdir -p $O
export CUDA_VISIBLE_DEVICES=$G HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
echo "[$(date +%T)] $J on GPUs $G"; nvidia-smi -L
D() { cd ~/code-sq && PYTHONPATH=src:. VLLM_LOGGING_LEVEL=WARNING VLLM_USE_FLASHINFER_SAMPLER=0 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
      EMPTY_TRAP_MAX_BATCHED=16384 TORCHINDUCTOR_CACHE_DIR=/tmp/inductor.$J VLLM_CACHE_ROOT=/tmp/vllm.$J \
      $HOME/envv/bin/python think_v4.py --model $1 --name D-$J --style $2 --effort low --n 1500 --seed 811 --budgets $3 ${4:-} --out $O/D-${J#d-}.jsonl; }
C() {  # a shared queue: each GPU takes the next unclaimed line, largest model first
  mkdir -p $E/runs/v4c/.claims
  for tag in 4B SmolLM3 1.7B 0.6B; do
    grep -P "^${tag}_" $E/code-v4/v4c.tsv | while IFS=$'\t' read -r name rest; do
      mkdir $E/runs/v4c/.claims/$name 2>/dev/null || continue
      printf '%s\t%s\n' "$name" "$rest" > /tmp/v4c.$name.tsv
      (cd $E/code-v4 && PYTHON=$HOME/env/bin/python EMPTY_TRAP_MODELS=$E/models ONLY="$name" RUNS=/tmp/v4c.$name.tsv OUT=$E/runs/v4c bash slurm/runs.sbatch) \
        > $HOME/v4-logs/$name.log 2>&1 || echo "FAILED $name"
    done
  done
}
case $J in
  d-q4) D $E/models/Qwen3-4B qwen 256+512+1024 ;;
  d-q32) export EMPTY_TRAP_NO_CUSTOM_AR=1; D $M/Qwen3-32B qwen 256+512+1024 "--tp 2" ;;  # GPUS: two ids
  d-granite) D $M/granite-3.3-8b-instruct granite 256+512 ;;
  c-*) mkdir -p $HOME/v4-logs; C ;;
  *) echo "unknown job $J"; exit 2 ;;
esac || echo "FAILED $J"
echo "[$(date +%T)] ALL_DONE $J"
