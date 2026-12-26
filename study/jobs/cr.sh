#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:1 --time=10:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/cr/%x_%j.log
# Round 2, experiment A1 (exploratory): the crossing pilot, GSM-Hard (all 646 eligible) and boundary products (600).
# Usage: sbatch -J NAME cr.sh SHORTNAME MODEL_DIR
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/cr
n=$1; M=$2
nvidia-smi -L; echo "[$(date +%T)] $n $M"
for task in gsmhard bprod; do
  N=646; [ $task = bprod ] && N=600
  $E/bin/python -m empty_trap.pilot_vllm --model $M --tp 1 --crossing --task $task --n $N --fmts ref+id+prof \
      --max-len 4096 --out $R/runs/cr/${n}_${task}.jsonl || echo "FAILED $n $task"
  echo "[$(date +%T)] done $task"
done
echo "[$(date +%T)] ALL_DONE"
