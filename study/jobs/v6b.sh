#!/bin/bash
# Protocol v6's part B (usage: v6b.sh GPU NAME MODEL_DIR [N SEED OUT]): jobs/start_test6.py on one GPU with vLLM, from ~/code-v6b
# (the v6 code plus protocol v3's locked node copy of pilot_vllm.py). Judged: N 2000, SEED 801, OUT ~/v6runs/B-NAME.jsonl.
G=$1 NAME=$2 M=$3 N=${4:-2000} SEED=${5:-801} OUT=${6:-$HOME/v6runs/B-$2.jsonl}
mkdir -p $(dirname $OUT)
export PATH=$HOME/envv/bin:$PATH  # vLLM compiles with ninja from its env
cd $HOME/code-v6b/jobs && CUDA_VISIBLE_DEVICES=$G PYTHONPATH=$HOME/code-v6b/src HF_HUB_OFFLINE=1 \
  $HOME/envv/bin/python start_test6.py --model $M --name $NAME --n $N --seed $SEED --out $OUT && echo "B_DONE $NAME"
