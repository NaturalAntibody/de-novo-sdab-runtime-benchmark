#!/bin/bash
# Dry runs, one unit per workflow, to check the installation and measure fixed start-up cost (docs/protocol.md §4).
# Seed 1001, run one after another on one GPU (~20 min on an L40S). BoltzGen: an untimed warm-up first (all steps
# once, so no first-run effect is timed), then the timed dry run.
# Usage (repository root): CUDA_VISIBLE_DEVICES=<gpu> bash scripts/run/dryruns.sh     -> logs/<run_id>/ per run
# Run IDs can be changed with PREFIX (e.g. PREFIX=check_ for a re-validation): results go to logs/<PREFIX><run_id>/
set -euo pipefail
: "${CUDA_VISIBLE_DEVICES:?set CUDA_VISIBLE_DEVICES to the GPU to use}"
P=${PREFIX:-}
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
bash scripts/run/mber.sh ${P}mber_dry_s1001 1001 1 100
bash scripts/run/rfantibody.sh ${P}rfab_dry_1x1_s1001 1001 1 1
bash scripts/run/boltzgen.sh ${P}bg_warmup 1 2 1 warmup
bash scripts/run/boltzgen.sh ${P}bg_dry_s1001 1001 1 1
grep -H "check=" logs/${P}mber_dry_s1001/check.txt logs/${P}rfab_dry_1x1_s1001/check.txt logs/${P}bg_dry_s1001/check.txt
