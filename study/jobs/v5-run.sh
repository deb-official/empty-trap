#!/bin/bash
# Protocol v5's judged jobs (part A) on one 8-GPU node (protocol-v5.md). Usage: v5-run.sh GPU
# GPU worker of a shared queue over jobs/v5a.tsv (copied to ~/code-v5/v5a.tsv), each line through the code branch's slurm/runs.sbatch,
# unchanged, claimed by an atomic mkdir, largest model first (as protocol v4's part C). Models: the trainer's pinned revisions, already in
# the Hugging Face cache (HF_HUB_OFFLINE=1, runs.sbatch's default). Outputs ~/v5runs/<run name>; logs ~/v5-logs/<run name>.log.
set -uo pipefail
G=$1 C=$HOME/code-v5 O=$HOME/v5runs
mkdir -p $O/.claims $HOME/v5-logs
export CUDA_VISIBLE_DEVICES=$G
echo "[$(date +%T)] worker on GPU $G"
for tag in 4B SmolLM3 1.7B 0.6B; do
  grep -P "^${tag}_" $C/v5a.tsv | while IFS=$'\t' read -r name rest; do
    mkdir $O/.claims/$name 2>/dev/null || continue
    printf '%s\t%s\n' "$name" "$rest" > /tmp/v5a.$name.tsv
    (cd $C && PYTHON=$HOME/env/bin/python ONLY="$name" RUNS=/tmp/v5a.$name.tsv OUT=$O bash slurm/runs.sbatch) \
      > $HOME/v5-logs/$name.log 2>&1 || echo "FAILED $name"
  done
done
echo "[$(date +%T)] ALL_DONE GPU $G"
