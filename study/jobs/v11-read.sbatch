#!/bin/bash
# NOT USED: the author moved v11 to Lambda (2026-12-21); see jobs/v11-run.sh. Kept as written.
# Protocol v11 (DRAFT, not locked): the reader of one part on Explorer, once every task of the part has its done line.
#   PART=screen_f sbatch v11-read.sbatch    part F's screen: prints the picks (before the lock; likewise screen_g, screen_e)
#   PART=F sbatch v11-read.sbatch           part F, judged (likewise PART=G, PART=E, PART=M)
#   SMOKE=1 PART=F sbatch v11-read.sbatch   a smoke's reader (--smoke: format only)
# The reader runs once per part; its output ($O/v11_PART.txt) is committed unchanged. An incomplete part (a task with no done line)
# is not read: the task is rerun once by hand (jobs/v11-explorer.sbatch), or left out after a second failure, and the part is then
# read by hand with the same command as below. A screen's task that was not run (part F's Qwen3-4B and Qwen3-1.7B tasks, run only
# if the model before them is admitted at no length) is skipped; any other missing screen task refuses. CPU only. The screens'
# outputs are committed as analysis/v11_screen_f.txt, v11_screen_g.txt and v11_screen_e.txt before the lock; the lock helper checks
# them. Part M's calibration needs no reader: its files are committed before the lock and checked by the lock helper.
#SBATCH --partition=short --nodes=1 --ntasks=1 --cpus-per-task=2 --mem=8G --time=02:00:00 --job-name=v11read
#SBATCH --output=/scratch/saharoy.d/empty-trap/v11/logs/%x_%j.log
set -uo pipefail
E=/scratch/saharoy.d/empty-trap/v11
C=$E/${CODE_DIR:-code}  # before the lock: CODE_DIR=code-draft (the same files, hashed below)
PY=/projects/MLIRLab/mistill/envs/opd/bin/python
if [ "${SMOKE:-}" = 1 ]; then O=$E/smoke; RM=--smoke; else O=$E/runs; RM=; fi
L=$O/logs
sha256sum -c --quiet - <<HASHES || { echo "CODE DIFFERS FROM THE LOCK"; exit 1; }
73040ca0a514c84becccba8e0ef5260c7f55d52505321a82dc4d9a1c84dd815e  $C/analysis/v11_read.py
6634a428286bea181f9dcbf0e163ab0b17d0d7ac36ab1d53c6b4ef0bf6ae3d58  $C/analysis/v10_read.py
f76293e925d035c043860655654581e3a90a434f1a8ff2f9b7ac5db01056e4a4  $C/analysis/v9_read.py
0805de07b6910fdef3652ce060c15273d9fc9c8a5d758726545adfd76ed83a39  $C/analysis/v8_read.py
46edec5824a1097c591e3a2c8ec96e0adea8b5010bc57d991be214f9ad6489d8  $C/jobs/think_v11.py
8ab795e0602bde1ee206f602be82322ab3f1bef217955d54cbe16973fd1d09ce  $C/jobs/think_long2.py
a882707acb797c7781b664b168f75421ba63105285d1b89bf00e25fb20ab2f5a  $C/jobs/popqa11.py
HASHES
OPT=  # tasks a screen may leave unrun
case ${PART:?PART is screen_f, screen_g, screen_e, F, G, E or M} in
  screen_f) NAMES="FS-granite-4 FS-granite-5 FS-granite-6 FS-q8-6 FS-q8-7 FS-q8-8 FS-q4-6 FS-q4-7 FS-q4-8 FS-q17-6 FS-q17-7 FS-q17-8"
            OPT="FS-q4-6 FS-q4-7 FS-q4-8 FS-q17-6 FS-q17-7 FS-q17-8"; CMD=screen_f ;;
  screen_g) NAMES="GS-granite GS-q17 GS-gptoss GS-smol"; CMD=screen_g ;;
  screen_e) NAMES="ES-q8 ES-llama ES-falcon ES-granite ES-olmo ES-mistral"; CMD=screen_e ;;
  F) NAMES="F-granite-a F-granite-b F-qwen-a F-qwen-b F-qwen-c"; CMD=part_f ;;  # a family the screen admits at no length is
     # taken out of this list at the lock (the lock helper checks it against the screen's picks)
  G) NAMES="G-1a G-1b G-2a G-2b"; CMD=part_g ;;
  E) NAMES="E-1 E-2 E-3 E-4"; CMD=part_e ;;  # as many as the screen picks (three or four), written in at the lock
  M) NAMES="M-cal-q8 M-route-q8 M-patch-q8 M-attn-q8 M-cal-falcon M-route-falcon M-patch-falcon"; CMD=part_m ;;
  *) echo "unknown PART $PART"; exit 1 ;;
esac
FILES=
for n in $NAMES; do
  if ! grep -qx "DONE $n" $L/$n.log 2>/dev/null; then
    case " $OPT " in *" $n "*) [ -e $O/.claims/$n ] || continue ;; esac
    echo "JOBS_INCOMPLETE ($n has no done line): not read"; exit 1
  fi
  FILES="$FILES $O/$n.jsonl"
done
[ -e $O/v11_$PART.txt ] && { echo "REFUSED: $O/v11_$PART.txt exists (the reader runs once)"; exit 1; }
$PY -I $C/analysis/v11_read.py $CMD $RM $FILES > $O/v11_$PART.txt 2>&1 && echo "READ $PART" || echo "READ_${PART}_FAILED"
