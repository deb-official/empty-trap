#!/bin/bash
# Protocol v2, item 9b, the extra control problems (lock/v2-paths-lock.json): per model, the screen's job on the 600
# spent products, then the scorer under the draw-1 and the draw-2 frame. Run on AICR's login node:
#   NOTES=<notes checkout> CODE=<code checkout at 45e1ef2> [DRY=1] bash $NOTES/local/icml2027/jobs/v2-paths-submit.sh
set -euo pipefail
: "${NOTES:?}" "${CODE:?}"
export NOTES CODE
R=/scratch/saharoy_d_neu/empty-trap/icml J=$NOTES/local/icml2027/jobs LF=lock/v2-paths-lock.json
OUT=$R/runs/v2screen-paths LOG=$R/runs/v2-paths-submit.log
( . "$J/v2-common.sh" $LF screen afm-4.5b ) && ( . "$J/v2-common.sh" $LF screen marin-8b )
[ -z "$(ls "$OUT" 2>/dev/null)" ] || { echo "$OUT has files: nothing submitted"; exit 3; }
[ -z "${DRY:-}" ] || { echo "dry run: checks pass, 6 jobs would be submitted"; exit 0; }
for n in afm-4.5b marin-8b; do
  a=$(sbatch --parsable -J "v2p-$n" "$J/v2-screen.sh" $LF "$n")
  d1=$OUT/${n}_bprod_d1.jsonl d2=$OUT/${n}_bprod_d2.jsonl
  b=$(sbatch --parsable -J "v2pm-$n" --dependency=afterok:"$a" --kill-on-invalid-dep=yes "$J/v2-score.sh" $LF "$n" "$d1")
  c=$(sbatch --parsable -J "v2pm-$n-f2" --dependency=afterok:"$a" --kill-on-invalid-dep=yes "$J/v2-score.sh" $LF "$n" "$d1" "$d2")
  echo "$n run $a score $b score-f2 $c" | tee -a "$LOG"
done
