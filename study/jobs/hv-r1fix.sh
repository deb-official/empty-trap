#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=04:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/cl/%x_%j.log
# Held-out models (exploratory; predictions in pilots.md "Held-out models, ClashEval with a wrapper control and
# margins"), the vLLM part in one job: ClashEval with the wrapper controls (as cl2.sh, $R/code-clash), then, with
# 'cr', the crossing pilot (A1) exactly as cr.sh ($R/code, the code A1's first five models ran).
# The same job with chat() fixed for R1 distills (worktree cc22e8d): code-clash-r1fix and code-r1fix are copies of
# code-clash and code with only that fix (pilots.md, "R1-Distill ran with its reasoning block open").
# Usage: sbatch -J NAME hv-r1fix.sh SHORTNAME MODEL_DIR [cr]
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/cl $R/runs/cr
n=$1; M=$2; cr=${3:-}
nvidia-smi -L; echo "[$(date +%T)] $n $M $cr"
cd $R/code-clash-r1fix
$E/bin/python -m empty_trap.pilot_vllm --model $M --tp 1 --clash --task clash --fmts passage+ref+id+prof+ref-ctl+id-ctl+prof-ctl \
    --clash-items $R/data/clash/items-56e7e08.jsonl --clash-prompts $R/data/clash/prompts-56e7e08.json \
    --chunk 8000 --max-len 16384 --out $R/runs/cl/${n}_clash.jsonl || echo "FAILED $n clash"
echo "[$(date +%T)] done clash"
if [ "$cr" = cr ]; then
  cd $R/code-r1fix
  for task in gsmhard bprod; do
    N=646; [ $task = bprod ] && N=600
    $E/bin/python -m empty_trap.pilot_vllm --model $M --tp 1 --crossing --task $task --n $N --fmts ref+id+prof \
        --max-len 4096 --out $R/runs/cr/${n}_${task}.jsonl || echo "FAILED $n $task"
    echo "[$(date +%T)] done $task"
  done
fi
echo "[$(date +%T)] ALL_DONE"
