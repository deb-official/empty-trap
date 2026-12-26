#!/bin/bash
# Protocol v11 (DRAFT, not locked): one 8 x A100 80 GB Lambda node, set up before the smoke. Launching the node, and its cost, need the
# author's OK; this script does not launch anything. Run on the node: bash v11-lambda-setup.sh env|models|check
#   env     the environment of protocols v7 to v9 on Lambda (~/envv: python 3.11, vllm 0.29.0+cu129, torch 2.13.0,
#           transformers 5.17.0, numpy 2.3.5, huggingface_hub 1.31.0), as the v7 to v9 nodes had it.
#   models  eight of the ten models v11 can run, each at the revision pinned by the release (src/empty_trap/models.py) or by the
#           earlier protocols (analysis/model_revisions.txt), into ~/models/<name>: weights, configs and tokenizer files only (no
#           original/, metal/ or consolidated copies; no model code). No Hugging Face login. Llama-3.1-8B-Instruct and
#           Mistral-7B-Instruct-v0.3 (gated) are not downloaded: they are copied from Explorer
#           (/scratch/saharoy.d/empty-trap-models/<name>, read only) to ~/models/<name> (the author's OK, 2026-12-20). A model
#           that fails to download is listed in ~/models/FAILED.
#   check   the data files' sha256 (copied to ~/data by hand from the Mac, below), every model folder present, and the two copied
#           models' files against the sha256 protocol v10 printed for them (analysis/v10_N.txt, analysis/v10_screen.txt).
# Data (copied, not downloaded): ~/data/aime_1983_2024.csv (from Explorer /scratch/saharoy.d/empty-trap/data/math/, through the Mac)
# and ~/data/popqa/test.tsv (from the Mac's data/popqa/). Code: ~/code-v11 (layout in jobs/v11-run.sh).
set -u
export PATH=$HOME/.local/bin:$PATH
case ${1:?env, models or check} in
env)
  set -e
  curl -LsSf https://astral.sh/uv/install.sh | sh > /dev/null 2>&1
  uv python install 3.11 > /dev/null 2>&1
  uv venv -q -p 3.11 ~/envv
  uv pip install -q -p ~/envv/bin/python "https://github.com/vllm-project/vllm/releases/download/v0.29.0/vllm-0.29.0+cu129-cp38-abi3-manylinux_2_28_x86_64.whl" \
    "torch==2.13.0" "transformers==5.17.0" "numpy==2.3.5" "huggingface_hub==1.31.0" hf_xet==1.6.0 ninja --torch-backend=cu129
  ~/envv/bin/python -c "import vllm, torch, transformers; print('VLLM', vllm.__version__, torch.__version__, transformers.__version__, torch.cuda.device_count())"
  echo ENV_DONE ;;
models)
  H=~/envv/bin/hf
  mkdir -p ~/models; : > ~/models/FAILED
  while read -r name repo rev; do
    ( $H download "$repo" --revision "$rev" --local-dir ~/models/$name \
        --include "*.json" --include "*.jinja" --include "*.txt" --include "tokenizer.model" --include "model*.safetensors" > ~/models/dl_$name.log 2>&1 \
      || echo "$name $repo $rev" >> ~/models/FAILED ) &
  done <<'EOF'
