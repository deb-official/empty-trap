#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=64G --gres=gpu:rtx_pro_6000:1 --time=00:40:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/smoke/%x_%j.log
# Smoke test of rb.sh's two commands on 12 items (Qwen3-4B); not read for any prediction.
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-r3
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/smoke
M=/work/neu/p2026_0105_neu/mistill/models/Qwen3-4B
COMMON="--model $M --tp 1 --task bornq --n 12 --audit-seed 3 --min-digits 4 --fmts ref+meta --plants all+first+late+pm1+other+own_late --failed-only"
$E/bin/python -m empty_trap.pilot_vllm $COMMON --mode direct --max-len 4096 --out $R/runs/smoke/rb_q4_direct.jsonl || echo "FAILED direct"
$E/bin/python -m empty_trap.pilot_vllm $COMMON --mode reason --reps 2 --max-tokens 8192 --max-len 10240 --keep-text 100000 \
    --chunk 2000 --part 1/2 --out $R/runs/smoke/rb_q4_reason.jsonl || echo "FAILED reason"
echo ALL_DONE
