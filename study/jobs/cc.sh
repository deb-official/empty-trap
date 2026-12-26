#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:1 --time=03:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/cc/%x_%j.log
# The round 2b missing cell (exploratory; predictions in pilots.md "The missing cell"): the crossing runner with the
# 'ctx' wording (a retrieved-context sentence) and the bprod32 pool. Code: $R/code-clash (worktree 8a224e4 or later;
# its crossing code is the one $R/code ran for A1).
# Usage: sbatch -J NAME cc.sh SHORTNAME MODEL_DIR TASK:FMTS:N [TASK:FMTS:N ...]   (outputs in runs/$OUTDIR, default cc)
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-clash
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
O=$R/runs/${OUTDIR:-cc}
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $O
n=$1; M=$2; shift 2
nvidia-smi -L; echo "[$(date +%T)] $n $M $*"
for spec in "$@"; do
  IFS=: read -r task fmts N <<< "$spec"
  $E/bin/python -m empty_trap.pilot_vllm --model $M --tp 1 --crossing --task $task --n $N --fmts $fmts \
      --max-len 4096 --out $O/${n}_${task}.jsonl || echo "FAILED $n $task"
  echo "[$(date +%T)] done $task"
done
echo "[$(date +%T)] ALL_DONE"
