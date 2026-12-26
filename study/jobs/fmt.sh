#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=01:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/fmt/%x_%j.log
# Format check (exploratory, spent items only, no plant): can a direct reply be forced from a harmony-format model
# (gpt-oss-20b)? jobs/fmtcheck.py; code: $R/code-r4 (worktree 0b3a0d6) for the engine, the hints and the item loaders.
# Usage: sbatch -J NAME fmt.sh MODEL_DIR SHORTNAME N
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-r4
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
# attempt 1 (2171367) failed: FlashInfer attention chosen for the sinks, its decode kernel missing here; Triton
# attention supports sinks; the Marlin kernel for the MXFP4 experts avoids FlashInfer's MoE kernels as well
export FMT_ATTN=${FMT_ATTN:-TRITON_ATTN} FMT_MOE=${FMT_MOE:-marlin}
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
M=$1; n=$2; N=$3
OUT=$R/runs/fmt
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $OUT
nvidia-smi -L; echo "[$(date +%T)] $n $M N=$N"; md5sum src/empty_trap/pilot_vllm.py $R/jobs/fmtcheck.py
$E/bin/python $R/jobs/fmtcheck.py $M $OUT/fmt_${n}.jsonl $N || echo "FAILED $n"
echo "[$(date +%T)] ALL_DONE"
