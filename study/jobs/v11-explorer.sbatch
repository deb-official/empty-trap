#!/bin/bash
# NOT USED: the author moved v11 to Lambda (2026-12-21); see jobs/v11-run.sh. Kept as written.
# Protocol v11 (DRAFT, not locked) on Explorer: one job per array task, one A100 each (never a bare gpu:1: it can land on a 16 GB card).
# Explorer's limit is 4 running and 8 submitted gpu jobs per user (array tasks count): submit in batches of at most 4, never
# touching other projects' jobs. Order (protocol-v11.md, "Cost and schedule"):
#   SMOKE=1 sbatch --array=0,3,17,19 v11-explorer.sbatch, then 25,26, then 27-31, then 32,33   the smoke (format only, never judged;
#                                              n 4 or 20, seed 9, budget 2048, every condition; the M tasks read the smoke's calibration)
#   sbatch --array=0-11 v11-explorer.sbatch    part F's screen (before the lock; no plant shown). Qwen3-4B's tasks (6-8) only if
#                                              Qwen3-8B is admitted at no length, Qwen3-1.7B's (9-11) only if neither is
#   sbatch --array=17-20 v11-explorer.sbatch   part G's screen (before the lock; AIME answers under 100; no plant shown)
#   sbatch --array=25-26 v11-explorer.sbatch   part M's calibration (before the lock; nothing shown: it fixes the control sets)
#   sbatch --array=32-37 v11-explorer.sbatch   part E's screen (before the lock; no plant shown)
#   -- the lock (the screens' picks written into the TO_BE_SET lines below, the reader and this file's hashes) and its gist line --
#   sbatch --array=12-16 v11-explorer.sbatch   part F (judged)
#   sbatch --array=21-24 v11-explorer.sbatch   part G (judged; only if two families passed G's screen by the stop date)
#   sbatch --array=27-31 v11-explorer.sbatch   part M (judged; reads the committed calibration files)
#   sbatch --array=38-41 v11-explorer.sbatch   part E (judged)
# Each task claims its name ($O/.claims/NAME); a claimed name is never run again. A failed task (FAILED in its log) is rerun once by
# hand, unchanged: remove its claim folder and output, resubmit that index. Before its job each task writes $O/models-NAME.sha256:
# the sha256 of every file of its model it can load (config, generation config, weight index and every shard, tokenizer files,
# chat template) and the python, vllm, torch and transformers versions; where protocols v8 to v10 printed a hash (REFS below), the
# task refuses on any difference. The data files' sha256 are checked too. The reader runs once per part (jobs/v11-read.sbatch).
# Code tree $E/code: jobs/ and analysis/ as listed below; src/empty_trap/pilot_vllm.py = lock/v3-node/pilot_vllm.py; the package modules
# (__init__, audit, lm, models, problems, induction) = lock/v9-node/<module>.py (090286d's, protocol v9's node); the knockout files
# lock/v9-node/Qwen3-8B-knockout.jsonl.gz and lock/v11-node/Falcon3-7B-Instruct-knockout.jsonl.gz (the release v0.1.0's
# results/induction/<model>/knockout.jsonl.gz). Data: AIME 1983-2024 at $D/math/aime_1983_2024.csv; PopQA at $E/data/popqa/test.tsv.
#SBATCH --partition=gpu --gres=gpu:a100:1 --nodes=1 --ntasks=1 --cpus-per-task=8 --mem=96G --time=08:00:00 --job-name=v11
#SBATCH --output=/scratch/saharoy.d/empty-trap/v11/logs/%x_%A_%a.log
set -uo pipefail
E=/scratch/saharoy.d/empty-trap/v11
C=$E/${CODE_DIR:-code}  # before the lock: CODE_DIR=code-draft (the same files, hashed below)
D=/scratch/saharoy.d/empty-trap/data
PY=/projects/MLIRLab/mistill/envs/opd/bin/python
export PYTHONPATH=$C/src HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false VLLM_LOGGING_LEVEL=WARNING
export EMPTY_TRAP_MODELS=/scratch/saharoy.d/empty-trap-models PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_ATTENTION_BACKEND=FLASH_ATTN EMPTY_TRAP_MAX_BATCHED=16384
export TORCHINDUCTOR_CACHE_DIR=${TMPDIR:-/tmp}/$USER/inductor.$SLURM_JOB_ID VLLM_CACHE_ROOT=${TMPDIR:-/tmp}/$USER/vllm.$SLURM_JOB_ID
mkdir -p $TORCHINDUCTOR_CACHE_DIR $VLLM_CACHE_ROOT
if [ "${SMOKE:-}" = 1 ]; then O=$E/smoke; else O=$E/runs; fi
L=$O/logs; mkdir -p $O/.claims $L
sha256sum -c --quiet - <<HASHES || { echo "CODE OR DATA DIFFERS FROM THE LOCK"; exit 1; }
46edec5824a1097c591e3a2c8ec96e0adea8b5010bc57d991be214f9ad6489d8  $C/jobs/think_v11.py
d1705cac1a927515a2b901af4e21ea3999949fc5bb1a7470d4ac9714a374cf84  $C/jobs/heads11.py
a882707acb797c7781b664b168f75421ba63105285d1b89bf00e25fb20ab2f5a  $C/jobs/popqa11.py
d114655a19884f24d77ab3b5137d50ebc5fe90550becb6a387e0747b92143a4f  $C/jobs/think_screen.py
7b1f55898ebe8c1d00911fc59f21166ff9da3b68169893096a87503c4a355dd5  $C/jobs/think_pilot.py
8ab795e0602bde1ee206f602be82322ab3f1bef217955d54cbe16973fd1d09ce  $C/jobs/think_long2.py
efb061eab0e498f95e9f638746a4599632ced00b638e06d2395c55dd82690a93  $C/jobs/order_pilot.py
73040ca0a514c84becccba8e0ef5260c7f55d52505321a82dc4d9a1c84dd815e  $C/analysis/v11_read.py
6634a428286bea181f9dcbf0e163ab0b17d0d7ac36ab1d53c6b4ef0bf6ae3d58  $C/analysis/v10_read.py
f76293e925d035c043860655654581e3a90a434f1a8ff2f9b7ac5db01056e4a4  $C/analysis/v9_read.py
0805de07b6910fdef3652ce060c15273d9fc9c8a5d758726545adfd76ed83a39  $C/analysis/v8_read.py
ca9eb43dab7bc0e4fdc587b669d586c778bb605bdb955393288fc524ff6d5d4d  $C/src/empty_trap/pilot_vllm.py
3f914829e5673e6fbae42d70b04ec9f6a286e08d1ea98877778fb929849cfac6  $C/src/empty_trap/__init__.py
265b448b1fda51f263a2178c0ae35ff82fe9f5e376a31b660fe93921376967d2  $C/src/empty_trap/audit.py
319a9e199a9ddf30fdcc22eb4e9105455887a1f5173a3cd55a04a6ca37b09172  $C/src/empty_trap/lm.py
4975ce46a2f0646323e18326cc43c6f739f8bdf76b6320c3b9c8e01ec9ac3e02  $C/src/empty_trap/models.py
546dbfdaa463ec57b99377419f44e8a51db0a256134aaec73c064996d626f752  $C/src/empty_trap/problems.py
65f855fafa8944eb182a83c8d8c97629cc5d4d5ab91dc495da2ca45e7457ec7b  $C/src/empty_trap/induction.py
600086f270209a2abaef3a7580676024ec652f94343a5ba6cba3335e2d85d145  $C/lock/v9-node/Qwen3-8B-knockout.jsonl.gz
8e3737c8404d96c687cc826ea00effe3c21282dcea5deaff2d5e896bdd87baa8  $C/lock/v11-node/Falcon3-7B-Instruct-knockout.jsonl.gz
959358884aa93b30b8d85ecb80fd8b577014498c08f7569faf88f675cc3fb9f4  $D/math/aime_1983_2024.csv
9a5227f41bff0e4c331d4a774d946b12f95307892b58f860a9606ef356e6089b  $E/data/popqa/test.tsv
HASHES

