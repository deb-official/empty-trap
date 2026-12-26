#!/bin/bash
# Protocol v8 (DRAFT, not locked) on one 8-GPU node (usage: v8-run.sh [smoke]). Part S (jobs/think_v8s.py): GPU 0 Qwen3-4B at
# 256+512+1024 (n 1500), GPUs 1 and 2 Granite 3.3 8B at 256+512 (n 3000, --tp 2: tensor-parallel, speed only). Part L
# (jobs/start_test8.py): GPU 3 Qwen3-8B, GPU 4 Granite 3.3 8B Instruct. GPUs 5-7 are not used. Before any job, the sha256 of each
# model's config.json and weight index (model.safetensors.index.json, or the single model.safetensors) is written to
# $O/models.sha256 (and the run log); the reader prints that file. Every job writes its done line to its log; the reader
# (analysis/v8_read.py, strict mode) runs once, after all four have, into $O/v8_S.txt and $O/v8_L.txt. Claims are folders, so no
# job runs twice. A failed job (logs/failed) is rerun once by hand, unchanged: remove its claim folder ($O/.claims/NAME), run its
# command below with the same arguments, then the reader by hand as at the end of this script. Do not rerun this whole script on a
# run folder. Smoke (before the lock, not read for any verdict): part S n 20, seed 9, budget 1024; part L n 20, seed 9.
# The hashes below are filled from the local files by jobs/v8_fill_hashes.sh at the lock (a smoke before the lock needs them filled
# too: run the helper on the draft files first).
set -u
S=${1:-}
C=$HOME/code-v8; O=$HOME/v8runs; M=$HOME/models
if [ "$S" = smoke ]; then O=$HOME/v8smoke; fi
L=$O/logs; mkdir -p $O/.claims $L
export PATH=$HOME/envv/bin:$PATH PYTHONPATH=$C/src HF_HUB_OFFLINE=1
PY=$HOME/envv/bin/python
sha256sum -c --quiet - <<HASHES || { echo "CODE DIFFERS FROM THE LOCK" >> $L/failed; exit 1; }
2fa945392313eccc9d87eb4af0f313e586b2cdc447691f362ab51970831fd2fc  $C/jobs/think_v8s.py
ac3cdf4a0b289fefa287f5e57964c9b0442c3d92ad94b6c0c013bd177fdb2a53  $C/jobs/think_v7m.py
d114655a19884f24d77ab3b5137d50ebc5fe90550becb6a387e0747b92143a4f  $C/jobs/think_screen.py
7b1f55898ebe8c1d00911fc59f21166ff9da3b68169893096a87503c4a355dd5  $C/jobs/think_pilot.py
2b3ea200a055a512ec2e7e2eee3d08aa99cde0d5c37277edfe1ceb362f727900  $C/jobs/start_test8.py
efb061eab0e498f95e9f638746a4599632ced00b638e06d2395c55dd82690a93  $C/jobs/order_pilot.py
0805de07b6910fdef3652ce060c15273d9fc9c8a5d758726545adfd76ed83a39  $C/analysis/v8_read.py
ca9eb43dab7bc0e4fdc587b669d586c778bb605bdb955393288fc524ff6d5d4d  $C/src/empty_trap/pilot_vllm.py
HASHES
if [ "$S" = smoke ]; then SQ="--n 20 --seed 9"; SG="--n 20 --seed 9"; BQ=1024; BG=1024; LN="--n 20 --seed 9"; RM="--smoke"
else SQ="--n 1500 --seed 921"; SG="--n 3000 --seed 921"; BQ=256+512+1024; BG=256+512; LN="--n 2000 --seed 811"; RM=""; fi
run() { local g=$1; shift; (cd $C/jobs && CUDA_VISIBLE_DEVICES=$g $PY "$@" < /dev/null); }

job() {  # job NAME GPU ARGS...: claims NAME, runs ARGS on GPU, writes "DONE NAME" to its log or "FAILED NAME" to logs/failed
  local name=$1 g=$2; shift 2
  mkdir $O/.claims/$name 2>/dev/null || { echo "CLAIMED $name (not run again)" >> $L/workers; return; }
  run $g "$@" > $L/$name.log 2>&1 && echo "DONE $name" >> $L/$name.log || echo "FAILED $name" >> $L/failed
}

echo "[$(date +%T)] START ${S:-judged}" >> $L/workers
# the model files' sha256, before any job (the revisions are those of protocols v6 and v7)
for m in Qwen3-4B granite-3.3-8b-instruct Qwen3-8B; do
  for f in config.json model.safetensors.index.json; do
    if [ -f $M/$m/$f ]; then (cd $M && sha256sum $m/$f); elif [ $f = config.json ]; then echo "MISSING $m/$f"; fi
  done
  [ -f $M/$m/model.safetensors.index.json ] || { [ -f $M/$m/model.safetensors ] && (cd $M && sha256sum $m/model.safetensors) || echo "MISSING $m weights"; }
done > $O/models.sha256
cat $O/models.sha256 >> $L/workers
grep -q MISSING $O/models.sha256 && { echo "MODEL FILES MISSING (see $O/models.sha256)" >> $L/failed; exit 1; }
job S-q4 0 think_v8s.py --model $M/Qwen3-4B --name q4 --style qwen --budgets $BQ $SQ --out $O/S-q4.jsonl &
job S-granite 1,2 think_v8s.py --model $M/granite-3.3-8b-instruct --name granite --style granite --budgets $BG $SG --tp 2 --out $O/S-granite.jsonl &
job L-q8 3 start_test8.py --model $M/Qwen3-8B --name q8 $LN --out $O/L-q8.jsonl &
job L-granite 4 start_test8.py --model $M/granite-3.3-8b-instruct --name granite $LN --out $O/L-granite.jsonl &
wait

for name in S-q4 S-granite L-q8 L-granite; do
  if ! grep -qx "DONE $name" $L/$name.log 2>/dev/null; then
    echo "[$(date +%T)] JOBS_INCOMPLETE ($name has no done line): not read" >> $L/workers; exit 1; fi
done
$PY -I $C/analysis/v8_read.py part_s $RM $O/S-q4.jsonl $O/S-granite.jsonl > $O/v8_S.txt 2>&1 || echo "READ_S_FAILED" >> $L/failed
$PY -I $C/analysis/v8_read.py part_l $RM $O/L-q8.jsonl $O/L-granite.jsonl > $O/v8_L.txt 2>&1 || echo "READ_L_FAILED" >> $L/failed
echo "[$(date +%T)] ALL_DONE" >> $L/workers
