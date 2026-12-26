#!/bin/sh
# Weights of the eight screen candidates (round 5 synthesis, section 6; approved by the author 2026-12-13), each
# pinned to the commit its tokenizer was measured at (analysis/tok_digits.txt). Runs on AICR's login node: the compute
# nodes have no internet. Top-level files only: no gpt-oss original/ or metal/ copies, no EXAONE assets, and no .py
# file from any repository (no model code is run; vLLM has its own implementation of every architecture here).
# Xet is off, as for Qwen3-32B. IPv4 only, through hf4.py: the login node's IPv6 has no route out and the client
# stalled on it (15:00-15:04 EST, first attempt, stopped). One line per model to dl8.log; each download's own
# output to dl_<name>.log. A folder with .dl8_done is skipped; any other folder is resumed.
set -u
export HF_HUB_DISABLE_XET=1
PY=/work/neu/p2026_0105_neu/mistill/envs/opd/bin/python3
D=/scratch/saharoy_d_neu/empty-trap/models
cd "$D" || exit 1
while read -r name repo sha; do
  [ -z "$name" ] && continue
  if [ -e "$D/$name/.dl8_done" ]; then echo "SKIP_DONE $name"; continue; fi
  echo "DL_START $name $repo $sha $(date +%H:%M:%S)"
  "$PY" -I "$D/hf4.py" "$repo" "$sha" "$D/$name" > "$D/dl_$name.log" 2>&1 < /dev/null
  rc=$?
  [ $rc -eq 0 ] && date +%Y-%m-%dT%H:%M:%S > "$D/$name/.dl8_done"
  echo "DL_END $name rc=$rc $(du -sh "$D/$name" 2>/dev/null | cut -f1) $(date +%H:%M:%S)"
done <<EOF
gpt-oss-20b openai/gpt-oss-20b 6cee5e81ee83917806bbde320786a8fb61efebee
AFM-4.5B arcee-ai/AFM-4.5B e84d19711eca5817c1608cb344d931bf05c966dd
GLM-4-9B-0414 zai-org/GLM-4-9B-0414 645b8482494e31b6b752272bf7f7f273ef0f3caf
marin-8b-instruct marin-community/marin-8b-instruct 0378f9c932bd64ca189d2f2ca5bd2fb076cba61d
LFM2-2.6B LiquidAI/LFM2-2.6B 36ed799f7024ef169ba92ffe184821835e15cc66
granite-3.3-8b-instruct ibm-granite/granite-3.3-8b-instruct 51dd4bc2ade4059a6bd87649d68aa11e4fb2529b
EXAONE-3.5-7.8B-Instruct LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct 553ea250b9a5317231459279d5847d6cf955b9aa
phi-4 microsoft/phi-4 2db69c1c3e91a05d2c64a3185acfbaf36f744e25
EOF
echo "ALL_DONE $(date +%H:%M:%S)"