Qwen3-8B Qwen/Qwen3-8B b968826d9c46dd6066d109eabc6255188de91218
Qwen3-4B Qwen/Qwen3-4B 1cfa9a7208912126459214e8b04321603b3df60c
Qwen3-1.7B Qwen/Qwen3-1.7B 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e
granite-3.3-8b-instruct ibm-granite/granite-3.3-8b-instruct 51dd4bc2ade4059a6bd87649d68aa11e4fb2529b
gpt-oss-20b openai/gpt-oss-20b 6cee5e81ee83917806bbde320786a8fb61efebee
SmolLM3-3B HuggingFaceTB/SmolLM3-3B a07cc9a04f16550a088caea529712d1d335b0ac1
Falcon3-7B-Instruct tiiuae/Falcon3-7B-Instruct 1e57a0ecd176c7c139f289c60a74e57f887c3dfb
OLMo-2-7B-Instruct allenai/OLMo-2-1124-7B-Instruct 470b1fba1ae01581f270116362ee4aa1b97f4c84
EOF
  wait
  du -sh ~/models/*/ ; echo "failed: $(wc -l < ~/models/FAILED)"; echo MODELS_DONE ;;
check)
  sha256sum -c - <<EOF
959358884aa93b30b8d85ecb80fd8b577014498c08f7569faf88f675cc3fb9f4  $HOME/data/aime_1983_2024.csv
9a5227f41bff0e4c331d4a774d946b12f95307892b58f860a9606ef356e6089b  $HOME/data/popqa/test.tsv
EOF
  for m in Qwen3-8B Qwen3-4B Qwen3-1.7B granite-3.3-8b-instruct gpt-oss-20b SmolLM3-3B Falcon3-7B-Instruct Llama-3.1-8B-Instruct \
           OLMo-2-7B-Instruct Mistral-7B-Instruct-v0.3; do
    ls ~/models/$m/*.safetensors ~/models/$m/config.json ~/models/$m/tokenizer_config.json > /dev/null 2>&1 && echo "ok $m" || echo "MISSING $m"
  done
  # the two models copied from Explorer, against protocol v10's printed hashes (Llama: analysis/v10_N.txt; Mistral:
  # analysis/v10_screen.txt); Llama-3.1-8B-Instruct 0e9e39f, Mistral-7B-Instruct-v0.3 c170c70
  (cd ~/models && sha256sum -c - <<'EOF') && echo COPIED_MODELS_OK || echo "COPIED MODELS DIFFER FROM v10"
29e4c210b0d6ac178b16b2a255a568bdb23b581e50ca1ef6a6d071dd85704e6e  Llama-3.1-8B-Instruct/config.json
189fb0c0d7fd8a527db217c0a60a0e013f0394cd8800f9697a666a9e75e5f7fd  Llama-3.1-8B-Instruct/generation_config.json
146776fce3f6db1103aa6f249e65ee5544c5923ce6f971b092eee79aa6e5d37b  Llama-3.1-8B-Instruct/model.safetensors.index.json
177c7b61e616fecb84c17ce0591acb92c6c4d60e9ac5ababfb940ff23bbcd424  Llama-3.1-8B-Instruct/tokenizer_config.json
79e3e522635f3171300913bb421464a87de6222182a0570b9b2ccba2a964b2b4  Llama-3.1-8B-Instruct/tokenizer.json
6f38c73729248f6c127296386e3cdde96e254636cc58b4169d3fd32328d9a8ec  Llama-3.1-8B-Instruct/special_tokens_map.json
2b1879f356aed350030bb40eb45ad362c89d9891096f79a3ab323d3ba5607668  Llama-3.1-8B-Instruct/model-00001-of-00004.safetensors
09d433f650646834a83c580877bd60c6d1f88f7755305c12576b5c7058f9af15  Llama-3.1-8B-Instruct/model-00002-of-00004.safetensors
fc1cdddd6bfa91128d6e94ee73d0ce62bfcdb7af29e978ddcab30c66ae9ea7fa  Llama-3.1-8B-Instruct/model-00003-of-00004.safetensors
92ecfe1a2414458b4821ac8c13cf8cb70aed66b5eea8dc5ad9eeb4ff309d6d7b  Llama-3.1-8B-Instruct/model-00004-of-00004.safetensors
affafc6478ec0fd07a32f0ca57aa2fc57743f4d17d6730f86a96ac24d1507f99  Mistral-7B-Instruct-v0.3/config.json
b4669f1b8f4185324bd9b12a69e85a1ad2289bc48111ef739cfaaea3bba6b0a9  Mistral-7B-Instruct-v0.3/generation_config.json
e489ba553b87cde188d921b1a8283c2e0b9d33d635b88147d96ff0fcd6250016  Mistral-7B-Instruct-v0.3/model.safetensors.index.json
0533dec9cfe319163801b6618d0f3ec9cfa126b6288e3df5deca6e32acb09cd2  Mistral-7B-Instruct-v0.3/tokenizer_config.json
e553af6fff7d7ad76e830608b218c5c0b0822998d5a1a96099a74cd3c1cb1a49  Mistral-7B-Instruct-v0.3/tokenizer.json
6fa06efa2785e450051989a6f8fb4416b10149ded485ddd3f127a40734f5cfd0  Mistral-7B-Instruct-v0.3/special_tokens_map.json
ce6fb6f6f4d0183f4813cbf4ece24109da629a08d4210da46f77e1d8b0bd5c19  Mistral-7B-Instruct-v0.3/model-00001-of-00003.safetensors
8c0e72f148366b6a3709e002a98706a33d31aec8515090c856c95b2044f92ae0  Mistral-7B-Instruct-v0.3/model-00002-of-00003.safetensors
905dd405363e43d95779c1c1155a2dbfd36155914ae95dbd934e12e490cfb4ca  Mistral-7B-Instruct-v0.3/model-00003-of-00003.safetensors
EOF
  ;;
*) echo "env, models or check"; exit 2 ;;
esac
