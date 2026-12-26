#!/bin/bash
# Protocol v10 (locked): the reader of one part on Explorer, once every task of the part has its done line.
#   PART=screen sbatch v10-read.sbatch      part N's screen: prints the picks (before the lock)
#   PART=P sbatch v10-read.sbatch           part P      (likewise PART=N, PART=H)
#   SMOKE=1 PART=P sbatch v10-read.sbatch   a smoke's reader (--smoke: format only)
# The reader runs once per part; its output ($O/v10_PART.txt) is committed unchanged. An incomplete part (a task with no done line)
# is not read: the task is rerun once by hand (jobs/v10-explorer.sbatch), or left out after a second failure, and the part is then
# read by hand with the same command as below. CPU only. The screen's output ($O/v10_screen.txt, with the sha256 of code_print10.py
# that wrote its files) is committed as analysis/v10_screen.txt before the lock; the lock helper checks that hash.
#SBATCH --partition=short --nodes=1 --ntasks=1 --cpus-per-task=2 --mem=8G --time=02:00:00 --job-name=v10read
#SBATCH --output=/scratch/saharoy.d/empty-trap/v10/logs/%x_%j.log
set -uo pipefail
E=/scratch/saharoy.d/empty-trap/v10
C=$E/code
PY=/projects/MLIRLab/mistill/envs/opd/bin/python
if [ "${SMOKE:-}" = 1 ]; then O=$E/smoke; RM=--smoke; else O=$E/runs; RM=; fi
L=$O/logs
sha256sum -c --quiet - <<HASHES || { echo "CODE DIFFERS FROM THE LOCK"; exit 1; }
6634a428286bea181f9dcbf0e163ab0b17d0d7ac36ab1d53c6b4ef0bf6ae3d58  $C/analysis/v10_read.py
f76293e925d035c043860655654581e3a90a434f1a8ff2f9b7ac5db01056e4a4  $C/analysis/v9_read.py
0805de07b6910fdef3652ce060c15273d9fc9c8a5d758726545adfd76ed83a39  $C/analysis/v8_read.py
35474bbc54c020227b4141a060401149f53efa10fef590b668bb2f4eb96edcb8  $C/jobs/start_test10.py
5f397212a93956da457289ff2b80f782300107848c884e2ff56603d6b8a1bdd7  $C/jobs/code_print10.py
HASHES
case ${PART:?PART is screen, P, N or H} in
  screen) NAMES="NS-q8 NS-llama NS-falcon NS-granite NS-olmo NS-mistral"; CMD=screen_n ;;
  P) NAMES="P-q8 P-falcon P-granite"; CMD=part_p ;;
  N) NAMES="N-q8 N-llama N-falcon N-granite"; CMD=part_n ;;  # the screen's picks, written in at the lock (the lock helper checks)
  H) NAMES="H-q4 H-granite"; CMD=part_h ;;
  *) echo "unknown PART $PART"; exit 1 ;;
esac
FILES=
for n in $NAMES; do
  grep -qx "DONE $n" $L/$n.log 2>/dev/null || { echo "JOBS_INCOMPLETE ($n has no done line): not read"; exit 1; }
  FILES="$FILES $O/$n.jsonl"
done
[ -e $O/v10_$PART.txt ] && { echo "REFUSED: $O/v10_$PART.txt exists (the reader runs once)"; exit 1; }
cat $(for n in $NAMES; do echo $O/models-$n.sha256; done) > $O/models.sha256
$PY -I $C/analysis/v10_read.py $CMD $RM $FILES > $O/v10_$PART.txt 2>&1 && echo "READ $PART" || echo "READ_${PART}_FAILED"
