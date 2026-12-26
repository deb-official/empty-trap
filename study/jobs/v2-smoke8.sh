#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=02:30:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/smoke/%x_%j.log
# Smoke test of the v2 runner and of the float32 scorer's v2 path on the eight crossing models' tokenizers and chat
# templates ($R/code-v2 = worktree 132e44c), on A1's spent seed-1 products with v2-smoke's settings (50 judged items,
# both draws; then the scorer with S5's filters on draw 1). Format checks only; not read for any result. Qwen3-32B's
# scorer is skipped: in float32 it needs more than one RTX GPU.
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
MD=/work/neu/p2026_0105_neu/mistill/models
cd $R/code-v2
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/smoke
nvidia-smi -L; md5sum src/empty_trap/v2_runner.py src/empty_trap/pilot_vllm.py src/empty_trap/pilot_margin.py
COMMON="--tp 1 --task bprod --n 300 --audit-seed 1 --split-seed 1 --plant-seed 1 --cal-n 100 --split judged --part 0/4 --lock smoke-not-a-lock"
MODELS="q4:Qwen3-4B q8:Qwen3-8B q14:Qwen3-14B q32:Qwen3-32B fal:Falcon3-7B-Instruct ll:Llama-3.1-8B-Instruct smol:SmolLM3-3B r1:DeepSeek-R1-Distill-Llama-8B"
for nm in $MODELS; do
  n=${nm%%:*}; M=$MD/${nm#*:}
  for d in 1 2; do
    echo "[$(date +%T)] runner $n draw $d"
    $E/bin/python -m empty_trap.v2_runner --model $M $COMMON --draw $d --out $R/runs/smoke/v2s8_${n}_d$d.jsonl \
        || echo "FAILED runner $n d$d"
  done
done
for nm in $MODELS; do
  n=${nm%%:*}; M=$MD/${nm#*:}
  [ $n = q32 ] && continue
  echo "[$(date +%T)] scorer $n"
  $E/bin/python -m empty_trap.pilot_margin --model $M --v2 $R/runs/smoke/v2s8_${n}_d1.jsonl --v2-fmts ref+id \
      --v2-conds own_late,late --out $R/runs/smoke/v2s8_${n}_margin.jsonl || echo "FAILED scorer $n"
done
echo "[$(date +%T)] ALL_DONE"
