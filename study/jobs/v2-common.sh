# Protocol v2 (draft 6.6), sourced by the judged job scripts v2.sh, v2-score.sh and v2-whole.sh (section 14, item
# 9c; the check of draft 6.5, finding 2). Every setting comes from one lock file of the notes checkout: the judged
# runs read lock/v2-lock.json, committed with the lock; the rehearsal reads lock/v2-rehearsal.json with the same
# scripts; the screen (section 4), before the lock, reads lock/v2-screen.json (v2-screen.sh).
# Before any job runs, it checks:
#   - NOTES is a checkout with no change to a tracked file, and the lock file is tracked at its HEAD. For a judged
#     lock file the runs' --lock is that HEAD, the lock commit's full hash; for the rehearsal's it is "rehearsal";
#   - CODE is the code repository's checkout at the lock file's code_commit, with no change to a tracked file;
#   - the environment's Python version, vLLM version and package list (sha256 of the
#     installed distributions' name==version lines from importlib.metadata, sorted bytewise) are the lock
#     file's; the model folder's config.json has the lock file's sha256; the data files have the lock file's sha256s.
# Usage (by the scripts): . $NOTES/local/icml2027/jobs/v2-common.sh LOCKFILE KIND MODEL [POOL ARM], with LOCKFILE
# relative to $NOTES/local/icml2027 (lock/v2-lock.json), KIND run, score, whole or screen. Sets LOCK, OUTDIR, PY and the
# lock file's settings (jobs/v2_lock.py env).
die() { echo "$*"; exit 3; }
R=/scratch/saharoy_d_neu/empty-trap/icml
E=/work/neu/p2026_0105_neu/mistill/envs/opd
PY="$E/bin/python -I -B"
[ -n "${NOTES:-}" ] || die "NOTES (the notes checkout of the lock commit) is not set"
[ -n "${CODE:-}" ] || die "CODE (the code checkout at the lock file's code_commit) is not set"
N6=$NOTES/local/icml2027
LF=$N6/$1
[ -f "$LF" ] || die "no lock file $LF"
[ -z "$(git -C "$NOTES" status --porcelain --untracked-files=no)" ] || die "the notes checkout has changes"
git -C "$NOTES" cat-file -e "HEAD:local/icml2027/$1" 2>/dev/null || die "$1 is not tracked at the notes checkout's HEAD"
NOTES_HEAD=$(git -C "$NOTES" rev-parse HEAD)
$PY "$N6/jobs/v2_lock.py" check "$LF" || exit 3
SETTINGS=$($PY "$N6/jobs/v2_lock.py" env "$LF" "${@:2}") || die "the lock file gives no settings for ${*:2}"
eval "$SETTINGS"
case "$LOCK_KIND" in
  judged)
    [ "$NOTES_HEAD" = "${LOCK_COMMIT:-}" ] || die "the notes checkout is at $NOTES_HEAD, not the lock commit ${LOCK_COMMIT:-(not given)}"
    LOCK=$NOTES_HEAD; OUTDIR=$R/runs/v2 ;;
  rehearsal) LOCK=rehearsal; OUTDIR=$R/runs/v2-rehearsal${OUTPUT_TAG:+-$OUTPUT_TAG} ;;
  screen) LOCK=screen-$NOTES_HEAD; OUTDIR=$R/runs/v2screen${OUTPUT_TAG:+-$OUTPUT_TAG} ;;
  *) die "lock kind $LOCK_KIND" ;;
esac
[ "$(git -C "$CODE" rev-parse HEAD)" = "$CODE_COMMIT" ] || die "the code checkout is not at $CODE_COMMIT"
[ -z "$(git -C "$CODE" status --porcelain --untracked-files=no)" ] || die "the code checkout has changes"
v=$($PY -c 'import platform; print(platform.python_version())')
[ "$v" = "$PY_VERSION" ] || die "Python $v is not the lock file's $PY_VERSION"
v=$($PY -c 'import importlib.metadata as m; print(m.version("vllm"))')
[ "$v" = "$ENGINE_VERSION" ] || die "vLLM $v is not the lock file's $ENGINE_VERSION"
# the package list: one "name==version" line per installed distribution, from importlib.metadata (the environment
# has no pip, so `pip freeze` printed nothing and its sha256 was that of an empty list), sorted bytewise
pkgs=$($PY -c 'import importlib.metadata as m; print("\n".join(f"{d.name}=={d.version}" for d in m.distributions()))' | LC_ALL=C sort)
[ "$(printf "%s\n" "$pkgs" | grep -c "^vllm==")" = 1 ] || die "the environment's package list could not be read"
v=$(printf "%s\n" "$pkgs" | sha256sum | cut -c1-64)
[ "$v" = "$ENV_SHA256" ] || die "the environment's package list is not the lock file's"
v=$(sha256sum "$MODEL_DIR/config.json" | cut -c1-64)
[ "$v" = "$MODEL_CONFIG_SHA256" ] || die "$MODEL_DIR/config.json is not the lock file's"
$PY "$N6/jobs/v2_lock.py" verify "$LF" "$R/data" || die "a data file differs from the lock file"
cd "$CODE" || exit 3
export PATH=$E/bin:$PATH PYTHONPATH=src HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export VLLM_LOGGING_LEVEL=WARNING EMPTY_TRAP_DATA=$R/data VLLM_USE_FLASHINFER_SAMPLER=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
if [ -n "$MAX_BATCHED" ]; then export EMPTY_TRAP_MAX_BATCHED=$MAX_BATCHED; else unset EMPTY_TRAP_MAX_BATCHED; fi
mkdir -p "$OUTDIR"
echo "lock $LOCK ($1, sha256 $(sha256sum "$LF" | cut -c1-64)); notes $NOTES_HEAD; code $CODE_COMMIT; vLLM $ENGINE_VERSION"
