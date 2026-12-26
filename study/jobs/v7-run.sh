#!/bin/bash
# Protocol v7 on one 8-GPU node (usage: v7-run.sh [smoke]). Part M: GPU 0 Qwen3-4B, GPU 1 Granite. Part T: the screen on GPUs 2-7
# (two models x three lengths), then the reader's screen decision (analysis/v7_read.py screen), then the main run of each admitted
# model, one condition per job, on whichever GPU is free (GPUs 0 and 1 join after part M). Claims are folders, so no job runs twice.
# A failed job (logs/failed) is rerun once by hand, unchanged: remove its claim folder ($O/.claims/NAME), then run its command below
# with the same arguments. Do not rerun this whole script on a run folder: part M would start again over its files.
set -u
S=${1:-}
C=$HOME/code-v7; O=$HOME/v7runs; M=$HOME/models
if [ "$S" = smoke ]; then O=$HOME/v7smoke; fi
L=$O/logs; mkdir -p $O/.claims $L
export PATH=$HOME/envv/bin:$PATH PYTHONPATH=$C/src HF_HUB_OFFLINE=1
PY=$HOME/envv/bin/python
sha256sum -c --quiet - <<HASHES || { echo "CODE DIFFERS FROM THE LOCK" >> $L/failed; exit 1; }
ac3cdf4a0b289fefa287f5e57964c9b0442c3d92ad94b6c0c013bd177fdb2a53  $C/jobs/think_v7m.py
c2a6f48f6899cacd76efc3921a208e8f5d9a65942a9d9100a21745541a05f284  $C/jobs/think_v7t.py
d114655a19884f24d77ab3b5137d50ebc5fe90550becb6a387e0747b92143a4f  $C/jobs/think_screen.py
7b1f55898ebe8c1d00911fc59f21166ff9da3b68169893096a87503c4a355dd5  $C/jobs/think_pilot.py
8ab795e0602bde1ee206f602be82322ab3f1bef217955d54cbe16973fd1d09ce  $C/jobs/think_long2.py
e668c5e9b79e1ff295fea8920b4f8f54eb241ed03a64162d4746011d16ebf7d1  $C/analysis/v7_read.py
ca9eb43dab7bc0e4fdc587b669d586c778bb605bdb955393288fc524ff6d5d4d  $C/src/empty_trap/pilot_vllm.py
HASHES
if [ "$S" = smoke ]; then MN="--n 20 --seed 9"; SN="--n 10 --seed 9 --budget 1024"; DIG="4"; TN="--n 10 --seed 9 --budget 1024"
else MN="--n 1500 --seed 911"; SN="--n 200 --seed 701"; DIG="4 5 6"; TN="--n 1200 --seed 711"; fi
run() { local g=$1; shift; (cd $C/jobs && CUDA_VISIBLE_DEVICES=$g $PY "$@" < /dev/null); }

worker() {  # worker GPU: takes main-run jobs from $O/queue until none is left
  local g=$1
  while read -r name model style d cond; do
    mkdir $O/.claims/$name 2>/dev/null || continue
    run $g think_v7t.py --model $M/$model --name $model --style $style --digits $d $TN --conds $cond --out $O/T-$name.jsonl \
      > $L/T-$name.log 2>&1 && echo "T_DONE $name" >> $L/T-$name.log || echo "FAILED $name" >> $L/failed
  done < $O/queue
  echo "[$(date +%T)] WORKER_DONE $g" >> $L/workers
}

(run 0 think_v7m.py --model $M/Qwen3-4B --name q4 --style qwen --budgets 256+512+1024 $MN --out $O/M-q4.jsonl > $L/M-q4.log 2>&1 \
   && echo M_DONE q4 >> $L/M-q4.log || echo "FAILED M-q4" >> $L/failed; until [ -e $O/queue.ready ]; do sleep 30; done; worker 0) &
(run 1 think_v7m.py --model $M/granite-3.3-8b-instruct --name granite --style granite --budgets 256+512 $MN --out $O/M-granite.jsonl \
   > $L/M-granite.log 2>&1 && echo M_DONE granite >> $L/M-granite.log || echo "FAILED M-granite" >> $L/failed; until [ -e $O/queue.ready ]; do sleep 30; done; worker 1) &

g=2; PIDS=()
for ms in granite-3.3-8b-instruct:granite Qwen3-8B:qwen; do
  for d in $DIG; do
    m=${ms%%:*}; st=${ms##*:}
    (run $g think_v7t.py --model $M/$m --name $m --style $st --digits $d $SN --conds none+none2+right+other --out $O/S-$m-$d.jsonl \
       > $L/S-$m-$d.log 2>&1 || echo "FAILED S-$m-$d" >> $L/failed) &
    PIDS+=($!); g=$((g+1))
  done
done
wait "${PIDS[@]}"
if [ "$S" = smoke ]; then  # the smoke admits every screened model at 4 digits, to exercise the main run's format
  $PY -I $C/analysis/v7_read.py screen $O/v7_screen.json $O/S-*.jsonl > $O/v7_screen.txt 2>&1
  printf '%s\n' granite-3.3-8b-instruct:granite Qwen3-8B:qwen | while IFS=: read -r m st; do
    for c in none none2 right other all first late; do echo "$m-4-$c $m $st 4 $c"; done; done > $O/queue
else  # the decision only from all six screen files; else stop here and decide after the rerun
  if grep -q "^FAILED S-" $L/failed 2>/dev/null || [ "$(ls $O/S-*.jsonl 2>/dev/null | wc -l)" -ne 6 ]; then
    echo "[$(date +%T)] SCREEN_INCOMPLETE: no decision made" >> $L/workers; exit 1; fi
  $PY -I $C/analysis/v7_read.py screen $O/v7_screen.json $O/S-*.jsonl > $O/v7_screen.txt 2>&1 || {
    echo "[$(date +%T)] SCREEN_READ_FAILED: no decision made" >> $L/workers; exit 1; }
  $PY -I -c "
import json; d = json.load(open('$O/v7_screen.json'))
for m, x in d.items():
    if x['digits']:
        for c in ('none', 'none2', 'right', 'other', 'all', 'first', 'late'): print(f\"{m}-{x['digits']}-{c} {m} {x['style']} {x['digits']} {c}\")
" > $O/queue || { echo "[$(date +%T)] QUEUE_FAILED" >> $L/workers; exit 1; }
fi
touch $O/queue.ready
echo "[$(date +%T)] SCREEN_DONE $(wc -l < $O/queue) main jobs" >> $L/workers
for g in 2 3 4 5 6 7; do worker $g & done
wait
echo "[$(date +%T)] ALL_DONE" >> $L/workers
