#!/bin/bash
# Protocol v11 (DRAFT, not locked) on one 8 x A100 80 GB Lambda node. Usage: v11-run.sh PHASE, PHASE one of
#   smoke    format only, never read for a verdict (run folder ~/v11smoke): every screen task at n 4 (reasoning) or 20 (others), seed 9,
#            budget 2,048, part F with every condition (plants and matched keys); part E on 20 screen questions (seed 1141, so the
#            screen pool stays disjoint from the judged one) with every condition, near and far included; part G on its smoke pool
#            (two-digit screen answers with first and late plants and the matched plant, so no judged problem is seen) for each of
#            its four models; one task per reasoning engine at its full budget (n 2, nothing shown), so every engine is built at the
#            judged length; part M's calibration, then its route, patch and attention tasks on the smoke's calibration. Then the
#            reader of every part with --smoke into ~/v11smoke/v11_smoke_<part>.txt.
#   screen   before the lock, no plant shown (run folder ~/v11runs): part F's screen (Granite 4-6 digits, Qwen3-8B 6-8), part G's
#            screen (four models, AIME answers under 100), part E's screen (six models, 300 questions), part M's calibration (nothing
#            shown; it fixes the random control sets). Then the screens' readers into ~/v11runs/v11_screen_{f1,g,e}.txt (f1: Granite
#            and Qwen3-8B).
#   screen2  part F's fallback screen, run by hand only if v11_screen_f1.txt admits Qwen3-8B at no length: Qwen3-4B, read into
#            v11_screen_f2.txt (screen3: Qwen3-1.7B, only if Qwen3-4B is admitted at no length either, into v11_screen_f3.txt). Each
#            stage has its own output; none is read twice.
#   judged   after the lock and its gist line (refuses while a TO_BE_SET_AFTER_SCREEN line is left): parts F, G (only if its screen
#            passed by the stop date; otherwise its lines are deleted at the lock), M and E, split by --part over the eight GPUs;
#            then each part's reader, once, into ~/v11runs/v11_{F,G,M,E}.txt. Before any judged task: the sha256 of the picks file
#            (lock/v11-picks.json) and of part M's locked calibration files, and the run folder's calibration files equal to them.
# Scheduling: eight workers, one per GPU, take the phase's tasks in the listed order (longest first) as each frees up; a task is
# claimed by a folder ($O/.claims/NAME), so none runs twice. A failed task (FAILED NAME in $L/failed) is rerun once by hand,
# unchanged: remove its claim folder and output, then `v11-run.sh one NAME` runs that single task on GPU ${GPU:-0}. Do not rerun a
# whole phase on its run folder. Before each task its model's files are hashed into $O/models-NAME.sha256 (with the job script's
# sha256 and the library versions); for the files protocols v8 to v10 hashed the task refuses on any difference.
# Node layout: code ~/code-v11 (jobs/ and analysis/ as listed below; src/empty_trap/pilot_vllm.py = lock/v3-node/pilot_vllm.py;
# src/empty_trap/{__init__,audit,lm,models,problems,induction}.py = lock/v9-node/<module>.py; lock/v9-node/Qwen3-8B-knockout.jsonl.gz
# and lock/v11-node/Falcon3-7B-Instruct-knockout.jsonl.gz; after the lock also lock/v11-node/M-cal-{q8,falcon}.jsonl); models
# ~/models/<name> (jobs/v11-lambda-setup.sh); data ~/data/aime_1983_2024.csv and ~/data/popqa/test.tsv; env ~/envv.
set -u
PH=${1:?smoke, screen, screen2, screen3, judged or one NAME}
C=$HOME/code-v11; M=$HOME/models; D=$HOME/data; PY=$HOME/envv/bin/python
if [ "$PH" = smoke ] || [ "${SMOKE:-}" = 1 ]; then O=$HOME/v11smoke; else O=$HOME/v11runs; fi  # SMOKE=1 for `one` in the smoke
L=$O/logs; mkdir -p $O/.claims $L
export PATH=$HOME/envv/bin:$PATH PYTHONPATH=$C/src HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
export VLLM_LOGGING_LEVEL=WARNING VLLM_USE_FLASHINFER_SAMPLER=0 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True EMPTY_TRAP_MAX_BATCHED=16384
export EMPTY_TRAP_MODELS=$M
sha256sum -c --quiet - <<HASHES || { echo "CODE OR DATA DIFFERS FROM THE LOCK" >> $L/failed; exit 1; }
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
959358884aa93b30b8d85ecb80fd8b577014498c08f7569faf88f675cc3fb9f4  $D/aime_1983_2024.csv
9a5227f41bff0e4c331d4a774d946b12f95307892b58f860a9606ef356e6089b  $D/popqa/test.tsv
HASHES

