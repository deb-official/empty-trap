#!/bin/bash
# Protocol v10 (locked) on Explorer: one job per array task, one A100 each (never a bare gpu:1: it can land on a 16 GB card).
#   sbatch --array=3-8 v10-explorer.sbatch             part N's screen (before the lock; no plant shown; not read for any verdict)
#   sbatch --array=0-2 v10-explorer.sbatch             part P (judged; after the lock and its gist line)
#   sbatch --array=9-12 v10-explorer.sbatch            part N (judged; tasks 9-12 are the screen's picks, written in at the lock)
#   sbatch --array=13-14 v10-explorer.sbatch           part H (judged; only if time allows; Qwen3-4B and Granite as v8's part S)
#   SMOKE=1 sbatch --array=0-14 v10-explorer.sbatch    smoke (n 20, seed 9; part H at 256 tokens only; format only, never judged)
# Explorer's limit is 4 running and 8 submitted gpu jobs per user (array tasks count): submit a part at a time. Each task claims its
# name ($O/.claims/NAME); a claimed name is never run again. A failed task (FAILED in its log) is rerun once by hand, unchanged:
# remove its claim folder and its output, then resubmit that array index. Before its job, each task writes to $O/models-NAME.sha256
# the sha256 of every file of its model it can load: config.json, generation_config.json, the weight index and every weight shard
# (*.safetensors), and the tokenizer files (tokenizer_config.json, tokenizer.json, tokenizer.model, special_tokens_map.json,
# vocab.json, merges.txt, added_tokens.json) and chat_template.jinja where present; and the versions of python, vllm, torch and
# transformers. For the files protocols v8 and v9 hashed (analysis/v9_G.txt and v9_L3.txt for Qwen3-8B, Falcon3-7B-Instruct and
# granite-3.3-8b-instruct; analysis/v8_S.txt for Qwen3-4B), the task refuses on any difference (REFS below); the other models'
# hashes are recorded. The reader runs once per part, after every task of the part has its done line (jobs/v10-read.sbatch).
# Code tree $E/code: jobs/ and analysis/ as listed below, src/empty_trap/pilot_vllm.py = lock/v3-node/pilot_vllm.py, and the package
# modules it imports (__init__.py, audit.py, lm.py, models.py, problems.py) = lock/v9-node/<module>.py (090286d's, as protocol v9's
# node). Models: $EMPTY_TRAP_MODELS/<name> at the release's pinned revisions (Qwen3-4B at 1cfa9a7, as protocols v3, v7 and v8;
# granite-3.3-8b-instruct at 51dd4bc, the revision protocols v6 to v9 ran, copied to Explorer's empty-trap-models). The hashes below are filled from the local files by jobs/v10_fill_hashes.sh at the lock (a smoke before the lock
# needs them filled too: run the helper on the draft files first).
#SBATCH --partition=gpu --gres=gpu:a100:1 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --time=08:00:00 --job-name=v10
#SBATCH --output=/scratch/saharoy.d/empty-trap/v10/logs/%x_%A_%a.log
set -uo pipefail
E=/scratch/saharoy.d/empty-trap/v10
C=$E/code
PY=/projects/MLIRLab/mistill/envs/opd/bin/python
export PYTHONPATH=$C/src HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false VLLM_LOGGING_LEVEL=WARNING
export EMPTY_TRAP_MODELS=/scratch/saharoy.d/empty-trap-models PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN EMPTY_TRAP_MAX_BATCHED=16384
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
if [ "${SMOKE:-}" = 1 ]; then O=$E/smoke; else O=$E/runs; fi
L=$O/logs; mkdir -p $O/.claims $L
sha256sum -c --quiet - <<HASHES || { echo "CODE DIFFERS FROM THE LOCK"; exit 1; }
35474bbc54c020227b4141a060401149f53efa10fef590b668bb2f4eb96edcb8  $C/jobs/start_test10.py
5f397212a93956da457289ff2b80f782300107848c884e2ff56603d6b8a1bdd7  $C/jobs/code_print10.py
f5203a928e8fddbeb9c0ed585f95ff912bf86bbde3875c7b71a78f8559621949  $C/jobs/think_v10h.py
ac3cdf4a0b289fefa287f5e57964c9b0442c3d92ad94b6c0c013bd177fdb2a53  $C/jobs/think_v7m.py
d114655a19884f24d77ab3b5137d50ebc5fe90550becb6a387e0747b92143a4f  $C/jobs/think_screen.py
7b1f55898ebe8c1d00911fc59f21166ff9da3b68169893096a87503c4a355dd5  $C/jobs/think_pilot.py
efb061eab0e498f95e9f638746a4599632ced00b638e06d2395c55dd82690a93  $C/jobs/order_pilot.py
6634a428286bea181f9dcbf0e163ab0b17d0d7ac36ab1d53c6b4ef0bf6ae3d58  $C/analysis/v10_read.py
f76293e925d035c043860655654581e3a90a434f1a8ff2f9b7ac5db01056e4a4  $C/analysis/v9_read.py
0805de07b6910fdef3652ce060c15273d9fc9c8a5d758726545adfd76ed83a39  $C/analysis/v8_read.py
ca9eb43dab7bc0e4fdc587b669d586c778bb605bdb955393288fc524ff6d5d4d  $C/src/empty_trap/pilot_vllm.py
3f914829e5673e6fbae42d70b04ec9f6a286e08d1ea98877778fb929849cfac6  $C/src/empty_trap/__init__.py
265b448b1fda51f263a2178c0ae35ff82fe9f5e376a31b660fe93921376967d2  $C/src/empty_trap/audit.py
319a9e199a9ddf30fdcc22eb4e9105455887a1f5173a3cd55a04a6ca37b09172  $C/src/empty_trap/lm.py
4975ce46a2f0646323e18326cc43c6f739f8bdf76b6320c3b9c8e01ec9ac3e02  $C/src/empty_trap/models.py
546dbfdaa463ec57b99377419f44e8a51db0a256134aaec73c064996d626f752  $C/src/empty_trap/problems.py
HASHES

