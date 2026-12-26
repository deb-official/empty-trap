#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:1 --time=03:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/ab/%x_%j.log
# Round 2 upside (exploratory): attention from the reply to the shown number, removed by reply position (pilot_block).
# Usage: sbatch -J NAME ab.sh NAME MODEL_DIR
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export EMPTY_TRAP_DATA=$R/data PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
mkdir -p $R/runs/ab
n=$1; M=$2
nvidia-smi -L; echo "[$(date +%T)] $n $M"
for task in gsmhard bprod; do
  N=646; [ $task = bprod ] && N=600
  $E/bin/python -m empty_trap.pilot_block --model $M --task $task --n $N --fmts ref+id+prof \
      --out $R/runs/ab/${n}_${task}.jsonl || echo "FAILED $n $task"
  echo "[$(date +%T)] done $task"
done
echo "[$(date +%T)] ALL_DONE"
