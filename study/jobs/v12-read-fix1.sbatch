#!/bin/bash
# Protocol v12 fix1, CPU-only reader stages on Explorer. Uses v12-run-fix1.sh so files precede reader options.
#   PART=render sbatch jobs/v12-read-fix1.sbatch                   # tokenizers only, before the lock
#   PART=smoke sbatch jobs/v12-read-fix1.sbatch                    # format only, before the lock
#   PART=screen sbatch jobs/v12-read-fix1.sbatch                   # after the lock; writes admissions
#   PART=audit sbatch jobs/v12-read-fix1.sbatch                    # extracts unreadable replies after judged generation
#   PART=read sbatch jobs/v12-read-fix1.sbatch                     # only after every audit row is labelled
#SBATCH --partition=short --nodes=1 --ntasks=1 --cpus-per-task=2 --mem=32G --time=04:00:00
#SBATCH --job-name=v12read1
#SBATCH --output=/scratch/saharoy.d/empty-trap/v12/logs/%x_%j.log
set -uo pipefail
E=/scratch/saharoy.d/empty-trap/v12
export V12_ROOT=$E V12_CODE=$E/${CODE_DIR:-code} V12_DATA=$E/data
export V12_MODELS=/scratch/saharoy.d/empty-trap-models V12_PY=/projects/MLIRLab/mistill/envs/opd/bin/python
case ${PART:?PART is render, smoke, screen, audit or read} in
  render) bash "$V12_CODE/jobs/v12-run-fix1.sh" render ;;
  smoke) bash "$V12_CODE/jobs/v12-run-fix1.sh" smoke-read ;;
  screen) bash "$V12_CODE/jobs/v12-run-fix1.sh" screen-read ;;
  audit) bash "$V12_CODE/jobs/v12-run-fix1.sh" audit ;;
  read) bash "$V12_CODE/jobs/v12-run-fix1.sh" read ;;
  *) echo "unknown PART $PART"; exit 2 ;;
esac
