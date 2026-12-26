#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:2 --time=12:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/rr/%x_%j.log
# rr.sh for two cards (generated from rr.sh by sed): the same run from $R/code-tp2 (pilot_vllm of 67e2187 with the
# custom all-reduce switch, e5e3797 on the local branch explore/q32-tp2), TP=2, EMPTY_TRAP_NO_CUSTOM_AR=1; OUTDIR (default
# runs/rr) for a smoke test. rr.sh's own header: Round 2, arm A4' (exploratory): reasoning with the answer in a bare
# field (record field, 'mm' diff field).
# Usage: sbatch -J NAME rr-tp2.sh OUTNAME MODEL_DIR ARGS...  (ARGS: --task --n --part --max-tokens --max-len)
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
D=${OUTDIR:-$R/runs/rr}
cd $R/code-tp2
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True EMPTY_TRAP_NO_CUSTOM_AR=1
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $D
n=$1; M=$2; shift 2
nvidia-smi -L; echo "[$(date +%T)] $n $M $* (TP=2, custom all-reduce off; pilot_vllm $(md5sum src/empty_trap/pilot_vllm.py | cut -c1-8))"
$E/bin/python -m empty_trap.pilot_vllm --model $M --tp 2 --mode reason --fmts ref+mm --plants all+first+late+pm1+own_late \
    --failed-only --reps 2 --chunk 2000 --keep-text 100000 --out $D/$n.jsonl "$@" || echo "FAILED $n"
echo "[$(date +%T)] ALL_DONE"
