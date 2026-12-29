#!/bin/bash
# BoltzGen benchmark run (docs/protocol.md §3): boltzgen (pip, env bg), protocol nanobody-anything, inputs/boltzgen_pdl1_vhh.yaml.
# Each pipeline step is a separate timed stage. nanobody-anything has no design_folding; affinity must not run.
# Run from the repository root on one GPU: CUDA_VISIBLE_DEVICES=<gpu> bash scripts/run/boltzgen.sh <args>
# Usage: bash scripts/run/boltzgen.sh <run_id> <seed> <num_designs> <budget> [mode=timed|warmup] [budget_h]
#   warmup (untimed, all steps once):                                 bash scripts/run/boltzgen.sh bg_warmup 1 2 1 warmup
#   dry run:                                                           bash scripts/run/boltzgen.sh bg_dry_s1001 1001 1 1
#   fixed GPU budget: bash scripts/run/boltzgen.sh bg_b12h_s1001 1001 50 10 timed 12
#     -> repeats chunks of <num_designs> (chunk i in outputs/<run_id>/c<i>, BENCH_SEED=<seed>*1000+i), starting a new
#        chunk only if elapsed + last chunk's wall time fits in budget_h. "accepted" = pass_filters (before diversity
#        selection, docs/protocol.md §3); <budget> only sets each chunk's final diversity pick. One events.tsv row per chunk.
set -uo pipefail
ROOT=${BENCH_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}
[ -f "$ROOT/scripts/bench/lib.sh" ] || { echo "run from the repository root (ROOT=$ROOT)"; exit 2; }
source "$ROOT/env/site.env"
RUN_ID=${1:?run_id}; SEED=${2:?seed}; N=${3:?num_designs}; BUDGET=${4:?budget}; MODE=${5:-timed}; BUDGET_H=${6:-}
cd "$ROOT"
CONDA_HOOK=$("$CONDA_EXE" shell.bash hook) || { echo "ERROR: cannot run conda ($CONDA_EXE); set CONDA_EXE (env/site.env)"; exit 2; }; eval "$CONDA_HOOK"
conda activate "$BG_ENV" || exit 2
source env/boltzgen_runtime.env
export BENCH_SEED=$SEED PYTHONPATH="$ROOT/scripts/bench/seed_site${PYTHONPATH:+:$PYTHONPATH}"
OUT="$ROOT/outputs/$RUN_ID"
[ -e "$OUT" ] && { echo "refusing to overwrite $OUT"; exit 2; }
common() { echo inputs/boltzgen_pdl1_vhh.yaml --output "$1" --protocol nanobody-anything --num_designs "$N" --budget "$BUDGET" --cache "$BOLTZGEN_CACHE" --devices 1; }
COMMON=(inputs/boltzgen_pdl1_vhh.yaml --output "$OUT" --protocol nanobody-anything --num_designs "$N" --budget "$BUDGET"
        --cache "$BOLTZGEN_CACHE" --devices 1)
source scripts/bench/lib.sh
bench_init "$RUN_ID"
echo "seed=$SEED num_designs=$N budget=$BUDGET mode=$MODE budget_h=${BUDGET_H:-none} boltzgen=$(pip show boltzgen 2>/dev/null | awk '/^Version/{print $2}') out=$OUT" >> "$BENCH_DIR/meta.txt"
if [ "$MODE" = warmup ]; then
    bench_stage warmup_all boltzgen run "${COMMON[@]}"; exit $?
fi
EV="$BENCH_DIR/events.tsv"
python3 scripts/bench/events.py header > "$EV"
STEPS=(design inverse_folding folding analysis filtering)
if [ -z "$BUDGET_H" ]; then
    for step in "${STEPS[@]}"; do
        bench_stage "$step" boltzgen run "${COMMON[@]}" --steps "$step" || exit 1
    done
    python3 scripts/bench/events.py bg_chunk c000 "$OUT" "$N" >> "$EV"
else
    T0=$(date +%s); BUDGET_S=$(echo "$BUDGET_H * 3600 / 1" | bc); last=0; i=0
    while :; do
        el=$(( $(date +%s) - T0 ))
        if [ $(( el + last )) -gt "$BUDGET_S" ]; then
            echo "budget_reached=1 chunks=$i elapsed_s=$el last_chunk_s=$last" >> "$BENCH_DIR/meta.txt"; break
        fi
        cid=$(printf "c%03d" $i); cs=$(date +%s)
        export BENCH_SEED=$(( SEED * 1000 + i ))
        for step in "${STEPS[@]}"; do
            bench_stage "${cid}_$step" boltzgen run $(common "$OUT/$cid") --steps "$step" \
                || { echo "chunk $cid failed at $step" >> "$BENCH_DIR/meta.txt"; exit 1; }
        done
        python3 scripts/bench/events.py bg_chunk "$cid" "$OUT/$cid" "$N" >> "$EV"
        last=$(( $(date +%s) - cs )); i=$((i + 1))
    done
fi
# Record which steps the protocol would run (affinity must be absent for nanobody-anything)
grep -h -i -E "affinity|design_folding|Running step|steps" "$BENCH_DIR"/*.log | sort | uniq -c | head -20 > "$BENCH_DIR/steps_check.txt"
ls -R "$OUT" | head -200 > "$BENCH_DIR/output_listing.txt" || true
bench_check bg "$OUT"; exit $?
