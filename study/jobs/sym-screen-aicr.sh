#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:1 --time=00:30:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/sym/%x_%j.log
# The symbol test's screen (outcome-blind; rule in pilots.md "Symbol screen") on AICR: protocol v2's admitted models.
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-r4
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0 EMPTY_TRAP_MAX_BATCHED=8192
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
nvidia-smi -L; echo "[$(date +%T)] $*"
M=/scratch/saharoy_d_neu/empty-trap/models
for x in glm:$M/GLM-4-9B-0414 granite:$M/granite-3.3-8b-instruct marin:$M/marin-8b-instruct afm:$M/AFM-4.5B phi4:$M/phi-4; do
  echo "[$(date +%T)] $x"
  $E/bin/python $R/jobs/sym_screen.py --model ${x#*:} --name ${x%%:*} --n 400 --seed 301 --out $R/runs/sym/${x%%:*}.jsonl || echo "FAILED $x"
done
echo "[$(date +%T)] ALL_DONE"
