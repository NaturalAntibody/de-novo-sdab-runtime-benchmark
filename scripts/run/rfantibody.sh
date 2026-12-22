#!/bin/bash
# RFantibody benchmark run (docs/protocol.md §3). tools/RFantibody @ efe4b90 + seed patch (env/rfantibody_patches.diff).
# Run from the repository root on one GPU: CUDA_VISIBLE_DEVICES=<gpu> bash scripts/run/rfantibody.sh <args>
# Usage: bash scripts/run/rfantibody.sh <run_id> <seed> <n_backbones> <seqs_per_backbone> [hotspots=A56] [budget_h]
#   one layout, run once:                      bash scripts/run/rfantibody.sh rfab_20x5_s1001 1001 20 5
#   dry run 1x1:                               bash scripts/run/rfantibody.sh rfab_dry_1x1_s1001 1001 1 1
#   fixed GPU budget:          bash scripts/run/rfantibody.sh rfab_b12h_s1001 1001 10 10 A56 12
#     -> repeats chunks of <n_backbones> x <seqs_per_backbone> (chunk i uses seed <seed>*10+i; the seed patch multiplies by 1e5 and numpy needs < 2^32, so <seed>*10+i must stay < 42949) and starts a new
#        chunk only if elapsed + last chunk's wall time still fits in budget_h. One events.tsv row per finished chunk.
set -uo pipefail
ROOT=${BENCH_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}
[ -f "$ROOT/scripts/bench/lib.sh" ] || { echo "run from the repository root (ROOT=$ROOT)"; exit 2; }
source "$ROOT/env/site.env"
RUN_ID=${1:?run_id}; SEED=${2:?seed}; NB=${3:?n_backbones}; NS=${4:?seqs_per_backbone}; HOTSPOTS=${5:-A56}; BUDGET_H=${6:-}
RFAB="$ROOT/tools/RFantibody"
TARGET="$ROOT/inputs/pdl1_cropped.pdb"
FRAMEWORK="$RFAB/scripts/examples/example_inputs/h-NbBCII10.pdb"
OUT="$ROOT/outputs/$RUN_ID"
[ -e "$OUT" ] && { echo "refusing to overwrite $OUT"; exit 2; }
mkdir -p "$OUT"
source "$ROOT/scripts/bench/lib.sh"
bench_init "$RUN_ID"
echo "seed=$SEED layout=${NB}x${NS} hotspots=$HOTSPOTS budget_h=${BUDGET_H:-none} target=$TARGET framework=$FRAMEWORK out=$OUT" >> "$BENCH_DIR/meta.txt"
EV="$BENCH_DIR/events.tsv"
python3 "$ROOT/scripts/bench/events.py" header > "$EV"
cd "$RFAB"

# run_chunk <chunk_id> <seed> <out_dir> <stage_prefix>: the three timed stages + own filter for one chunk
run_chunk() {
    local cid=$1 seed=$2 o=$3 p=$4
    mkdir -p "$o"
    export RFAB_RUN_SEED=$seed
    bench_stage "${p}rfdiffusion" uv run rfdiffusion --target "$TARGET" --framework "$FRAMEWORK" \
        --output-quiver "$o/1_rfdiffusion.qv" --num-designs "$NB" --design-loops "H1:7,H2:6,H3:5-13" \
        --hotspots "$HOTSPOTS" --diffuser-t 50 --deterministic || return 1
    bench_stage "${p}proteinmpnn" uv run proteinmpnn --input-quiver "$o/1_rfdiffusion.qv" --output-quiver "$o/2_proteinmpnn.qv" \
        --seqs-per-struct "$NS" --temperature 0.2 --deterministic || return 1
    bench_stage "${p}rf2" uv run rf2 --input-quiver "$o/2_proteinmpnn.qv" --output-quiver "$o/3_rf2.qv" \
        --hotspot-show-prop 0.1 --num-recycles 10 --seed "$seed" || return 1
    # own filter (docs/protocol.md §3); counted inside the chunk's time because it is part of producing "accepted"
    uv run qvscorefile "$o/3_rf2.qv" > /dev/null
    python3 "$ROOT/scripts/bench/rfab_filter.py" "$o/3_rf2.sc" > "$o/per_design.tsv" 2> "$o/filter_summary.txt"
    python3 "$ROOT/scripts/bench/events.py" rfab_chunk "$cid" "$o/per_design.tsv" "$NB" >> "$EV"
}

if [ -z "$BUDGET_H" ]; then
    run_chunk c000 "$SEED" "$OUT" "" || exit 1
    cp "$OUT/per_design.tsv" "$OUT/filter_summary.txt" "$BENCH_DIR/"
    echo "n_backbones=$(uv run qvls "$OUT/1_rfdiffusion.qv" | wc -l) n_sequences=$(uv run qvls "$OUT/2_proteinmpnn.qv" | wc -l)" >> "$BENCH_DIR/filter_summary.txt"
    cat "$BENCH_DIR/filter_summary.txt"
    bench_check rfab "$OUT"; exit $?
fi

T0=$(date +%s); BUDGET_S=$(echo "$BUDGET_H * 3600 / 1" | bc); last=0; i=0
while :; do
    el=$(( $(date +%s) - T0 ))
    if [ $(( el + last )) -gt "$BUDGET_S" ]; then
        echo "budget_reached=1 chunks=$i elapsed_s=$el last_chunk_s=$last" >> "$BENCH_DIR/meta.txt"; break
    fi
    cid=$(printf "c%03d" $i); cs=$(date +%s)
    run_chunk "$cid" $(( SEED * 10 + i )) "$OUT/$cid" "${cid}_" || { echo "chunk $cid failed" >> "$BENCH_DIR/meta.txt"; exit 1; }
    last=$(( $(date +%s) - cs )); i=$((i + 1))
done
# merged per-design table for the analysis notebook
awk 'FNR==1 && NR!=1 {next} {print}' "$OUT"/c*/per_design.tsv > "$BENCH_DIR/per_design.tsv"
awk -F'\t' 'NR>1{n++; p+=$NF} END{printf "chunks=%d n=%d n_pass=%d\n", '"$i"', n, p}' "$BENCH_DIR/per_design.tsv" | tee "$BENCH_DIR/filter_summary.txt"
bench_check rfab "$OUT"; exit $?
