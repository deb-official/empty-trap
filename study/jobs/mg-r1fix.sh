#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=01:30:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/mg/%x_%j.log
# Round 2b, the token-level test (exploratory; predictions in pilots.md 'The token-level test'): every number shown
# in the ClashEval runs (runs/cl) and the crossing runs (runs/cr), written as the reply with nothing shown, scored in
# float32 (pilot_margin.py). Code: $R/code-clash (the worktree's runner; the other jobs keep $R/code).
# The same job with chat() fixed for R1 distills (worktree cc22e8d): code-clash-r1fix is a copy of code-clash with
# only that fix (pilots.md, "R1-Distill ran with its reasoning block open").
# Usage: sbatch -J NAME mg-r1fix.sh SHORTNAME MODEL_DIR
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-clash-r1fix
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export EMPTY_TRAP_DATA=$R/data PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
mkdir -p $R/runs/mg
n=$1; M=$2
nvidia-smi -L; echo "[$(date +%T)] $n $M"
$E/bin/python -m empty_trap.pilot_margin --model $M \
    --clash-items $R/data/clash/items-56e7e08.jsonl --clash-prompts $R/data/clash/prompts-56e7e08.json \
    --clash-own $R/runs/cl/${n}_clash.jsonl --cross $R/runs/cr/${n}_bprod.jsonl,$R/runs/cr/${n}_gsmhard.jsonl \
    --out $R/runs/mg/${n}_margin.jsonl || echo "FAILED $n"
echo "[$(date +%T)] ALL_DONE"
