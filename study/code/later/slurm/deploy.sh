#!/bin/bash
# Copies src/ and slurm/ to <host>:<folder>/<code id>, so that runs of different versions never share files.
#   slurm/deploy.sh <host> <folder>
set -euo pipefail
cd "$(dirname "$0")/.."
id=$(PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -c 'import empty_trap; print(empty_trap.code_id())')
tar --exclude='__pycache__' -czf - src slurm | ssh -o BatchMode=yes "$1" "mkdir -p '$2/$id/logs' && tar -xzf - -C '$2/$id'"
echo "$2/$id"
