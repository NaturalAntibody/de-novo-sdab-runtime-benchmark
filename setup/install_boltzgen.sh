#!/bin/bash
# Install BoltzGen 0.3.2 into the conda env $BG_ENV (env/site.env; default bg) with the exact package versions of the
# benchmark, download its weights to $BENCH_CACHE, check them and validate the design spec.
# Usage (from the repository root, after setup/fetch_tools.sh): bash setup/install_boltzgen.sh    (~10 min + ~8 GB)
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd); cd "$ROOT"
source env/site.env
CONDA_HOOK=$("$CONDA_EXE" shell.bash hook) || { echo "ERROR: cannot run conda ($CONDA_EXE); set CONDA_EXE (env/site.env)"; exit 2; }; eval "$CONDA_HOOK"
[ -d tools/boltzgen ] || { echo "run setup/fetch_tools.sh first (the nanobody scaffold files come from the clone)"; exit 1; }
# Python from conda-forge (the benchmark env took the same Python version from Anaconda's `defaults` channel, whose
# terms of service must be accepted and restrict commercial use; env/bg_conda_env.yml); all packages come from pip.
CH=(--override-channels -c conda-forge)
# never replace an existing environment
if { [[ "$BG_ENV" == */* ]] && [ -e "$BG_ENV" ]; } || conda env list | awk '{print $1}' | grep -qx "$BG_ENV"; then
    echo "conda environment $BG_ENV already exists; set BG_ENV (env/site.env or env/site.local.env) to a new name or path"; exit 1
fi
if [[ "$BG_ENV" == */* ]]; then conda create -y -q "${CH[@]}" -p "$BG_ENV" python=3.12.16; else conda create -y -q "${CH[@]}" -n "$BG_ENV" python=3.12.16; fi
conda activate "$BG_ENV"
pip install -r env/boltzgen_pip_freeze.txt
source env/boltzgen_runtime.env
mkdir -p "$BOLTZGEN_CACHE" "$HF_HOME" "$UV_CACHE_DIR"
boltzgen download all --cache "$BOLTZGEN_CACHE"
# the paths name the Hugging Face revisions the benchmark used: a newer upstream revision fails the check too
(cd "$BOLTZGEN_CACHE" && sha256sum --quiet -c "$ROOT/env/boltzgen_weights_sha256.txt") || { echo "ERROR: BoltzGen weight checksums"; exit 1; }
echo "BoltzGen weights: checksums OK"
CHK=$(mktemp -d)
CUDA_VISIBLE_DEVICES="" boltzgen check inputs/boltzgen_pdl1_vhh.yaml --output "$CHK" --cache "$BOLTZGEN_CACHE" > "$CHK/check.log" 2>&1
# the binding site must be TYR at sequence index 39 (= author residue Tyr56 of inputs/pdl1_cropped.pdb); mmCIF atom_site
# columns: 4 atom name, 6 residue name, 7 chain, 9 sequence index
CIF=$(find "$CHK" -name '*.cif' | head -1)
RES=$(awk '$1=="ATOM" && $4=="CA" && $7=="A" && $9==39 {print $6}' "$CIF")
[ "$RES" = "TYR" ] || { echo "ERROR: residue at index 39 is '$RES', expected TYR (log: $CHK/check.log)"; exit 1; }
echo "design spec OK: binding site index 39 = TYR"
rm -rf "$CHK"
