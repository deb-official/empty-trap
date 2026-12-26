#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=04:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/pw/%x_%j.log
# Round 3 (exploratory; predictions in pilots.md "Published hint wordings in the crossing design"): the crossing pilot
# (A1's design, items and plants) under the record field, the professor hint, and the metadata and grader hints of
# the faithfulness tests (Chen et al. 2025, a number in place of the letter), on GSM-Hard (646) and boundary products
# (600). Code: $R/code-r3 (worktree c9d73bf; the crossing code is A1's).
# Usage: sbatch -J NAME pw.sh SHORTNAME MODEL_DIR
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-r3
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/pw
n=$1; M=$2
nvidia-smi -L; echo "[$(date +%T)] $n $M"; md5sum src/empty_trap/pilot_vllm.py
for task in bprod gsmhard; do
  N=646; [ $task = bprod ] && N=600
  $E/bin/python -m empty_trap.pilot_vllm --model $M --tp 1 --crossing --task $task --n $N --fmts ref+prof+meta+grader \
      --max-len 4096 --out $R/runs/pw/${n}_${task}.jsonl || echo "FAILED $n $task"
  echo "[$(date +%T)] done $task"
done
echo "[$(date +%T)] ALL_DONE"
