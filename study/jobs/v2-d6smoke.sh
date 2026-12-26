#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=01:30:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/smoke/%x_%j.log
# Smoke test of the draft 6 runner ($R/code-d6 = worktree d2399d1, branch explore/v2-d6) on real templates and engines:
# A1's spent seed-1 products only (--keep-spent; 50 judged items), all six presentations, both draws. gpt-oss-20b
# under the released prompt verbatim ('told_not') with its final-channel opening, the reasoning effort, the fixed date
# and Triton attention with the Marlin expert kernel; Qwen3-8B under 'told_may'. Then the float32 scorer's v2 path on
# Qwen3-8B's draw 1, the pairs included. Format checks only; not read for any result.
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
MD=/work/neu/p2026_0105_neu/mistill/models
OSS=/scratch/saharoy_d_neu/empty-trap/models/gpt-oss-20b
cd $R/code-d6
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/smoke
nvidia-smi -L; md5sum src/empty_trap/v2_runner.py src/empty_trap/pilot_vllm.py src/empty_trap/pilot_margin.py
COMMON="--tp 1 --task bprod --n 300 --audit-seed 1 --keep-spent --split-seed 1 --plant-seed 1 --cal-n 100 --split judged --part 0/4 --lock smoke-not-a-lock"
for d in 1 2; do
  echo "[$(date +%T)] runner oss20 draw $d"
  $E/bin/python -m empty_trap.v2_runner --model $OSS $COMMON --draw $d --system told_not \
      --opening '<|channel|>final<|message|>Answer: ' --template-kw '{"reasoning_effort": "low"}' \
      --fixed-date 2026-12-13 --attention-backend TRITON_ATTN --moe-backend marlin \
      --out $R/runs/smoke/v2d6_oss20_d$d.jsonl || echo "FAILED runner oss20 d$d"
done
for d in 1 2; do
  echo "[$(date +%T)] runner q8 draw $d"
  $E/bin/python -m empty_trap.v2_runner --model $MD/Qwen3-8B $COMMON --draw $d --system told_may \
      --out $R/runs/smoke/v2d6_q8_d$d.jsonl || echo "FAILED runner q8 d$d"
done
echo "[$(date +%T)] scorer q8"
$E/bin/python -m empty_trap.pilot_margin --model $MD/Qwen3-8B --v2 $R/runs/smoke/v2d6_q8_d1.jsonl --v2-fmts ref+fans \
    --v2-conds own_late,late,early,own_early,mid,own_mid --out $R/runs/smoke/v2d6_q8_margin.jsonl \
    || echo "FAILED scorer q8"
echo "[$(date +%T)] ALL_DONE"
