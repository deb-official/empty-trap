#!/bin/bash
# Protocol v2 (draft 6.6), section 14, item 4: the rehearsal's submission, on AICR's login node. It submits every job of
# the rehearsal through the judged job scripts, unchanged (jobs/v2.sh, jobs/v2-score.sh, jobs/v2-whole.sh, which read
# every setting from lock/v2-rehearsal.json through jobs/v2-common.sh), with afterok dependencies, in three phases:
#   1. the deciding cell (products, not told) of each model: draw 1 and draw 2 of each part; the float32 scorer on each
#      draw-1 part under the draw-1 frame (after that part's draw 1) and under the draw-2 frame (after both draws of
#      the part); the whole-number sample (after every draw-1-frame scorer job of the cell). 9.3's time-box waits for
#      this part, so it goes first, for all eight models;
#   2. the word problems, not told (gsmhard/not_told): both draws, and the scorer under both frames;
#   3. the three other instruction arms on products (told_not, released_not_told, told_may; 'ref'): both draws.
# Parts (I/K): Qwen3-32B's two not_told cells in two parts, every other cell in one, so that each float32 scorer job
# stays well inside its time limit. The scorer runs where the lock file's model entry says (_score_partition; Qwen3-32B:
# one B200 with 256 GB of host memory, as the pilots' mg-q32), elsewhere on one RTX card (v2-score.sh's own line).
# Time limits: estimates from the pilots' rates (reviews/checks/rehearsal-prep.md), none above 4 h, so that the devel
# partitions can take every job. A dependant whose dependency fails is cancelled (--kill-on-invalid-dep).
# A job is not submitted where its output exists (a job's first output is kept, section 13) or where a job of its name
# is queued (that job's id then stands in its dependants' afterok). Reruns (RERUN, section 13) are not submitted here.
# Usage (bash 4; NOTES the notes checkout, CODE the code checkout at the lock file's code_commit):
#   NOTES=<notes checkout> CODE=<code checkout> [DRY=1] [PHASES=123] bash $NOTES/local/icml2027/jobs/v2-rehearsal-submit.sh
# DRY=1 prints the sbatch lines and submits nothing (the job ids then read DRYn); its checks warn instead of stopping.
# PHASES picks the phases to submit (default 123; for example PHASES=1 now and PHASES=23 later).
set -euo pipefail
if [ "${BASH_VERSINFO[0]}" -lt 4 ]; then echo "v2-rehearsal-submit: bash 4 or later is needed" >&2; exit 3; fi
die() { echo "v2-rehearsal-submit: $*" >&2; exit 3; }
[ -n "${NOTES:-}" ] || die "NOTES (the notes checkout) is not set"
[ -n "${CODE:-}" ] || die "CODE (the code checkout at the lock file's code_commit) is not set"
[ -z "${RERUN:-}" ] || die "RERUN is set: this script submits first runs only (section 13)"
case "$NOTES$CODE" in *,*) die "NOTES and CODE may not hold a comma (sbatch --export)" ;; esac
DRY=${DRY:-}
PHASES=${PHASES:-123}
case "$PHASES" in *[!123]*|"") die "PHASES $PHASES: digits 1, 2 and 3 only" ;; esac
R=/scratch/saharoy_d_neu/empty-trap/icml      # as jobs/v2-common.sh
E=/work/neu/p2026_0105_neu/mistill/envs/opd   # as jobs/v2-common.sh
OUT=$R/runs/v2-rehearsal                       # jobs/v2-common.sh, lock kind 'rehearsal'
LOGS=$R/runs/v2                                # the job scripts' #SBATCH --output
N6=$NOTES/local/icml2027
LOCKREL=lock/v2-rehearsal.json
LF=$N6/$LOCKREL
[ -f "$LF" ] || die "no lock file $LF"
if [ -x "$E/bin/python" ]; then PYL=("$E/bin/python" -I -B); else PYL=(python3 -I -B); fi

lk() {  # a value of the lock file: lk KEY [KEY ...]; a dict prints its keys, a list its items, space-separated
  "${PYL[@]}" -c 'import json, sys
x = json.load(open(sys.argv[1], encoding="utf-8"))
for k in sys.argv[2:]:
    x = x.get(k, "") if isinstance(x, dict) else ""
print(" ".join(map(str, x)) if isinstance(x, (dict, list)) else x)' "$LF" "$@"
}

# ------------------------------------------------------------------------------------------------- checks
"${PYL[@]}" "$N6/jobs/v2_lock.py" check "$LF" || die "the lock file's form (jobs/v2_lock.py check)"
[ "$(lk lock)" = rehearsal ] || die "$LOCKREL: its lock is not 'rehearsal'"
warns=0
need() {  # need MESSAGE COMMAND...: a failed check stops the script, or, with DRY=1, is printed as a warning
  local msg=$1; shift
  if ! "$@"; then
    [ -n "$DRY" ] || die "$msg"
    echo "# warn: $msg"; warns=$((warns + 1))
  fi
}
notes_clean() { git -C "$NOTES" rev-parse HEAD >/dev/null 2>&1 &&
  [ -z "$(git -C "$NOTES" status --porcelain --untracked-files=no 2>/dev/null)" ]; }
