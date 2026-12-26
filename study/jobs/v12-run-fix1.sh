#!/bin/bash
# Protocol v12 fix1: file arguments precede reader options, fixing the original driver's CLI failure.
# The locked analysis/v12_read.py, protocol, measures and generation commands are byte-identical.
# Lambda: bash v12-run-fix1.sh smoke|screen|judged|read|archive; one GPU worker per card.
# Explorer: v12-explorer.sbatch runs generation; v12-read-fix1.sbatch runs reader stages.
# Other phases: render (tokenizers only), smoke-read, screen-read, audit, or one NAME.
# A failed task may be rerun once, unchanged: remove its claim and partial output, then use one NAME.
set -uo pipefail
PH=${1:?smoke, screen, judged, read, render, smoke-read, screen-read, audit, archive, or one NAME}
C=${V12_CODE:-$HOME/code-v12}
D=${V12_DATA:-$HOME/data}
M=${V12_MODELS:-$HOME/models}
R=${V12_ROOT:-$HOME/v12}
PY=${V12_PY:-$HOME/envv/bin/python}
mkdir -p "$R"
export PATH=$HOME/.local/bin:$PATH PYTHONPATH=$C/src HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export TOKENIZERS_PARALLELISM=false VLLM_LOGGING_LEVEL=WARNING VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True EMPTY_TRAP_MAX_BATCHED=16384 EMPTY_TRAP_MODELS=$M

SMOKE=(
  "smoke-falcon-reasoning Falcon3-7B-Instruct smoke reasoning 0/1"
  "smoke-falcon-direct Falcon3-7B-Instruct smoke direct 0/1"
)
SCREEN=(
  "screen-falcon-reasoning Falcon3-7B-Instruct screen reasoning 0/1"
  "screen-llama-reasoning Llama-3.1-8B-Instruct screen reasoning 0/1"
  "screen-mistral-reasoning Mistral-7B-Instruct-v0.3 screen reasoning 0/1"
  "screen-falcon-direct Falcon3-7B-Instruct screen direct 0/1"
  "screen-llama-direct Llama-3.1-8B-Instruct screen direct 0/1"
  "screen-mistral-direct Mistral-7B-Instruct-v0.3 screen direct 0/1"
)

outdir() { case $1 in smoke) echo "$R/smoke" ;; *) echo "$R/runs" ;; esac; }
log() { echo "[$(TZ=America/New_York date '+%F %T %Z')] $*" | tee -a "$R/driver.log"; }
verify() { "$PY" -I "$C/jobs/v12_verify.py" --root "$C" --data "$D" "${@}"; }
locked() { verify --require-lock; }

judged_tasks() {
  "$PY" -I - "$R/runs/admitted.json" "$C/analysis/v12_read.py" "$R/runs" <<'PY'
import hashlib
import json
import os
import sys
path, reader, runs = sys.argv[1:]
manifest = json.load(open(path))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
assert manifest["kind"] == "screen admissions" and manifest["reader_sha256"] == sha(reader)
assert manifest["pool_sha256"] == sha(os.path.join(runs, "admitted.pool.jsonl"))
slugs = {"Llama-3.1-8B-Instruct": "llama", "Falcon3-7B-Instruct": "falcon", "Mistral-7B-Instruct-v0.3": "mistral"}
for name, mode in manifest["admitted"]:
    parts = 12 if mode == "reasoning" else 2
    for part in range(parts):
        print(f"judged-{slugs[name]}-{mode}-p{part:02d} {name} judged {mode} {part}/{parts}")
PY
}

pool() {
  local g
  for g in $(seq 0 $((${V12_GPUS:-8} - 1))); do
    ( for task in "$@"; do job "$g" "$task"; done ) &
  done
  wait
}

names() { local task; for task in "$@"; do echo "${task%% *}"; done; }
files() { local name; for name in "$@"; do echo "$O/$name.jsonl"; done; }
done_all() {
  local name
  for name in "$@"; do
    grep -qx "DONE $name" "$O/logs/$name.log" 2>/dev/null || { log "JOBS_INCOMPLETE $name"; return 1; }
  done
}