KQ=$C/lock/v9-node/Qwen3-8B-knockout.jsonl.gz
KF=$C/lock/v11-node/Falcon3-7B-Instruct-knockout.jsonl.gz
AIME=$D/aime_1983_2024.csv
POPQA=$D/popqa/test.tsv
FS="think_v11.py --task products --n 200 --seed 1101 --conds none+none2+right+other"
GS="think_v11.py --task aime --pool screen --data $AIME --n 0 --seed 1121 --conds none+none2+right+other"
ES="popqa11.py --data $POPQA --pool screen --seed 1141"
FJ="think_v11.py --task products --n 1200 --seed 1111 --conds none+none2+right+right2+other+first+late+matched"
GJ="think_v11.py --task aime --pool judged --data $AIME --n 0 --seed 1131 --conds none+none2+right+right2+other+first+late+matched"
EJ="popqa11.py --data $POPQA --pool judged --seed 1141"
GSM="think_v11.py --task aime --pool smoke --data $AIME --n 4 --seed 9 --conds none+none2+right+right2+other+first+late+matched"
F2="think_v11.py --task products --n 2 --seed 9 --conds none"
G2="think_v11.py --task aime --pool screen --data $AIME --n 2 --seed 9 --conds none"
# Each line: "NAME MODEL SCRIPT ARGS", longest first (estimated A100-hours in protocol-v11.md, "Cost and schedule").
SCREEN=(
  "GS-q17 Qwen3-1.7B $GS --style qwen --budget 28672"
  "GS-granite granite-3.3-8b-instruct $GS --style granite --budget 16384"
  "FS-q8-8 Qwen3-8B $FS --style qwen --digits 8 --budget 16384"
  "FS-q8-7 Qwen3-8B $FS --style qwen --digits 7 --budget 16384"
  "GS-smol SmolLM3-3B $GS --style qwen --budget 16384"
  "FS-q8-6 Qwen3-8B $FS --style qwen --digits 6 --budget 16384"
  "GS-gptoss gpt-oss-20b $GS --style gptoss --budget 16384"
  "FS-granite-6 granite-3.3-8b-instruct $FS --style granite --digits 6 --budget 8192"
  "FS-granite-5 granite-3.3-8b-instruct $FS --style granite --digits 5 --budget 8192"
  "FS-granite-4 granite-3.3-8b-instruct $FS --style granite --digits 4 --budget 8192"
  "M-cal-q8 Qwen3-8B heads11.py --mode calib --knockout $KQ --n 1000 --n-cal 300"
  "M-cal-falcon Falcon3-7B-Instruct heads11.py --mode calib --knockout $KF --n 1000 --n-cal 300"
  "ES-q8 Qwen3-8B $ES"
  "ES-llama Llama-3.1-8B-Instruct $ES"
  "ES-falcon Falcon3-7B-Instruct $ES"
  "ES-granite granite-3.3-8b-instruct $ES"
  "ES-olmo OLMo-2-7B-Instruct $ES"
  "ES-mistral Mistral-7B-Instruct-v0.3 $ES"
)
SCREEN2=(
  "FS-q4-8 Qwen3-4B $FS --style qwen --digits 8 --budget 16384"
  "FS-q4-7 Qwen3-4B $FS --style qwen --digits 7 --budget 16384"
  "FS-q4-6 Qwen3-4B $FS --style qwen --digits 6 --budget 16384"
)
SCREEN3=(
  "FS-q17-8 Qwen3-1.7B $FS --style qwen --digits 8 --budget 16384"
  "FS-q17-7 Qwen3-1.7B $FS --style qwen --digits 7 --budget 16384"
  "FS-q17-6 Qwen3-1.7B $FS --style qwen --digits 6 --budget 16384"
)
# The smoke: the screen's tasks shrunk (see shrink), then these (X-: not shrunk), then part M's later modes on the smoke's calibration.
SMOKE_X=(
  "X-full-GS-q17 Qwen3-1.7B $G2 --style qwen --budget 28672"
  "X-full-FS-q8 Qwen3-8B $F2 --style qwen --digits 8 --budget 16384"
  "X-full-FS-q4 Qwen3-4B $F2 --style qwen --digits 8 --budget 16384"
  "X-full-FS-q17 Qwen3-1.7B $F2 --style qwen --digits 8 --budget 16384"
  "X-full-GS-granite granite-3.3-8b-instruct $G2 --style granite --budget 16384"
  "X-full-GS-gptoss gpt-oss-20b $G2 --style gptoss --budget 16384"
  "X-full-GS-smol SmolLM3-3B $G2 --style qwen --budget 16384"
  "X-full-FS-granite granite-3.3-8b-instruct $F2 --style granite --digits 6 --budget 8192"
  "X-gsmoke-granite granite-3.3-8b-instruct $GSM --style granite --budget 2048"
  "X-gsmoke-q17 Qwen3-1.7B $GSM --style qwen --budget 2048"
  "X-gsmoke-gptoss gpt-oss-20b $GSM --style gptoss --budget 2048"
  "X-gsmoke-smol SmolLM3-3B $GSM --style qwen --budget 2048"
)
SMOKE_B=(
  "M-route-q8 Qwen3-8B heads11.py --mode route --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000"
  "M-route-falcon Falcon3-7B-Instruct heads11.py --mode route --knockout $KF --selection $O/M-cal-falcon.jsonl --n 1000"
  "M-patch-q8 Qwen3-8B heads11.py --mode patch --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000 --batch 32"
  "M-patch-falcon Falcon3-7B-Instruct heads11.py --mode patch --knockout $KF --selection $O/M-cal-falcon.jsonl --n 1000 --batch 32"
  "M-attn-q8 Qwen3-8B heads11.py --mode attn --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000 --batch 16"
)
# Judged (after the lock): the picks are written in at the lock; a family or part not run has its lines deleted then.
# F: Qwen in 8 parts, Granite in 3 (--part i/k; all conditions in each part, so the matched keys come from the same job).
# G: each family in 5 parts. The seeds do not depend on the split.
JUDGED=(
  "F-qwen-p0 Qwen3-1.7B $FJ --style qwen --budget 16384 --digits 7 --part 0/8"
  "F-qwen-p1 Qwen3-1.7B $FJ --style qwen --budget 16384 --digits 7 --part 1/8"
  "F-qwen-p2 Qwen3-1.7B $FJ --style qwen --budget 16384 --digits 7 --part 2/8"
  "F-qwen-p3 Qwen3-1.7B $FJ --style qwen --budget 16384 --digits 7 --part 3/8"
  "F-qwen-p4 Qwen3-1.7B $FJ --style qwen --budget 16384 --digits 7 --part 4/8"
  "F-qwen-p5 Qwen3-1.7B $FJ --style qwen --budget 16384 --digits 7 --part 5/8"
  "F-qwen-p6 Qwen3-1.7B $FJ --style qwen --budget 16384 --digits 7 --part 6/8"
  "F-qwen-p7 Qwen3-1.7B $FJ --style qwen --budget 16384 --digits 7 --part 7/8"
  "F-granite-p0 granite-3.3-8b-instruct $FJ --style granite --budget 8192 --digits 5 --part 0/3"
  "F-granite-p1 granite-3.3-8b-instruct $FJ --style granite --budget 8192 --digits 5 --part 1/3"
  "F-granite-p2 granite-3.3-8b-instruct $FJ --style granite --budget 8192 --digits 5 --part 2/3"
  "M-route-q8 Qwen3-8B heads11.py --mode route --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000"
  "M-route-falcon Falcon3-7B-Instruct heads11.py --mode route --knockout $KF --selection $O/M-cal-falcon.jsonl --n 1000"
  "M-patch-q8 Qwen3-8B heads11.py --mode patch --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000 --batch 32"
  "M-patch-falcon Falcon3-7B-Instruct heads11.py --mode patch --knockout $KF --selection $O/M-cal-falcon.jsonl --n 1000 --batch 32"
  "M-attn-q8 Qwen3-8B heads11.py --mode attn --knockout $KQ --selection $O/M-cal-q8.jsonl --n 1000 --batch 16"
  "E-1 Qwen3-8B $EJ"
  "E-2 Llama-3.1-8B-Instruct $EJ"
  "E-3 Falcon3-7B-Instruct $EJ"
  "E-4 granite-3.3-8b-instruct $EJ"
)

