#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:1 --time=12:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/rr/%x_%j.log
# Round 2, arm A4' (exploratory): reasoning with the answer in a bare field (record field, 'mm' diff field).
# Usage: [TP=2] sbatch [--gres=gpu:rtx_pro_6000:2] -J NAME rr.sh OUTNAME MODEL_DIR ARGS...  (ARGS: --task --n --part --max-tokens --max-len)
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/rr
n=$1; M=$2; shift 2
nvidia-smi -L; echo "[$(date +%T)] $n $M $*"
$E/bin/python -m empty_trap.pilot_vllm --model $M --tp ${TP:-1} --mode reason --fmts ref+mm --plants all+first+late+pm1+own_late \
    --failed-only --reps 2 --chunk 2000 --keep-text 100000 --out $R/runs/rr/$n.jsonl "$@" || echo "FAILED $n"
echo "[$(date +%T)] ALL_DONE"