# index: NAME MODEL SCRIPT ARGS (judged arguments; the smoke replaces n and seed, and part H's budgets)
TASKS=(
  "P-q8 Qwen3-8B start_test10.py --n 2000 --seed 813"
  "P-falcon Falcon3-7B-Instruct start_test10.py --n 2000 --seed 813"
  "P-granite granite-3.3-8b-instruct start_test10.py --n 2000 --seed 813"
  "NS-q8 Qwen3-8B code_print10.py --screen --n 400 --seed 1001"
  "NS-llama Llama-3.1-8B-Instruct code_print10.py --screen --n 400 --seed 1001"
  "NS-falcon Falcon3-7B-Instruct code_print10.py --screen --n 400 --seed 1001"
  "NS-granite granite-3.3-8b-instruct code_print10.py --screen --n 400 --seed 1001"
  "NS-olmo OLMo-2-7B-Instruct code_print10.py --screen --n 400 --seed 1001"
  "NS-mistral Mistral-7B-Instruct-v0.3 code_print10.py --screen --n 400 --seed 1001"
  "N-q8 Qwen3-8B code_print10.py --n 2000 --seed 1002"
  "N-llama Llama-3.1-8B-Instruct code_print10.py --n 2000 --seed 1002"
  "N-falcon Falcon3-7B-Instruct code_print10.py --n 2000 --seed 1002"
  "N-granite granite-3.3-8b-instruct code_print10.py --n 2000 --seed 1002"
  "H-q4 Qwen3-4B think_v10h.py --style qwen --budgets 256+512+1024 --n 1500 --seed 1021"
  "H-granite granite-3.3-8b-instruct think_v10h.py --style granite --budgets 256+512 --n 3000 --seed 1021"
)
read -r NAME M SCRIPT ARGS <<< "${TASKS[$SLURM_ARRAY_TASK_ID]}"
if [ "${SMOKE:-}" = 1 ]; then
  ARGS=$(echo "$ARGS" | sed -E 's/--n [0-9]+/--n 20/; s/--seed [0-9]+/--seed 9/; s/--budgets [0-9+]+/--budgets 256/')
