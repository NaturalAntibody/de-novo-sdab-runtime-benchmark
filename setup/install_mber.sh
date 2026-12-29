#!/bin/bash
# Install mBER (tools/mber-open) into the conda env $MBER_ENV (env/site.env; default mber) with the exact package
# versions of the benchmark, download its weights to ~/.mber and check them. See docs/mber_version.md.
# Usage (from the repository root, after setup/fetch_tools.sh): bash setup/install_mber.sh       (~15 min + ~10 GB download)
#
# The environment is rebuilt from the benchmark's export (env/mber_conda_env.yml):
#   - conda packages at their exact version and build, from conda-forge and bioconda only (none came from Anaconda's
#     `defaults` channel, whose terms of service must be accepted and restrict commercial use);
#   - pip packages at their exact versions, except mber / mber-protocols (not on PyPI: installed from the clone);
#   - ColabDesign (installed from git; the export lists it as 1.1.3, which is not on PyPI) at the commit in
#     env/mber_pip_freeze.txt.
# At the end the environment's `pip freeze` is compared with env/mber_pip_freeze.txt.
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd); cd "$ROOT"
source env/site.env
CONDA_HOOK=$("$CONDA_EXE" shell.bash hook) || { echo "ERROR: cannot run conda ($CONDA_EXE); set CONDA_EXE (env/site.env)"; exit 2; }; eval "$CONDA_HOOK"
T=tools/mber-open
[ -d "$T" ] || { echo "run setup/fetch_tools.sh first"; exit 1; }
W=$(mktemp -d)
Y=env/mber_conda_env.yml
awk '/^dependencies:/{p=1; next} /^  - pip:/{exit} p && /^  - /{print $2}' "$Y" > "$W/conda_specs.txt"
awk '/^  - pip:/{p=1; next} p && /^      - /{print $2}' "$Y" | grep -vE '^(mber|mber-protocols|colabdesign)==' > "$W/pip_reqs.txt"
grep '^colabdesign @ ' env/mber_pip_freeze.txt > "$W/pip_git.txt"
echo "conda packages: $(wc -l < "$W/conda_specs.txt"), pip packages: $(wc -l < "$W/pip_reqs.txt") + ColabDesign + mber"

# never replace an existing environment (mber-open's own instructions also create one named "mber")
if { [[ "$MBER_ENV" == */* ]] && [ -e "$MBER_ENV" ]; } || conda env list | awk '{print $1}' | grep -qx "$MBER_ENV"; then
    echo "conda environment $MBER_ENV already exists; set MBER_ENV (env/site.env or env/site.local.env) to a new name or path"; exit 1
fi
CH=(--override-channels -c conda-forge -c bioconda)
if [[ "$MBER_ENV" == */* ]]; then conda create -y -q "${CH[@]}" -p "$MBER_ENV" --file "$W/conda_specs.txt"
else conda create -y -q "${CH[@]}" -n "$MBER_ENV" --file "$W/conda_specs.txt"; fi
conda activate "$MBER_ENV"
pip install --no-deps -r "$W/pip_reqs.txt"
pip install --no-deps -r "$W/pip_git.txt"
pip install --no-deps -e "$T" -e "$T/protocols"

# compare with the benchmark environment (names and versions; local build paths and editable locations ignored)
norm() { sed -E 's/ @ file:.*//; s/^-e git\+.*#egg=([A-Za-z0-9_.-]+).*/\1 (editable)/; s/^-e .*/(editable)/' "$1" \
         | grep -v '(editable)' | tr 'A-Z_' 'a-z-' | sort; }
pip freeze > "$W/freeze_now.txt"
if diff <(norm env/mber_pip_freeze.txt) <(norm "$W/freeze_now.txt") > "$W/freeze.diff"; then
    echo "pip freeze: identical to env/mber_pip_freeze.txt"
else
    echo "pip freeze differs from env/mber_pip_freeze.txt (< benchmark, > this install):"; cat "$W/freeze.diff"
fi

# weights: AlphaFold2/AF-Multimer params, NanoBodyBuilder2, ESM2 (must run inside the env: ESM2 is fetched with transformers)
(cd "$T" && bash download_weights.sh)
(cd ~/.mber && md5sum --quiet -c "$ROOT/env/mber_weights_md5.txt") || { echo "ERROR: mBER weight checksums"; exit 1; }
echo "mBER weights: checksums OK"
python -c "import mber, jax, torch, openmm; print('mber OK; jax', jax.__version__, 'torch', torch.__version__, 'openmm', openmm.__version__)"
rm -rf "$W"
