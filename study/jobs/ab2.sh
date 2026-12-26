#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:1 --time=04:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/ab2/%x_%j.log
# Round 2b, ab2 (exploratory; predictions in pilots.md, 'Attention removed by reply position, ab2'): pilot_block
# --design v2, the unrelated number scored under the same blocks, 'mid' and 'wide' blocks, a no-number span.
# Code: $R/code-clash (worktree c5aba57; pilot_block b505d6ed).
# Usage: sbatch -J NAME ab2.sh NAME MODEL_DIR [N]   (N problems a task, default all; outputs in runs/$OUTDIR, default ab2)
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-clash
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export EMPTY_TRAP_DATA=$R/data PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
O=$R/runs/${OUTDIR:-ab2}
mkdir -p $O
n=$1; M=$2; NN=${3:-}
nvidia-smi -L; echo "[$(date +%T)] $n $M ${NN:-all}"
for task in gsmhard bprod; do
  N=646; [ $task = bprod ] && N=600
  [ -n "$NN" ] && N=$NN
  $E/bin/python -m empty_trap.pilot_block --model $M --task $task --n $N --fmts ref+id+prof --design v2 \
      --out $O/${n}_${task}.jsonl || echo "FAILED $n $task"
  echo "[$(date +%T)] done $task"
done
echo "[$(date +%T)] ALL_DONE"
