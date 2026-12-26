#!/bin/bash
# Protocol v9 (locked) on one 8-GPU node (usage: v9-run.sh [smoke]). Part G (jobs/start_test9.py): GPU 0 Qwen3-8B, GPU 1
# Granite 3.3 8B Instruct; part G's heads (jobs/gate_heads9.py): GPU 3 Qwen3-8B with the release's induction and random head sets
# ($C/release-induction/Qwen3-8B/knockout.jsonl.gz, the release v0.1.0's results/induction/Qwen3-8B/knockout.jsonl.gz). Part L3
# (protocol v8's jobs/start_test8.py, unchanged): GPU 2 Falcon3-7B-Instruct. GPUs 4-7 are not used. Before any job, the sha256 of
# each model's config.json, weight index (model.safetensors.index.json, or the single model.safetensors), tokenizer_config.json,
# tokenizer.json, chat_template.jinja (if present) and generation_config.json is written to $O/models.sha256 (and the run log); the
# reader prints that file. Every job writes its done line to its log; the reader
# (analysis/v9_read.py, strict mode) runs once, after all four have, into $O/v9_G.txt and $O/v9_L3.txt. Claims are folders, so no
# job runs twice. A failed job (logs/failed) is rerun once by hand, unchanged: remove its claim folder ($O/.claims/NAME), run its
# command below with the same arguments, then the reader by hand as at the end of this script. Do not rerun this whole script on a
# run folder. An incomplete job (no done line) stops this script before any read; part G or part L3 is then read by hand with the
# reader's per-part command (analysis/v9_read.py part_g ... --heads ..., or part_l3 ...), as at the end of this script, once the job
# has been rerun (or left out after a second failure). Smoke (before the lock, not read for any verdict): every job n 20, seed 9; the
# reader with --smoke.
# The node's code tree ~/code-v9: src/ as ~/code-v7 (090286d's archive, whose src/empty_trap/induction.py is the release v0.1.0's),
# src/empty_trap/pilot_vllm.py = lock/v3-node/pilot_vllm.py (the package modules that it and induction.py import, __init__.py,
# audit.py, lm.py, models.py, problems.py, are 090286d's: lock/v9-node/<module>.py), jobs/ and analysis/ as listed, release-induction/Qwen3-8B/knockout.jsonl.gz
# = lock/v9-node/Qwen3-8B-knockout.jsonl.gz. The hashes below are filled from the local files by jobs/v9_fill_hashes.sh at the lock
# (a smoke before the lock needs them filled too: run the helper on the draft files first).
set -u
S=${1:-}
C=$HOME/code-v9; O=$HOME/v9runs; M=$HOME/models
if [ "$S" = smoke ]; then O=$HOME/v9smoke; fi
L=$O/logs; mkdir -p $O/.claims $L
export PATH=$HOME/envv/bin:$PATH PYTHONPATH=$C/src HF_HUB_OFFLINE=1
PY=$HOME/envv/bin/python
sha256sum -c --quiet - <<HASHES || { echo "CODE DIFFERS FROM THE LOCK" >> $L/failed; exit 1; }
1fea4e7072c18342f9397d52a19fd3b6ab6ccbf6574193a36f21c813bb673a45  $C/jobs/start_test9.py
c6f1c06b11318030dec0e74a8cf5b9328dd64c9291c2887f774739facf3e25f0  $C/jobs/gate_heads9.py
2b3ea200a055a512ec2e7e2eee3d08aa99cde0d5c37277edfe1ceb362f727900  $C/jobs/start_test8.py
efb061eab0e498f95e9f638746a4599632ced00b638e06d2395c55dd82690a93  $C/jobs/order_pilot.py
f76293e925d035c043860655654581e3a90a434f1a8ff2f9b7ac5db01056e4a4  $C/analysis/v9_read.py
0805de07b6910fdef3652ce060c15273d9fc9c8a5d758726545adfd76ed83a39  $C/analysis/v8_read.py
ca9eb43dab7bc0e4fdc587b669d586c778bb605bdb955393288fc524ff6d5d4d  $C/src/empty_trap/pilot_vllm.py
65f855fafa8944eb182a83c8d8c97629cc5d4d5ab91dc495da2ca45e7457ec7b  $C/src/empty_trap/induction.py
3f914829e5673e6fbae42d70b04ec9f6a286e08d1ea98877778fb929849cfac6  $C/src/empty_trap/__init__.py
265b448b1fda51f263a2178c0ae35ff82fe9f5e376a31b660fe93921376967d2  $C/src/empty_trap/audit.py
319a9e199a9ddf30fdcc22eb4e9105455887a1f5173a3cd55a04a6ca37b09172  $C/src/empty_trap/lm.py
4975ce46a2f0646323e18326cc43c6f739f8bdf76b6320c3b9c8e01ec9ac3e02  $C/src/empty_trap/models.py
546dbfdaa463ec57b99377419f44e8a51db0a256134aaec73c064996d626f752  $C/src/empty_trap/problems.py
600086f270209a2abaef3a7580676024ec652f94343a5ba6cba3335e2d85d145  $C/release-induction/Qwen3-8B/knockout.jsonl.gz
HASHES
if [ "$S" = smoke ]; then GN="--n 20 --seed 9"; LN="--n 20 --seed 9"; RM="--smoke"
else GN="--n 2000 --seed 812"; LN="--n 2000 --seed 811"; RM=""; fi
run() { local g=$1; shift; (cd $C/jobs && CUDA_VISIBLE_DEVICES=$g $PY "$@" < /dev/null); }

