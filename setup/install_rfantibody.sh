#!/bin/bash
# Install RFantibody (tools/RFantibody) with uv from the locked dependency set, download its weights and check them.
# Usage (from the repository root, after setup/fetch_tools.sh): bash setup/install_rfantibody.sh     (needs uv; ~5 GB)
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd); cd "$ROOT"
T=tools/RFantibody
[ -d "$T" ] || { echo "run setup/fetch_tools.sh first"; exit 1; }
cp env/rfantibody_uv.lock "$T/uv.lock"
cd "$T"
bash include/download_weights.sh                # files.ipd.uw.edu (+ one Zenodo file not used here)
md5sum --quiet -c "$ROOT/env/rfantibody_weights_md5.txt" || { echo "ERROR: RFantibody weight checksums"; exit 1; }
echo "RFantibody weights: checksums OK"
uv sync --frozen
uv run python -c "import torch, dgl; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'dgl', dgl.__version__)"