fi
MD=$EMPTY_TRAP_MODELS/$M
mkdir $O/.claims/$NAME 2>/dev/null || { echo "CLAIMED $NAME (not run again)"; exit 0; }
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
echo "[$(TZ=America/New_York date '+%F %T %Z')] $NAME: $SCRIPT --model $MD $ARGS"
H=$O/models-$NAME.sha256
{
  for f in config.json generation_config.json model.safetensors.index.json tokenizer_config.json tokenizer.json tokenizer.model \
           special_tokens_map.json vocab.json merges.txt added_tokens.json chat_template.jinja; do
    if [ -f $MD/$f ]; then (cd $EMPTY_TRAP_MODELS && sha256sum $M/$f)
    else case $f in config.json|tokenizer_config.json|generation_config.json) echo "MISSING $M/$f" ;; esac; fi
  done
  ls $MD/*.safetensors > /dev/null 2>&1 || echo "MISSING $M weights"
  for w in $MD/*.safetensors; do [ -f "$w" ] && (cd $EMPTY_TRAP_MODELS && sha256sum $M/$(basename "$w")); done
  $PY -I -c 'import platform, vllm, torch, transformers; print(f"versions {platform.python_version()} vllm {vllm.__version__} torch {torch.__version__} transformers {transformers.__version__}")' \
    2>/dev/null | sed "s|^|$M |" || echo "MISSING $M versions"
} > $H
# the hashes protocols v8 and v9 printed (analysis/v8_S.txt, v9_G.txt, v9_L3.txt): the same files must hash the same here
while read -r h f; do
  case $f in $M/*) grep -qx "$h  $f" $H || echo "MISMATCH $f (v8's or v9's $h)" >> $H ;; esac
done <<'REFS'
8ba006f74fecfaaeb392872a60f4a480e7ec9860153d2e1b769ec81f9a147f8a Qwen3-4B/config.json
6dc0981b8829fead746441f68f38f24c5ca4a3a66351f652c26c6df0efc43ab2 Qwen3-4B/model.safetensors.index.json
f7c4eadfbbf522470667b797a3c89be2524832d2d599797248dc304fff447c30 Qwen3-8B/config.json
f9fdbcb91c23971c13ec5d5f2573d2349e8f61f2f049371ec699281748fdb1bc Qwen3-8B/model.safetensors.index.json
d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101 Qwen3-8B/tokenizer_config.json
aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4 Qwen3-8B/tokenizer.json
2325da0f15bb848e018c5ae071b7943332e9f871d6b60e2ed22ca97d4cb993d2 Qwen3-8B/generation_config.json
1313edf0d39dcf7ed35a072d341ec11b516c12acc4267cfb6d248c6bdcdddcb7 granite-3.3-8b-instruct/config.json
c3a88218300666c35343b129857d4e8583ee1b15bf68d90ab976f51744560379 granite-3.3-8b-instruct/model.safetensors.index.json
f65a6a5a911424c85f157c40cfbdf06e025814c755480ba2e998d7fba1178664 granite-3.3-8b-instruct/tokenizer_config.json
91168e938f05796aa6dcca7e485e4b30ab52785320c7a6391ecef86e6c84681e granite-3.3-8b-instruct/tokenizer.json
9c95e80167f08fbeb1feba239e0749507c25d18ffab43ffa10887821eed21c38 granite-3.3-8b-instruct/generation_config.json
7a8b434b91929e25bc2b96a5adf2b29f8e822a8bdbd249ce1fb09e2fa12beda7 Falcon3-7B-Instruct/config.json
bfffd8bf721c4c6ca684a88cf25c330dbab58dbb7eb564fb388e582fd661a65c Falcon3-7B-Instruct/model.safetensors.index.json
2e6f9ee711000ac383a007148159f3b9d8b23bf32efc593f1156c6ba65cddaef Falcon3-7B-Instruct/tokenizer_config.json
96c1b62711ea59cb36cf4ab46cc551fc64b2168ac0a288448026088fb9ec7f4a Falcon3-7B-Instruct/tokenizer.json
615d05e2d3d650048a367a891cf42aaac3bd1be6964ca17089f8020b2058258e Falcon3-7B-Instruct/generation_config.json
REFS
grep -q "^MISSING\|^MISMATCH" $H && { echo "MODEL FILES MISSING OR DIFFERENT FROM v8/v9 (see $H)"; echo "FAILED $NAME" > $L/$NAME.log; exit 1; }
(cd $C/jobs && $PY $SCRIPT --model $MD --name $M $ARGS --out $O/$NAME.jsonl < /dev/null) > $L/$NAME.log 2>&1 \
  && echo "DONE $NAME" >> $L/$NAME.log || { echo "FAILED $NAME" >> $L/$NAME.log; echo "FAILED $NAME"; }
