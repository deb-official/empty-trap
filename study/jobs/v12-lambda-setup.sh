#!/bin/bash
# Protocol v12 DRAFT setup on an already-authorised Lambda instance; this script launches nothing.
#   bash v12-lambda-setup.sh env       # Python 3.11, vLLM 0.29.0+cu129, torch 2.13.0, transformers 5.17.0
#   bash v12-lambda-setup.sh models    # Falcon only; stage the gated Llama/Mistral copies through the author's machines
#   bash v12-lambda-setup.sh check     # code/data hashes and model presence; per-job checks hash every loadable file
set -u
export PATH=$HOME/.local/bin:$PATH
case ${1:?env, models or check} in
env)
  set -e
  curl -LsSf https://astral.sh/uv/install.sh | sh > /dev/null 2>&1
  uv python install 3.11 > /dev/null 2>&1
  uv venv -q -p 3.11 "$HOME/envv"
  uv pip install -q -p "$HOME/envv/bin/python" \
    "https://github.com/vllm-project/vllm/releases/download/v0.29.0/vllm-0.29.0+cu129-cp38-abi3-manylinux_2_28_x86_64.whl" \
    "torch==2.13.0" "transformers==5.17.0" "numpy==2.3.5" "huggingface_hub==1.31.0" hf_xet==1.6.0 ninja \
    --torch-backend=cu129
  "$HOME/envv/bin/python" -c "import vllm, torch, transformers; print('VLLM', vllm.__version__, torch.__version__, transformers.__version__, torch.cuda.device_count())"
  echo ENV_DONE ;;
models)
  mkdir -p "$HOME/models"
  "$HOME/envv/bin/hf" download tiiuae/Falcon3-7B-Instruct --revision 1e57a0ecd176c7c139f289c60a74e57f887c3dfb \
    --local-dir "$HOME/models/Falcon3-7B-Instruct" --include "*.json" --include "*.jinja" --include "*.txt" \
    --include "tokenizer.model" --include "model*.safetensors"
  for m in Llama-3.1-8B-Instruct Mistral-7B-Instruct-v0.3; do
    [ -f "$HOME/models/$m/config.json" ] || echo "STAGE_FROM_EXPLORER $m"
  done
  echo MODELS_DONE ;;
check)
  "$HOME/envv/bin/python" -I "$HOME/code-v12/jobs/v12_verify.py" --root "$HOME/code-v12" --data "$HOME/data" || exit 1
  for m in Llama-3.1-8B-Instruct Falcon3-7B-Instruct Mistral-7B-Instruct-v0.3; do
    [ -f "$HOME/models/$m/config.json" ] && ls "$HOME/models/$m"/*.safetensors >/dev/null 2>&1 \
      && echo "ok $m" || { echo "MISSING $m"; exit 1; }
  done
  nvidia-smi -L
  echo V12_SETUP_OK ;;
*) echo "env, models or check"; exit 2 ;;
esac
