#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=02:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/symtest/%x_%j.log
# The symbol test (protocol-sym): one model, its admitted cells, from lock/sym-models.json. After protocol v2's judged runs.
#   NOTES=<checkout of the lock commit> LOCK_COMMIT=<its published hash> sbatch -J sym-phi4 $NOTES/local/icml2027/jobs/sym-run.sh phi4
set -uo pipefail
die() { echo "$*"; exit 3; }
R=/scratch/saharoy_d_neu/empty-trap/icml; E=/work/neu/p2026_0105_neu/mistill/envs/opd; N=$NOTES/local/icml2027; m=$1
[ "$(git -C "$NOTES" rev-parse HEAD)" = "${LOCK_COMMIT:-}" ] || die "the notes checkout is not at the lock commit"
[ -z "$(git -C "$NOTES" status --porcelain --untracked-files=no)" ] || die "the notes checkout has changes"
cfg() { $E/bin/python -I -c "import json,sys; x=json.load(open('$N/lock/sym-models.json')); print(x['code_commit'] if sys.argv[1]=='code' else x['models']['$m'][sys.argv[1]])" "$1"; }
cd $R/code-reh || exit 3
[ "$(git rev-parse HEAD)" = "$(cfg code)" ] && [ -z "$(git status --porcelain --untracked-files=no)" ] || die "the code checkout is not the lock file's"
$E/bin/python -I - "$N/lock/sym-models.json" "$m" <<'Y' || die "the model's files or the engine are not the lock file's"
import hashlib, importlib.metadata as im, json, os, sys
x = json.load(open(sys.argv[1])); s = x["models"][sys.argv[2]]
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""): h.update(b)
    return h.hexdigest()
bad = [f for f, want in s["sha256"].items() if sha(os.path.join(s["dir"], f)) != want]
bad += [k for k, v in x["versions"].items() if im.version(k) != v]
print("checked", len(s["sha256"]), "files; differs:", bad); sys.exit(bool(bad))
Y
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0 EMPTY_TRAP_MAX_BATCHED=$(cfg max_num_batched)
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
nvidia-smi -L; echo "[$(date +%T)] $m $(cfg dir) $(cfg tasks)"
$E/bin/python $N/jobs/sym_run.py --model "$(cfg dir)" --name "$m" --tasks "$(cfg tasks)" --n 2000 --seed 302 --lock "$LOCK_COMMIT" \
  --out $R/runs/symtest/$m${RERUN:+_rerun$RERUN}.jsonl || echo "FAILED $m"
md5sum $R/runs/symtest/$m*.jsonl; echo "[$(date +%T)] ALL_DONE"