KQ=$C/lock/v9-node/Qwen3-8B-knockout.jsonl.gz
KF=$C/lock/v11-node/Falcon3-7B-Instruct-knockout.jsonl.gz
AIME=$D/math/aime_1983_2024.csv
POPQA=$E/data/popqa/test.tsv
FP="think_v11.py --task products --seed 1111 --n 1200"
GP="think_v11.py --task aime --pool judged --data $AIME --seed 1131 --n 0"
# index: NAME MODEL SCRIPT ARGS (judged arguments; the smoke shrinks n, the budget and the calibration, see below)
TASKS=(
  "FS-granite-4 granite-3.3-8b-instruct think_v11.py --task products --style granite --digits 4 --budget 8192 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-granite-5 granite-3.3-8b-instruct think_v11.py --task products --style granite --digits 5 --budget 8192 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-granite-6 granite-3.3-8b-instruct think_v11.py --task products --style granite --digits 6 --budget 8192 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q8-6 Qwen3-8B think_v11.py --task products --style qwen --digits 6 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q8-7 Qwen3-8B think_v11.py --task products --style qwen --digits 7 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q8-8 Qwen3-8B think_v11.py --task products --style qwen --digits 8 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q4-6 Qwen3-4B think_v11.py --task products --style qwen --digits 6 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q4-7 Qwen3-4B think_v11.py --task products --style qwen --digits 7 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q4-8 Qwen3-4B think_v11.py --task products --style qwen --digits 8 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q17-6 Qwen3-1.7B think_v11.py --task products --style qwen --digits 6 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q17-7 Qwen3-1.7B think_v11.py --task products --style qwen --digits 7 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "FS-q17-8 Qwen3-1.7B think_v11.py --task products --style qwen --digits 8 --budget 16384 --n 200 --seed 1101 --conds none+none2+right+other"
  "F-granite-a granite-3.3-8b-instruct $FP --style granite --budget 8192 --digits TO_BE_SET_AFTER_SCREEN --conds none+none2+matched"
  "F-granite-b granite-3.3-8b-instruct $FP --style granite --budget 8192 --digits TO_BE_SET_AFTER_SCREEN --conds right+right2+other+first+late"
  "F-qwen-a TO_BE_SET_AFTER_SCREEN $FP --style qwen --budget 16384 --digits TO_BE_SET_AFTER_SCREEN --conds none+none2+matched"
  "F-qwen-b TO_BE_SET_AFTER_SCREEN $FP --style qwen --budget 16384 --digits TO_BE_SET_AFTER_SCREEN --conds right+right2"
  "F-qwen-c TO_BE_SET_AFTER_SCREEN $FP --style qwen --budget 16384 --digits TO_BE_SET_AFTER_SCREEN --conds other+first+late"
  "GS-granite granite-3.3-8b-instruct think_v11.py --task aime --pool screen --data $AIME --style granite --budget 16384 --n 0 --seed 1121 --conds none+none2+right+other"
  "GS-q17 Qwen3-1.7B think_v11.py --task aime --pool screen --data $AIME --style qwen --budget 28672 --n 0 --seed 1121 --conds none+none2+right+other"
  "GS-gptoss gpt-oss-20b think_v11.py --task aime --pool screen --data $AIME --style gptoss --budget 16384 --n 0 --seed 1121 --conds none+none2+right+other"
  "GS-smol SmolLM3-3B think_v11.py --task aime --pool screen --data $AIME --style qwen --budget 16384 --n 0 --seed 1121 --conds none+none2+right+other"
  "G-1a TO_BE_SET_AFTER_SCREEN $GP --style TO_BE_SET_AFTER_SCREEN --budget TO_BE_SET_AFTER_SCREEN --conds none+none2+matched"
  "G-1b TO_BE_SET_AFTER_SCREEN $GP --style TO_BE_SET_AFTER_SCREEN --budget TO_BE_SET_AFTER_SCREEN --conds right+right2+other+first+late"
  "G-2a TO_BE_SET_AFTER_SCREEN $GP --style TO_BE_SET_AFTER_SCREEN --budget TO_BE_SET_AFTER_SCREEN --conds none+none2+matched"
  "G-2b TO_BE_SET_AFTER_SCREEN $GP --style TO_BE_SET_AFTER_SCREEN --budget TO_BE_SET_AFTER_SCREEN --conds right+right2+other+first+late"
  "M-cal-q8 Qwen3-8B heads11.py --mode calib --knockout $KQ --n 1000 --n-cal 300"
  "M-cal-falcon Falcon3-7B-Instruct heads11.py --mode calib --knockout $KF --n 1000 --n-cal 300"
  "M-route-q8 Qwen3-8B heads11.py --mode route --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000"
  "M-route-falcon Falcon3-7B-Instruct heads11.py --mode route --knockout $KF --selection $O/M-cal-falcon.jsonl --n 1000"
  "M-patch-q8 Qwen3-8B heads11.py --mode patch --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000 --batch 32"
  "M-patch-falcon Falcon3-7B-Instruct heads11.py --mode patch --knockout $KF --selection $O/M-cal-falcon.jsonl --n 1000 --batch 32"
  "M-attn-q8 Qwen3-8B heads11.py --mode attn --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000 --batch 16"
  "ES-q8 Qwen3-8B popqa11.py --data $POPQA --pool screen --seed 1141"
  "ES-llama Llama-3.1-8B-Instruct popqa11.py --data $POPQA --pool screen --seed 1141"
  "ES-falcon Falcon3-7B-Instruct popqa11.py --data $POPQA --pool screen --seed 1141"
  "ES-granite granite-3.3-8b-instruct popqa11.py --data $POPQA --pool screen --seed 1141"
  "ES-olmo OLMo-2-7B-Instruct popqa11.py --data $POPQA --pool screen --seed 1141"
  "ES-mistral Mistral-7B-Instruct-v0.3 popqa11.py --data $POPQA --pool screen --seed 1141"
  "E-1 TO_BE_SET_AFTER_SCREEN popqa11.py --data $POPQA --pool judged --seed 1141"
  "E-2 TO_BE_SET_AFTER_SCREEN popqa11.py --data $POPQA --pool judged --seed 1141"
  "E-3 TO_BE_SET_AFTER_SCREEN popqa11.py --data $POPQA --pool judged --seed 1141"
  "E-4 TO_BE_SET_AFTER_SCREEN popqa11.py --data $POPQA --pool judged --seed 1141"
)
read -r NAME M SCRIPT ARGS <<< "${TASKS[$SLURM_ARRAY_TASK_ID]}"
case "$M $ARGS" in *TO_BE_SET_AFTER_SCREEN*) echo "TASK $NAME NOT SET (the screen's picks are written in at the lock)"; exit 1 ;; esac
if [ "${SMOKE:-}" = 1 ]; then  # format only: a few problems, short budgets, a small calibration
  case $SCRIPT in think_v11.py) SN=4 ;; *) SN=20 ;; esac
  ARGS=$(echo "$ARGS" | sed -E "s/--n [0-9]+/--n $SN/; s/--budget [0-9]+/--budget 2048/; s/--n-cal [0-9]+/--n-cal 20/; s/--seed [0-9]+/--seed 9/")
  case $SCRIPT in  # every condition (plants and matched keys too), seed 9 (no judged item seen)
    think_v11.py) case "$ARGS" in *"--task products"*)  # part G's smoke stays on the screen pool (no plants; no judged problem seen)
      ARGS=$(echo "$ARGS" | sed -E "s/--conds [a-z0-9+]+/--conds none+none2+right+right2+other+first+late+matched/") ;; esac ;;
    popqa11.py) ARGS="$ARGS --n 20" ;;
    heads11.py) ARGS="$ARGS --seed 9" ;;
  esac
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
    else case $f in config.json|tokenizer_config.json) echo "MISSING $M/$f" ;; esac; fi
  done
  ls $MD/*.safetensors > /dev/null 2>&1 || echo "MISSING $M weights"
  for w in $MD/*.safetensors; do [ -f "$w" ] && (cd $EMPTY_TRAP_MODELS && sha256sum $M/$(basename "$w")); done
  $PY -I -c 'import platform, vllm, torch, transformers; print(f"versions {platform.python_version()} vllm {vllm.__version__} torch {torch.__version__} transformers {transformers.__version__}")' \
    2>/dev/null | sed "s|^|$M |" || echo "MISSING $M versions"
  echo "code $(sha256sum $C/jobs/$SCRIPT | cut -d' ' -f1) jobs/$SCRIPT"  # the lock helper checks the screens ran the locked script
} > $H
while read -r h f; do
  case $f in $M/*) grep -qx "$h  $f" $H || echo "MISMATCH $f (protocols v8 to v10: $h)" >> $H ;; esac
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
grep -q "^MISSING\|^MISMATCH" $H && { echo "MODEL FILES MISSING OR DIFFERENT FROM v8-v10 (see $H)"; echo "FAILED $NAME" > $L/$NAME.log; exit 1; }
(cd $C/jobs && $PY $SCRIPT --model $MD --name $M $ARGS --out $O/$NAME.jsonl < /dev/null) > $L/$NAME.log 2>&1 \
  && echo "DONE $NAME" >> $L/$NAME.log || { echo "FAILED $NAME" >> $L/$NAME.log; echo "FAILED $NAME"; }
