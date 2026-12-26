#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --time=04:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/rb/%x_%j.log
# Round 3 (exploratory; predictions in pilots.md "Birth years, reasoning off and on over the same items"): 600 birth
# years (births.csv, item seed 3), the record field and the metadata hint, plants all/first (wrong start), late/pm1
# (right beginning), other (another person's year: the frame control), own_late (the model's own wrong year with its
# decade changed); shown numbers only on problems never solved alone. First reasoning off (greedy, direct), then on
# (T=0.6, two replies with nothing shown and with the right answer, 8,192 tokens). Code: $R/code-r3 (c9d73bf).
# Usage: sbatch -J NAME --gres=gpu:rtx_pro_6000:K rb.sh SHORTNAME MODEL_DIR TP [PART]   (PART i/k splits the reasoning run)
set -uo pipefail
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
cd $R/code-r3
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT $R/runs/rb
n=$1; M=$2; TP=$3; PART=${4:-0/1}; tag=${PART/\//of}
nvidia-smi -L; echo "[$(date +%T)] $n $M tp=$TP part=$PART"; md5sum src/empty_trap/pilot_vllm.py
COMMON="--model $M --tp $TP --task bornq --n 600 --audit-seed 3 --min-digits 4 --fmts ref+meta --plants all+first+late+pm1+other+own_late --failed-only"
if [ "$PART" = 0/1 ] || [ "${PART%%/*}" = 0 ]; then
  $E/bin/python -m empty_trap.pilot_vllm $COMMON --mode direct --max-len 4096 --out $R/runs/rb/${n}_born_direct.jsonl \
      || echo "FAILED $n direct"
  echo "[$(date +%T)] done direct"
fi
$E/bin/python -m empty_trap.pilot_vllm $COMMON --mode reason --reps 2 --max-tokens 8192 --max-len 10240 --keep-text 100000 \
    --chunk 2000 --part $PART --out $R/runs/rb/${n}_born_reason_p${tag}.jsonl || echo "FAILED $n reason $PART"
echo "[$(date +%T)] ALL_DONE"
