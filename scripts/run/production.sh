#!/bin/bash
# Production runs, fixed GPU budget (docs/protocol.md §5): one run per workflow x seed (3 x 3 = 9 runs), each on one
# GPU of its own for BUDGET_H hours plus up to ~1 h for start-up, the last unit and post-processing.
# Prints the 9 commands; run each on a free GPU (in parallel on several GPUs, or one after another), e.g. with
# CUDA_VISIBLE_DEVICES=0 in front.
#
#   bash scripts/run/production.sh                         # defaults: BUDGET_H=8, BG_N=50, seeds 1001 2002 3003
#   BUDGET_H=4 bash scripts/run/production.sh              # other budget
#   TOOLS="mber" SEEDS="1001" bash scripts/run/production.sh   # a subset
#
# Settings (defaults = the published production runs): RFantibody chunk = RFAB_NB x RFAB_NS; BoltzGen chunk = BG_N designs.
set -euo pipefail
BUDGET_H=${BUDGET_H:-8}
SEEDS=${SEEDS:-"1001 2002 3003"}          # docs/protocol.md §3
TOOLS=${TOOLS:-"mber rfab bg"}
RFAB_NB=${RFAB_NB:-10}; RFAB_NS=${RFAB_NS:-10}
BG_N=${BG_N:-50}; BG_BUDGET=${BG_BUDGET:-10}
B=b${BUDGET_H}h
for seed in $SEEDS; do
  for t in $TOOLS; do
    case $t in
      mber) echo "bash scripts/run/mber.sh mber_${B}_s$seed $seed 10000 1000000 $BUDGET_H" ;;
      rfab) echo "bash scripts/run/rfantibody.sh rfab_${RFAB_NB}x${RFAB_NS}_${B}_s$seed $seed $RFAB_NB $RFAB_NS A56 $BUDGET_H" ;;
      bg)   echo "bash scripts/run/boltzgen.sh bg_n${BG_N}_${B}_s$seed $seed $BG_N $BG_BUDGET timed $BUDGET_H" ;;
      *) echo "unknown tool $t" >&2; exit 1 ;;
    esac
  done
done