job() {  # job NAME GPU ARGS...: claims NAME, runs ARGS on GPU, writes "DONE NAME" to its log or "FAILED NAME" to logs/failed
  local name=$1 g=$2; shift 2
  mkdir $O/.claims/$name 2>/dev/null || { echo "CLAIMED $name (not run again)" >> $L/workers; return; }
  run $g "$@" > $L/$name.log 2>&1 && echo "DONE $name" >> $L/$name.log || echo "FAILED $name" >> $L/failed
}

echo "[$(date +%T)] START ${S:-judged}" >> $L/workers
# the model files' sha256, before any job (revisions: Qwen3-8B b968826, Granite 51dd4bc, Falcon3-7B-Instruct 1e57a0e)
for m in Qwen3-8B granite-3.3-8b-instruct Falcon3-7B-Instruct; do
  for f in config.json model.safetensors.index.json tokenizer_config.json tokenizer.json chat_template.jinja generation_config.json; do
    if [ -f $M/$m/$f ]; then (cd $M && sha256sum $m/$f)
    else case $f in config.json|tokenizer_config.json|tokenizer.json|generation_config.json) echo "MISSING $m/$f" ;; esac; fi
  done
  [ -f $M/$m/model.safetensors.index.json ] || { [ -f $M/$m/model.safetensors ] && (cd $M && sha256sum $m/model.safetensors) || echo "MISSING $m weights"; }
done > $O/models.sha256
cat $O/models.sha256 >> $L/workers
grep -q MISSING $O/models.sha256 && { echo "MODEL FILES MISSING (see $O/models.sha256)" >> $L/failed; exit 1; }
job G-q8 0 start_test9.py --model $M/Qwen3-8B --name q8 $GN --out $O/G-q8.jsonl &
job G-granite 1 start_test9.py --model $M/granite-3.3-8b-instruct --name granite $GN --out $O/G-granite.jsonl &
job L3-falcon 2 start_test8.py --model $M/Falcon3-7B-Instruct --name Falcon3-7B-Instruct $LN --out $O/L3-falcon.jsonl &
job H-q8 3 gate_heads9.py --model $M/Qwen3-8B --name Qwen3-8B --knockout $C/release-induction/Qwen3-8B/knockout.jsonl.gz $GN --out $O/H-q8.jsonl &
wait

for name in G-q8 G-granite L3-falcon H-q8; do
  if ! grep -qx "DONE $name" $L/$name.log 2>/dev/null; then
    echo "[$(date +%T)] JOBS_INCOMPLETE ($name has no done line): not read" >> $L/workers; exit 1; fi
done
$PY -I $C/analysis/v9_read.py part_g $RM $O/G-q8.jsonl $O/G-granite.jsonl --heads $O/H-q8.jsonl > $O/v9_G.txt 2>&1 || echo "READ_G_FAILED" >> $L/failed
$PY -I $C/analysis/v9_read.py part_l3 $RM $O/L3-falcon.jsonl > $O/v9_L3.txt 2>&1 || echo "READ_L3_FAILED" >> $L/failed
echo "[$(date +%T)] ALL_DONE" >> $L/workers