hashm() {
  local name=$1 model=$2 md=$M/$2 h=$3 expected rel
  {
    for f in config.json generation_config.json model.safetensors.index.json tokenizer_config.json tokenizer.json tokenizer.model \
             special_tokens_map.json vocab.json merges.txt added_tokens.json chat_template.jinja params.json; do
      if [ -f "$md/$f" ]; then (cd "$M" && sha256sum "$model/$f")
      else case $f in config.json|tokenizer_config.json) echo "MISSING $model/$f" ;; esac
      fi
    done
    ls "$md"/*.safetensors >/dev/null 2>&1 || echo "MISSING $model weights"
    for w in "$md"/*.safetensors; do [ -f "$w" ] && (cd "$M" && sha256sum "$model/$(basename "$w")"); done
    "$PY" -I - "$C/lock/v12-environment.json" <<'PY' 2>/dev/null | sed "s|^|$model |" || echo "MISMATCH $model environment"
import json
import platform
import sys
import huggingface_hub
import numpy
import torch
import transformers
import vllm
expected = json.load(open(sys.argv[1]))
expected.pop("conversion_only_pyarrow")
actual = {"python": platform.python_version(), "vllm": vllm.__version__, "torch": torch.__version__,
          "transformers": transformers.__version__, "numpy": numpy.__version__, "huggingface_hub": huggingface_hub.__version__}
print("versions " + json.dumps(actual, sort_keys=True))
sys.exit(actual != expected)
PY
    echo "code $(sha256sum "$C/jobs/think_v12.py" | cut -d' ' -f1) jobs/think_v12.py"
  } > "$h"
  while read -r expected rel; do
    case $rel in "$model"/*) grep -qx "$expected  $rel" "$h" || echo "MISMATCH $rel" >> "$h" ;; esac
  done < "$C/lock/v12-model-hashes.tsv"
  ! grep -q "^MISSING\|^MISMATCH" "$h"
}

job() {
  local gpu=$1 task=$2 name model phase mode part o l t0
  read -r name model phase mode part <<< "$task"
  o=$(outdir "$phase"); l=$o/logs; mkdir -p "$o/.claims" "$l"
  mkdir "$o/.claims/$name" 2>/dev/null || { echo "CLAIMED $name" >> "$l/workers"; return; }
  t0=$(date +%s)
  log "GPU $gpu START $name"
  if ! hashm "$name" "$model" "$o/models-$name.sha256"; then
    echo "FAILED $name: model hash check" >> "$l/failed"
    return 1
  fi
  if (cd "$C/jobs" && CUDA_VISIBLE_DEVICES=$gpu TORCHINDUCTOR_CACHE_DIR=/tmp/inductor.$name VLLM_CACHE_ROOT=/tmp/vllm.$name \
    "$PY" "$C/jobs/think_v12.py" --pool "$D/pool.jsonl" --phase "$phase" --model "$M/$model" --name "$model" \
    --mode "$mode" --part "$part" --matched-dir "$o/calibration/$model" --out "$o/$name.jsonl" < /dev/null) > "$l/$name.log" 2>&1; then
    echo "DONE $name" >> "$l/$name.log"
  else
    echo "FAILED $name" >> "$l/failed"
    log "GPU $gpu FAILED $name $(( ($(date +%s) - t0) / 60 )) min"
    return 1
  fi
  log "GPU $gpu END $name $(( ($(date +%s) - t0) / 60 )) min"
}

rd() {
  local out=$1; shift
  [ ! -e "$out" ] && [ ! -e "$out.tmp" ] || { log "REFUSED: $out exists (reader runs once)"; return 1; }
  "$PY" -I "$C/analysis/v12_read.py" "$@" > "$out.tmp" 2>&1 && mv "$out.tmp" "$out"
}

smoke_read() {
  O=$R/smoke; mapfile -t N < <(names "${SMOKE[@]}"); done_all "${N[@]}" || return 1
  rd "$O/v12_smoke.txt" smoke $(files "${N[@]}") && log "SMOKE_READ_OK"
}

screen_read() {
  O=$R/runs; mapfile -t N < <(names "${SCREEN[@]}"); done_all "${N[@]}" || return 1
  cp "$D/pool.jsonl" "$O/admitted.pool.jsonl" || return 1
  rd "$O/v12_screen.txt" screen $(files "${N[@]}") --admissions-out "$O/admitted.json" && log "SCREEN_READ_OK"
}

judged_specs() { judged_tasks; }
judged_names() { judged_specs | while read -r name _; do echo "$name"; done; }
judged_files() {
  local name
  for name in "$@"; do echo "$R/runs/$name.jsonl"; done
}

audit_read() {
  O=$R/runs; mapfile -t N < <(judged_names); [ "${#N[@]}" -gt 0 ] || { log "NO_ADMITTED_CELLS"; return 1; }
  done_all "${N[@]}" || return 1
  [ ! -e "$O/v12_unreadable.jsonl" ] || { log "AUDIT_EXISTS"; return 1; }
  "$PY" -I "$C/analysis/v12_read.py" audit $(judged_files "${N[@]}") --admissions "$O/admitted.json" \
    --audit-out "$O/v12_unreadable.jsonl" > "$O/logs/audit.log" 2>&1 && log "AUDIT_REQUIRED: complete parse_correct labels, then use read"
}

judged_read() {
  O=$R/runs; mapfile -t N < <(judged_names); [ "${#N[@]}" -gt 0 ] || { log "NO_ADMITTED_CELLS"; return 1; }
  done_all "${N[@]}" || return 1
  rd "$O/v12_judged.txt" judged $(judged_files "${N[@]}") --admissions "$O/admitted.json" \
    --audit "$O/v12_unreadable.jsonl" && log "JUDGED_READ_OK"
}

render() {
  verify || return 1
  local model mode slug out
  for model in Llama-3.1-8B-Instruct Falcon3-7B-Instruct Mistral-7B-Instruct-v0.3; do
    case $model in Llama*) slug=llama ;; Falcon*) slug=falcon ;; *) slug=mistral ;; esac
    for mode in reasoning direct; do
      out=$R/render/$slug-$mode.log; mkdir -p "$R/render"
      [ ! -e "$out" ] || { log "RENDER_EXISTS $out"; return 1; }
      "$PY" -I "$C/jobs/think_v12.py" --pool "$D/pool.jsonl" --phase judged --model "$M/$model" --name "$model" \
        --mode "$mode" --render > "$out.tmp" 2>&1 && mv "$out.tmp" "$out" || return 1
    done
  done
  log "RENDER_OK"
}

case $PH in
  render) render || exit 1 ;;
  smoke) verify || exit 1; pool "${SMOKE[@]}"; smoke_read || exit 1 ;;
  smoke-read) verify || exit 1; smoke_read || exit 1 ;;
  screen) locked || exit 1; pool "${SCREEN[@]}"; screen_read || exit 1 ;;
  screen-read) locked || exit 1; screen_read || exit 1 ;;
  judged) locked || exit 1; mapfile -t J < <(judged_specs); [ "${#J[@]}" -gt 0 ] || { log "NO_ADMITTED_CELLS"; exit 1; }
           pool "${J[@]}"; audit_read || exit 1 ;;
  audit) locked || exit 1; audit_read || exit 1 ;;
  read) locked || exit 1; judged_read || exit 1 ;;
  archive)
    A=(); for dir in smoke runs render; do [ ! -d "$R/$dir" ] || A+=("$dir"); done
    P=(); for file in protocol-v12.md protocol-v12-draft.md; do [ ! -f "$C/$file" ] || P+=("$file"); done
    [ "${#A[@]}" -gt 0 ] && [ ! -e "$R/v12-results.tgz" ] || { log "ARCHIVE_REFUSED"; exit 1; }
    tar -czf "$R/v12-results.tgz" -C "$R" "${A[@]}" -C "$C" jobs analysis lock "${P[@]}" -C "$D" pool.jsonl \
      && (cd "$R" && sha256sum v12-results.tgz > v12-results.tgz.sha256) || exit 1
    log "ARCHIVE_OK $R/v12-results.tgz" ;;
  list-judged) judged_tasks; exit $? ;;
  one)
    N=${2:?task name}; T=""
    for task in "${SMOKE[@]}" "${SCREEN[@]}"; do case "${task%% *}" in "$N") T=$task ;; esac; done
    if [ -z "$T" ] && [ -f "$R/runs/admitted.json" ]; then
      while read -r task; do case "${task%% *}" in "$N") T=$task ;; esac; done < <(judged_specs)
    fi
    [ -n "$T" ] || { log "NO_TASK $N"; exit 2; }
    read -r _ _ phase _ _ <<< "$T"
    if [ "$phase" = smoke ]; then verify || exit 1; else locked || exit 1; fi
    job "${GPU:-0}" "$T" || exit 1 ;;
  *) log "unknown phase $PH"; exit 2 ;;
esac
log "ALL_DONE $PH"
