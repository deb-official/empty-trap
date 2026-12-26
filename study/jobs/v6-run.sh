#!/bin/bash
# Protocol v6's queue worker (usage: v6-run.sh GPU): takes the next unclaimed run of parts R and U (jobs/v6r.tsv, v6u.tsv), largest
# models first, and runs it with the release's slurm/runs.sbatch. Claims are folders in ~/v6runs/.claims, so workers never share a run.
G=$1 C=$HOME/code-v6 O=$HOME/v6runs
mkdir -p $O/.claims $HOME/v6-logs
export CUDA_VISIBLE_DEVICES=$G
for tag in 4B SmolLM3 '1\.7B' '0\.6B'; do  # dots escaped for grep
  for list in v6r.tsv v6u.tsv; do
    grep -P "^${tag}_" $C/$list | while IFS=$'\t' read -r name rest; do
      mkdir $O/.claims/$name 2>/dev/null || continue
      printf '%s\t%s\n' "$name" "$rest" > /tmp/v6.$name.tsv
      (cd $C && PYTHON=$HOME/env/bin/python ONLY="$name" RUNS=/tmp/v6.$name.tsv OUT=$O bash slurm/runs.sbatch) > $HOME/v6-logs/$name.log 2>&1 || echo "FAILED $name"
    done
  done
done
echo "[$(date +%T)] ALL_DONE GPU $G"