lock_tracked() { git -C "$NOTES" cat-file -e "HEAD:local/icml2027/$LOCKREL" 2>/dev/null; }
code_at() { [ "$(git -C "$CODE" rev-parse HEAD 2>/dev/null)" = "$(lk code_commit)" ] &&
  [ -z "$(git -C "$CODE" status --porcelain --untracked-files=no 2>/dev/null)" ]; }
data_ok() { "${PYL[@]}" "$N6/jobs/v2_lock.py" verify "$LF" "$R/data" >/dev/null 2>&1; }
config_ok() { local h; h=$(sha256sum "$(lk models "$1" dir)/config.json" 2>/dev/null) || return 1
  [ "${h:0:64}" = "$(lk models "$1" config_sha256)" ]; }
need "the notes checkout $NOTES is not a clean checkout (tracked files changed)" notes_clean
need "$LOCKREL is not tracked at the notes checkout's HEAD" lock_tracked
need "the code checkout $CODE is not at $(lk code_commit), or has changes" code_at
need "a data file differs from the lock file's sha256 (jobs/v2_lock.py verify, below $R/data)" data_ok
read -r -a MODELS <<< "$(lk models)"
for m in "${MODELS[@]}"; do need "$m: its config.json is not the lock file's" config_ok "$m"; done
read -r -a BARMS <<< "$(lk arms bprod)"
read -r -a WARMS <<< "$(lk arms gsmhard)"
[ "${BARMS[0]:-}" = not_told ] || die "the products' arms do not start with not_told, the deciding arm"
OTHER=("${BARMS[@]:1}")
[ "${WARMS[*]:-}" = not_told ] || die "the word pool's arms are not not_told alone"
case " $(lk whole cells) " in *" bprod/not_told "*) ;; *) die "the lock file does not sample the deciding cell" ;; esac
FRAME2=$(lk score frame2)
if [ -z "$DRY" ]; then
  command -v sbatch >/dev/null || die "no sbatch here: run this on the login node"
  mkdir -p "$LOGS" "$OUT"   # SLURM does not make the log folder, and the job scripts' logs go there
elif [ ! -d "$LOGS" ]; then
  echo "# warn: $LOGS does not exist; a real submission makes it (the job scripts' logs go there)"; warns=$((warns + 1))
fi
HAVE_SQUEUE=$(command -v squeue || true)
ME=${USER:-$(id -un)}

# ------------------------------------------------------------------------------------- limits and parts
# runner: engine start and generation (24 tokens per reply); scorer: rows per job at the pilots' float32 rates;
# whole-number sample: engine start and 3,000 scored prompts (reviews/checks/rehearsal-prep.md, section 2)
declare -A T_RUN=([q32]=01:00:00)
declare -A T_SCORE=([q4]=01:00:00 [r1]=01:00:00 [smol]=00:45:00)
declare -A T_WHOLE=([q32]=01:00:00)
t_run() { echo "${T_RUN[$1]:-00:45:00}"; }
t_score() { echo "${T_SCORE[$1]:-03:00:00}"; }
t_whole() { echo "${T_WHOLE[$1]:-00:45:00}"; }
parts() { if [ "$1" = q32 ] && [ "$3" = not_told ]; then echo 2; else echo 1; fi; }

# ------------------------------------------------------------------------------------------------ submit
dry=0; nsub=0; nskip=0; nq=0
JOB=""   # submit's result: the job id, or '' where the output exists (its dependants then wait for nothing)
queued() {  # the id of a queued or running job of this name, if any
  [ -n "$HAVE_SQUEUE" ] || return 0
  local got
  got=$(squeue -h -u "$ME" -n "$1" -o %i 2>/dev/null) || got=""
  echo "${got%%$'\n'*}"
}
submit() {  # submit NAME OUTPUT DEPS SBATCH_ARGS... (DEPS: job ids joined by ':', or '')
  local name=$1 out=$2 deps=$3 id
  shift 3
  id=$(queued "$name")
  if [ -n "$id" ]; then echo "# queued already: $name ($id)"; JOB=$id; nq=$((nq + 1)); return 0; fi
  if [ -e "$out" ]; then echo "# not submitted, its output exists: $out"; JOB=""; nskip=$((nskip + 1)); return 0; fi
  local cmd=(sbatch --parsable "--export=ALL,NOTES=$NOTES,CODE=$CODE" -J "$name")
  [ -z "$deps" ] || cmd+=(-d "afterok:$deps" --kill-on-invalid-dep=yes)
  cmd+=("$@")
  if [ -n "$DRY" ]; then
    dry=$((dry + 1)); JOB=DRY$dry
    printf '%q ' "${cmd[@]}"; echo "  # -> $JOB"
  else
    id=$("${cmd[@]}") || die "sbatch refused $name"
    JOB=${id%%;*}
    echo "submitted $name $JOB"
  fi
  nsub=$((nsub + 1))
}
ids() { local IFS=: x xs=(); for x in "$@"; do [ -z "$x" ] || xs+=("$x"); done; echo "${xs[*]:-}"; }
csv() { local IFS=,; echo "$*"; }

