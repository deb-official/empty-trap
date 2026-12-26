#!/bin/bash
#SBATCH --account=p2026_0105_neu --partition=rtx-devel,rtx-batch --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --gres=gpu:rtx_pro_6000:1 --time=04:00:00
#SBATCH --output=/scratch/saharoy_d_neu/empty-trap/icml/runs/v2/%x_%j.log
# Protocol v2 (draft 6.6), the second engine's scores, judged or the rehearsal's: the float32 scorer on one draw-1
# file (pilot_margin --v2; each shown number scored under its presentation's draw-1 frame prompt), or, with the same
# run's draw-2 file, the same numbers under the draw-2 frame (--v2-frame2; S7's noise, 9.3). The presentations and
# plants scored, and whether the draw-2 frame is scored, come from the lock file alone (jobs/v2-common.sh), as do the
# model folder and the scorer's library versions. The draw-1 file's configuration row must carry this job's lock and
# model. It never writes over an output.
# A model too large for one RTX card in float32 runs where the lock file's model entry says (_score_partition):
#   sbatch -p <that partition> --gres=<its cards> ... v2-score.sh ...
# Usage: NOTES=<notes checkout> CODE=<code checkout> sbatch -J v2m-NAME-TASK-pI v2-score.sh LOCKFILE NAME DRAW1_FILE [DRAW2_FILE]
set -uo pipefail
[ $# -eq 3 ] || [ $# -eq 4 ] || { echo "usage: v2-score.sh LOCKFILE NAME DRAW1_FILE [DRAW2_FILE]"; exit 3; }
lockfile=$1; n=$2; f=$3; f2=${4:-}
. "$NOTES/local/icml2027/jobs/v2-common.sh" "$lockfile" score "$n"
[ -z "$f2" ] || [ -n "$SCORE_FRAME2" ] || die "the lock file does not score the draw-2 frame"
for lib in torch transformers; do
  want=$($PY "$N6/jobs/v2_lock.py" scorer-version "$LF" "$lib" 2>/dev/null || true)
  got=$($PY -c "import importlib.metadata as m; print(m.version('$lib'))")
  [ -n "$want" ] && [ "$got" = "$want" ] || die "$lib $got is not the lock file's scorer version"
done
head -1 "$f" | $PY -c "import json, sys; c = json.load(sys.stdin)['config']; sys.exit(0 if (c['lock'], c['model'], c['draw']) == (sys.argv[1], sys.argv[2], '1') else 1)" "$LOCK" "$MODEL_DIR" \
  || die "$f is not a draw-1 file of this model under this lock"
out=${f%.jsonl}_margin${f2:+2}${RERUN:+_rerun$RERUN}.jsonl
[ -e "$out" ] && { echo "$out exists: a job's first output is kept (section 13)"; exit 3; }
args=(--model "$MODEL_DIR" --v2 "$f" --v2-fmts "$SCORE_FMTS" --v2-conds "$SCORE_CONDS" --out "$out")
[ -n "$f2" ] && args+=(--v2-frame2 "$f2")
nvidia-smi -L; echo "[$(date +%T)] $n $MODEL_DIR $f ${f2:+(draw-2 frame: $f2)}"
md5sum src/empty_trap/pilot_margin.py src/empty_trap/v2_runner.py "$f" ${f2:+"$f2"}
$E/bin/python -m empty_trap.pilot_margin "${args[@]}" || echo "FAILED $n score $f"
md5sum "$out"; echo "rows $(wc -l < "$out")"
echo "[$(date +%T)] ALL_DONE"
