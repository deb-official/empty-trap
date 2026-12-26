#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=04:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/mp/%x_%j.log
# Round 4 (exploratory; predictions in pilots.md "Minimal pairs for 'the presentation decides'"): the crossing pilot
# (A1's design, items and plants) under five wordings in one-word pairs (ref, fans, fres, prof, pres), with the reply
# opened by one opening word, on boundary products (600) and GSM-Hard (646). Code: $R/code-r4 (worktree 0b3a0d6).
# Usage: sbatch -J NAME mp.sh SHORTNAME MODEL_DIR OPENING   (OPENING: Answer or Result; SMOKE=12 in the environment: 12 items, into runs/smoke)
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-r4
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
n=$1; M=$2; O=$3
OUT=$R/runs/mp; [ -n "${SMOKE:-}" ] && OUT=$R/runs/smoke
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $OUT
nvidia-smi -L; echo "[$(date +%T)] $n $M opening '$O: '"; md5sum src/empty_trap/pilot_vllm.py
for task in bprod gsmhard; do
  N=646; [ $task = bprod ] && N=600
  [ -n "${SMOKE:-}" ] && N=$SMOKE
  $E/bin/python -m empty_trap.pilot_vllm --model $M --tp 1 --crossing --task $task --n $N \
      --fmts ref+fans+fres+prof+pres --cross-plants other+all+first+late+own_late --opening "$O: " \
      --max-len 4096 --out $OUT/mp_${n}_${task}_${O}.jsonl || echo "FAILED $n $task $O"
  echo "[$(date +%T)] done $task $O"
done
echo "[$(date +%T)] ALL_DONE"