OUTF=""; SOUT=""
runner() {  # runner MODEL TASK ARM DRAW I K: one runner job (v2.sh); its output in OUTF
  local m=$1 task=$2 arm=$3 draw=$4 i=$5 k=$6
  OUTF=$OUT/${m}_${task}_${arm}_d${draw}_p${i}of${k}.jsonl   # v2.sh's name
  submit "v2-$m-$task-$arm-d$draw-p$i" "$OUTF" "" --time="$(t_run "$m")" \
    "$N6/jobs/v2.sh" "$LOCKREL" "$m" "$task" "$arm" "$draw" "$i/$k"
}
scorer() {  # scorer MODEL TASK I DRAW1_FILE DRAW2_FILE|'' DEPS: one scorer job (v2-score.sh); its output in SOUT
  local m=$1 task=$2 i=$3 f1=$4 f2=$5 deps=$6 sp=()
  local name="v2m-$m-$task-p$i" out=${f1%.jsonl}_margin.jsonl   # v2-score.sh's name
  if [ -n "$f2" ]; then name=$name-f2; out=${f1%.jsonl}_margin2.jsonl; fi
  read -r -a sp <<< "$(lk models "$m" _score_partition)"
  submit "$name" "$out" "$deps" --time="$(t_score "$m")" ${sp[@]+"${sp[@]}"} \
    "$N6/jobs/v2-score.sh" "$LOCKREL" "$m" "$f1" ${f2:+"$f2"}
  SOUT=$out
}
cell() {  # cell MODEL TASK ARM SCORE WHOLE: both draws of each part; the scorer (SCORE=1); the sample (WHOLE=1)
  local m=$1 task=$2 arm=$3 score=$4 whole=$5 k i d1 d2 j1 j2
  local runs=() margins=() mjobs=()
  k=$(parts "$m" "$task" "$arm")
  for ((i = 0; i < k; i++)); do
    runner "$m" "$task" "$arm" 1 "$i" "$k"; d1=$OUTF; j1=$JOB
    runner "$m" "$task" "$arm" 2 "$i" "$k"; d2=$OUTF; j2=$JOB
    runs+=("$d1")
    if [ -n "$score" ]; then
      scorer "$m" "$task" "$i" "$d1" "" "$(ids "$j1")"; margins+=("$SOUT"); mjobs+=("$JOB")
      if [ "$FRAME2" = True ]; then scorer "$m" "$task" "$i" "$d1" "$d2" "$(ids "$j1" "$j2")"; fi
    fi
  done
  if [ -n "$whole" ]; then
    submit "v2w-$m" "$OUT/${m}_${task}_${arm}_whole.jsonl" "$(ids ${mjobs[@]+"${mjobs[@]}"})" \
      --time="$(t_whole "$m")" "$N6/jobs/v2-whole.sh" "$LOCKREL" "$m" "$task/$arm" "$(csv "${runs[@]}")" \
      "$(csv ${margins[@]+"${margins[@]}"})"
  fi
}

echo "# the rehearsal: $LF; outputs in $OUT, logs in $LOGS; phases $PHASES${DRY:+; DRY=1, nothing is submitted}"
if [[ $PHASES == *1* ]]; then
  echo "# 1. the deciding cell (bprod/not_told): both draws, the scorer under both frames, the whole-number sample"
  for m in "${MODELS[@]}"; do cell "$m" bprod not_told 1 1; done
fi
if [[ $PHASES == *2* ]]; then
  echo "# 2. the word problems (gsmhard/not_told): both draws, the scorer under both frames"
  for m in "${MODELS[@]}"; do cell "$m" gsmhard not_told 1 ""; done
fi
if [[ $PHASES == *3* ]]; then
  echo "# 3. the other instruction arms on products (${OTHER[*]}; 'ref'): both draws"
  for m in "${MODELS[@]}"; do for arm in "${OTHER[@]}"; do cell "$m" bprod "$arm" "" ""; done; done
fi
if [ -n "$DRY" ]; then what="printed (DRY=1: none submitted)"; else what=submitted; fi
echo "# jobs $what: $nsub; not submitted because the output exists: $nskip; queued already: $nq; warnings: $warns"
