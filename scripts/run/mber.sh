#!/bin/bash
# mBER benchmark run (pinned: tools/mber-open @ 031d54f, conda env mber).
# Run from the repository root on one GPU: CUDA_VISIBLE_DEVICES=<gpu> bash scripts/run/mber.sh <args>
# Usage: bash scripts/run/mber.sh <run_id> <seed> [max_trajectories=10000] [num_accepted=100] [budget_h]
#   dry run (startup + 1 trajectory): bash scripts/run/mber.sh mber_dry_s1001 1001 1 100
#   fixed GPU budget: bash scripts/run/mber.sh mber_b12h_s1001 1001 10000 1000000 12
#     -> num_accepted is set out of reach; the run is stopped (SIGTERM) after budget_h. The unfinished trajectory
#        is lost and its time still counts; events.tsv lists only finished trajectories.
set -uo pipefail
ROOT=${BENCH_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}
[ -f "$ROOT/scripts/bench/lib.sh" ] || { echo "run from the repository root (ROOT=$ROOT)"; exit 2; }
source "$ROOT/env/site.env"
RUN_ID=${1:?run_id}; SEED=${2:?seed}; MAX_TRAJ=${3:-10000}; NUM_ACC=${4:-100}; BUDGET_H=${5:-}
cd "$ROOT"
CONDA_HOOK=$("$CONDA_EXE" shell.bash hook) || { echo "ERROR: cannot run conda ($CONDA_EXE); set CONDA_EXE (env/site.env)"; exit 2; }; eval "$CONDA_HOOK"
conda activate "$MBER_ENV" || exit 2
source env/mber_runtime.env
export PYTHONHASHSEED=$SEED
source scripts/bench/lib.sh
bench_init "$RUN_ID"
OUT="$ROOT/outputs/$RUN_ID"
[ -e "$OUT" ] && { echo "refusing to overwrite $OUT (mBER would resume)"; exit 2; }
sed -e "s#__ROOT__#$ROOT#" -e "s#__OUT__#$OUT#" -e "s#__NUM_ACCEPTED__#$NUM_ACC#" -e "s#__MAX_TRAJ__#$MAX_TRAJ#" configs/mber_pdl1.yml > "$BENCH_DIR/settings.yml"
echo "seed=$SEED max_traj=$MAX_TRAJ num_accepted=$NUM_ACC budget_h=${BUDGET_H:-none} out=$OUT" >> "$BENCH_DIR/meta.txt"
TIMEOUT=()
[ -n "$BUDGET_H" ] && TIMEOUT=(timeout --signal=TERM --kill-after=60 "$(echo "$BUDGET_H * 3600 / 1" | bc)")
bench_stage mber "${TIMEOUT[@]}" python scripts/bench/mber_seeded.py --seed "$SEED" --settings "$BENCH_DIR/settings.yml"
rc=$?; [ $rc -eq 124 ] && echo "budget_reached=1 (timeout rc=124)" >> "$BENCH_DIR/meta.txt"
python3 scripts/bench/parse_mber_log.py "$BENCH_DIR/mber.log" "$OUT" > "$BENCH_DIR/per_trajectory.tsv"
cp "$OUT/accepted.csv" "$BENCH_DIR/" 2>/dev/null
{ python3 scripts/bench/events.py header; python3 scripts/bench/events.py mber "$OUT" "$BENCH_DIR/per_trajectory.tsv"; } > "$BENCH_DIR/events.tsv"
grep -a "Accepted designs:" "$BENCH_DIR/mber.log" | tail -1 || true
bench_check mber "$OUT"; crc=$?
# job exit status: the tool's rc if it failed; else 3 if the consistency check failed; else 0 (normal finish or budget stop, rc 124)
{ [ $rc -eq 0 ] || [ $rc -eq 124 ]; } || exit $rc
exit $crc