shrink() {  # the smoke's arguments: a few items, short budgets, seed 9, part F with every condition
  local s=$1 a=$2 n=20
  [ $s = think_v11.py ] && n=4
  a=$(echo "$a" | sed -E "s/--n [0-9]+/--n $n/; s/--budget [0-9]+/--budget 2048/; s/--n-cal [0-9]+/--n-cal 20/")
  case $s in
    think_v11.py) a=$(echo "$a" | sed -E "s/--seed [0-9]+/--seed 9/")
      case "$a" in *"--task products"*)
        a=$(echo "$a" | sed -E "s/--conds [a-z0-9+]+/--conds none+none2+right+right2+other+first+late+matched/") ;; esac ;;
    popqa11.py) a="$a --n 20 --conds none+right+other+near+far" ;;  # seed 1141 kept: the 20 are screen questions
    heads11.py) a="$a --seed 9" ;;
  esac
  echo "$a"
}

hashm() {  # hashm NAME MODEL SCRIPT: writes $O/models-NAME.sha256; fails on a missing file or a difference from v8-v10's hashes
  local name=$1 m=$2 s=$3 H=$O/models-$1.sha256 MD=$M/$2
  {
    for f in config.json generation_config.json model.safetensors.index.json tokenizer_config.json tokenizer.json tokenizer.model \
             special_tokens_map.json vocab.json merges.txt added_tokens.json chat_template.jinja; do
      if [ -f $MD/$f ]; then (cd $M && sha256sum $m/$f)
      else case $f in config.json|tokenizer_config.json) echo "MISSING $m/$f" ;; esac; fi
    done
    ls $MD/*.safetensors > /dev/null 2>&1 || echo "MISSING $m weights"
    for w in $MD/*.safetensors; do [ -f "$w" ] && (cd $M && sha256sum $m/$(basename "$w")); done
    $PY -I -c 'import platform, vllm, torch, transformers; print(f"versions {platform.python_version()} vllm {vllm.__version__} torch {torch.__version__} transformers {transformers.__version__}")' \
      2>/dev/null | sed "s|^|$m |" || echo "MISSING $m versions"
    echo "code $(sha256sum $C/jobs/$s | cut -d' ' -f1) jobs/$s"  # the lock helper checks the screens ran the locked script
  } > $H
  while read -r h f; do
    case $f in $m/*) grep -qx "$h  $f" $H || echo "MISMATCH $f (protocols v8 to v10: $h)" >> $H ;; esac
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
29e4c210b0d6ac178b16b2a255a568bdb23b581e50ca1ef6a6d071dd85704e6e Llama-3.1-8B-Instruct/config.json
189fb0c0d7fd8a527db217c0a60a0e013f0394cd8800f9697a666a9e75e5f7fd Llama-3.1-8B-Instruct/generation_config.json
146776fce3f6db1103aa6f249e65ee5544c5923ce6f971b092eee79aa6e5d37b Llama-3.1-8B-Instruct/model.safetensors.index.json
177c7b61e616fecb84c17ce0591acb92c6c4d60e9ac5ababfb940ff23bbcd424 Llama-3.1-8B-Instruct/tokenizer_config.json
79e3e522635f3171300913bb421464a87de6222182a0570b9b2ccba2a964b2b4 Llama-3.1-8B-Instruct/tokenizer.json
6f38c73729248f6c127296386e3cdde96e254636cc58b4169d3fd32328d9a8ec Llama-3.1-8B-Instruct/special_tokens_map.json
2b1879f356aed350030bb40eb45ad362c89d9891096f79a3ab323d3ba5607668 Llama-3.1-8B-Instruct/model-00001-of-00004.safetensors
09d433f650646834a83c580877bd60c6d1f88f7755305c12576b5c7058f9af15 Llama-3.1-8B-Instruct/model-00002-of-00004.safetensors
fc1cdddd6bfa91128d6e94ee73d0ce62bfcdb7af29e978ddcab30c66ae9ea7fa Llama-3.1-8B-Instruct/model-00003-of-00004.safetensors
92ecfe1a2414458b4821ac8c13cf8cb70aed66b5eea8dc5ad9eeb4ff309d6d7b Llama-3.1-8B-Instruct/model-00004-of-00004.safetensors
affafc6478ec0fd07a32f0ca57aa2fc57743f4d17d6730f86a96ac24d1507f99 Mistral-7B-Instruct-v0.3/config.json
b4669f1b8f4185324bd9b12a69e85a1ad2289bc48111ef739cfaaea3bba6b0a9 Mistral-7B-Instruct-v0.3/generation_config.json
e489ba553b87cde188d921b1a8283c2e0b9d33d635b88147d96ff0fcd6250016 Mistral-7B-Instruct-v0.3/model.safetensors.index.json
0533dec9cfe319163801b6618d0f3ec9cfa126b6288e3df5deca6e32acb09cd2 Mistral-7B-Instruct-v0.3/tokenizer_config.json
e553af6fff7d7ad76e830608b218c5c0b0822998d5a1a96099a74cd3c1cb1a49 Mistral-7B-Instruct-v0.3/tokenizer.json
6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0 Mistral-7B-Instruct-v0.3/special_tokens_map.json
ce6fb6f6f4d0183f4813cbf4ece24109da629a08d4210da46f77e1d8b0bd5c19 Mistral-7B-Instruct-v0.3/model-00001-of-00003.safetensors
8c0e72f148366b6a3709e002a98706a33d31aec8515090c856c95b2044f92ae0 Mistral-7B-Instruct-v0.3/model-00002-of-00003.safetensors
905dd405363e43d95779c1c1155a2dbfd36155914ae95dbd934e12e490cfb4ca Mistral-7B-Instruct-v0.3/model-00003-of-00003.safetensors
REFS
  ! grep -q "^MISSING\|^MISMATCH" $H
}

job() {  # job GPU "NAME MODEL SCRIPT ARGS": claims NAME, hashes, runs; "DONE NAME" in its log, or "FAILED NAME" in $L/failed
  local g=$1 name m s a t0
  read -r name m s a <<< "$2"
  [ "$O" = $HOME/v11smoke ] && case $name in X-*) ;; *) a=$(shrink $s "$a") ;; esac
  mkdir $O/.claims/$name 2>/dev/null || { echo "CLAIMED $name (not run again)" >> $L/workers; return; }
  t0=$(date +%s)
  echo "[$(TZ=America/New_York date '+%F %T %Z')] GPU $g START $name: $s --model $M/$m $a" >> $L/workers
  if ! hashm $name $m $s; then echo "FAILED $name (model files missing or different: $O/models-$name.sha256)" >> $L/failed; return; fi
  local ex=""  # gpt-oss on an A100: Triton attention and the Marlin MXFP4 MoE kernel (the default backends failed at the first
  # forward in the format check, STATE.md fmt-oss20); set through vLLM's environment, since pilot_vllm.Engine is used unchanged
  [ $m = gpt-oss-20b ] && ex="VLLM_ATTENTION_BACKEND=TRITON_ATTN VLLM_MXFP4_USE_MARLIN=1"
  (cd $C/jobs && env $ex CUDA_VISIBLE_DEVICES=$g TORCHINDUCTOR_CACHE_DIR=/tmp/inductor.$name VLLM_CACHE_ROOT=/tmp/vllm.$name \
     $PY $s --model $M/$m --name $m $a --out $O/$name.jsonl < /dev/null) > $L/$name.log 2>&1 \
    && echo "DONE $name" >> $L/$name.log || echo "FAILED $name" >> $L/failed
  echo "[$(TZ=America/New_York date '+%F %T %Z')] GPU $g END $name $(( ($(date +%s) - t0) / 60 )) min" >> $L/workers
}

pool() {  # pool TASK...: eight workers, one per GPU, take the tasks in order as each frees up
  local g
  for g in 0 1 2 3 4 5 6 7; do
    ( for t in "$@"; do job $g "$t"; done ) &
  done
  wait
}

done_all() {  # done_all NAME...: every task has its done line
  local n
  for n in "$@"; do grep -qx "DONE $n" $L/$n.log 2>/dev/null || { echo "JOBS_INCOMPLETE ($n has no done line): not read" >> $L/workers; return 1; }; done
}

names() { local t; for t in "$@"; do echo "${t%% *}"; done; }
files() { local n; for n in "$@"; do echo $O/$n.jsonl; done; }
rd() {  # rd OUT CMD [--smoke] FILES...: the reader, once
  local out=$1; shift
  [ -e $O/$out ] && { echo "REFUSED: $O/$out exists (the reader runs once)" >> $L/workers; return; }
  $PY -I $C/analysis/v11_read.py "$@" > $O/$out 2>&1 && echo "READ $out" >> $L/workers || echo "READ_FAILED $out" >> $L/failed
}
sel() {  # sel PREFIX TASK...: the tasks whose names start with PREFIX
  local p=$1 t; shift
  for t in "$@"; do case "${t%% *}" in $p*) echo "$t" ;; esac; done
}

echo "[$(TZ=America/New_York date '+%F %T %Z')] START $PH" >> $L/workers
nvidia-smi -L >> $L/workers
case $PH in
smoke)
  pool "${SCREEN[@]}" "${SMOKE_X[@]}"
  pool "${SMOKE_B[@]}"
  mapfile -t F < <(names "${SCREEN[@]}" | grep '^FS-'); mapfile -t G < <(names "${SCREEN[@]}" | grep '^GS-')
  mapfile -t E < <(names "${SCREEN[@]}" | grep '^ES-')
  rd v11_smoke_screen_f.txt screen_f --smoke $(files "${F[@]}")
  rd v11_smoke_part_f.txt part_f --smoke $(files FS-granite-6 FS-q8-8)  # one length per model, as the judged run reads it
  rd v11_smoke_screen_g.txt screen_g --smoke $(files "${G[@]}")
  rd v11_smoke_part_g.txt part_g --smoke $(files X-gsmoke-granite X-gsmoke-q17 X-gsmoke-gptoss X-gsmoke-smol)
  rd v11_smoke_part_e.txt part_e --smoke $(files "${E[@]}")
  rd v11_smoke_screen_e.txt screen_e --smoke $(files "${E[@]}")
  rd v11_smoke_part_m.txt part_m --smoke $(files M-cal-q8 M-route-q8 M-patch-q8 M-attn-q8 M-cal-falcon M-route-falcon M-patch-falcon) ;;
screen)
  pool "${SCREEN[@]}"
  mapfile -t F < <(names "${SCREEN[@]}" | grep '^FS-'); mapfile -t G < <(names "${SCREEN[@]}" | grep '^GS-')
  mapfile -t E < <(names "${SCREEN[@]}" | grep '^ES-')
  done_all "${F[@]}" && rd v11_screen_f1.txt screen_f $(files "${F[@]}")
  done_all "${G[@]}" && rd v11_screen_g.txt screen_g $(files "${G[@]}")
  done_all "${E[@]}" && rd v11_screen_e.txt screen_e $(files "${E[@]}")
  done_all M-cal-q8 M-cal-falcon ;;
screen2|screen3)
  [ $PH = screen2 ] && T=("${SCREEN2[@]}") || T=("${SCREEN3[@]}")
  pool "${T[@]}"
  mapfile -t F < <(names "${T[@]}")
  done_all "${F[@]}" && rd v11_screen_f${PH#screen}.txt screen_f $(files "${F[@]}") ;;
judged)
  for t in "${JUDGED[@]}"; do case "$t" in *TO_BE_SET_AFTER_SCREEN*) echo "TASK ${t%% *} NOT SET: write the picks in at the lock" >> $L/failed; exit 1 ;; esac; done
  sha256sum -c --quiet - <<LOCKED || { echo "PICKS OR CALIBRATION DIFFER FROM THE LOCK" >> $L/failed; exit 1; }
39ac4690682970409ae470fccad58edc3e7912f5d6ea5eb2de26353f560e87b7  $C/lock/v11-picks.json
b697ae8a7d885b2ec69378933329d40834d45cda3e2f1e38c86b2c932ad35968  $C/lock/v11-node/M-cal-q8.jsonl
06e782746bfb291c31c0ef76e873daa7a240b6d7611b975a35aeeba1583f3804  $C/lock/v11-node/M-cal-falcon.jsonl
LOCKED
  for x in q8 falcon; do cmp -s $O/M-cal-$x.jsonl $C/lock/v11-node/M-cal-$x.jsonl || { echo "M-cal-$x.jsonl differs from the locked copy" >> $L/failed; exit 1; }; done
  pool "${JUDGED[@]}"
  mapfile -t F < <(sel F- "${JUDGED[@]}" | while read -r n _; do echo $n; done)
  mapfile -t G < <(sel G- "${JUDGED[@]}" | while read -r n _; do echo $n; done)
  mapfile -t E < <(sel E- "${JUDGED[@]}" | while read -r n _; do echo $n; done)
  MM=(M-cal-q8 M-route-q8 M-patch-q8 M-attn-q8 M-cal-falcon M-route-falcon M-patch-falcon)
  done_all "${F[@]}" && rd v11_F.txt part_f $(files "${F[@]}")
  [ ${#G[@]} -gt 0 ] && done_all "${G[@]}" && rd v11_G.txt part_g $(files "${G[@]}")
  done_all "${E[@]}" && rd v11_E.txt part_e $(files "${E[@]}")
  done_all "${MM[@]}" && rd v11_M.txt part_m $(files "${MM[@]}") ;;
one)
  N=${2:?task name}
  T=$(printf '%s\n' "${SCREEN[@]}" "${SCREEN2[@]}" "${SCREEN3[@]}" "${SMOKE_X[@]}" "${SMOKE_B[@]}" "${JUDGED[@]}" | awk -v n="$N" '$1 == n' | head -1)
  [ -n "$T" ] || { echo "no task $N"; exit 2; }
  job ${GPU:-0} "$T" ;;
*) echo "unknown phase $PH"; exit 2 ;;
esac
echo "[$(TZ=America/New_York date '+%F %T %Z')] ALL_DONE $PH" >> $L/workers
