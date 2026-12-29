#!/bin/bash
# Install RFantibody (tools/RFantibody) with uv from the locked dependency set, download its weights and check them.
# Set RF2_AB_URL if files.ipd.uw.edu is unreachable (see below).
# Usage (from the repository root, after setup/fetch_tools.sh): bash setup/install_rfantibody.sh     (needs uv; ~5 GB)
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd); cd "$ROOT"
T=tools/RFantibody
[ -d "$T" ] || { echo "run setup/fetch_tools.sh first"; exit 1; }
cp env/rfantibody_uv.lock "$T/uv.lock"
cd "$T"
# Each file is fetched and checked on its own (include/download_weights.sh skips everything if weights/ exists, even
# empty or partial). URLs are tried in order: the official server, then a mirror at a fixed revision where one is known.
# RF2_AB_URL adds a source for RF2_ab.pt, which has no known public mirror.
IPD=https://files.ipd.uw.edu/pub/RFantibody
DL_LOG="$ROOT/logs/install_rfantibody_download.log"
log() { echo "$*" >&2; echo "$(date -Iseconds) $*" >> "$DL_LOG"; }
why() {   # why <curl exit code> <http status>: the failure in words
    case $1 in
        3)  echo "the URL is malformed" ;;
        5|6) echo "host name cannot be resolved (DNS problem, typo in the URL, or no network)" ;;
        7)  echo "server is unreachable (connection refused or no route to it)" ;;
        18) echo "transfer was cut off before the whole file arrived" ;;
        22) case $2 in
                401|403) echo "access denied by the server (HTTP $2)" ;;
                404)     echo "file not found on the server (HTTP 404)" ;;
                429)     echo "too many requests, try again later (HTTP 429)" ;;
                5??)     echo "server error (HTTP $2)" ;;
                *)       echo "server refused the request (HTTP $2)" ;;
            esac ;;
        23) echo "cannot write the file (disk full or no write permission)" ;;
        28) echo "timed out: server is unreachable or the transfer stalled" ;;
        35|60) echo "secure (TLS) connection failed (certificate problem, or a proxy in the way)" ;;
        37) echo "local file cannot be read (missing or no permission)" ;;
        56) echo "connection was reset during the transfer" ;;
        *)  echo "download failed" ;;
    esac
}
fetch() {   # fetch <file> <url...>: weights/<file> is only ever a file that matches its checksum
    local f="weights/$1" want url rc code got err progress=-sS
    want=$(awk -v f="weights/$1" '$2==f{print $1}' "$ROOT/env/rfantibody_weights_md5.txt"); shift
    [ -n "$want" ] || { log "ERROR: $f: no checksum in env/rfantibody_weights_md5.txt"; return 1; }
    md5of() { md5sum < "$1" | cut -d' ' -f1; }
    if [ -f "$f" ]; then
        [ "$(md5of "$f")" = "$want" ] && { echo "$f: present"; return; }
        log "WARNING: $f exists but its checksum is wrong (incomplete or different file); downloading again"
    fi
    [ -t 2 ] && progress=-S     # progress meter only on a terminal
    err=$(mktemp)
    for url in "$@"; do
        [ -n "$url" ] || continue
        echo "$f: downloading $url"
        rc=0
        if [ -t 2 ]; then   # keep the meter visible; curl's own error line goes to the terminal
            code=$(curl -fL $progress --connect-timeout 20 --speed-limit 1000 --speed-time 60 --retry 2 -o "$f.part" -w '%{http_code}' "$url") || rc=$?
        else
            code=$(curl -fL $progress --connect-timeout 20 --speed-limit 1000 --speed-time 60 --retry 2 -o "$f.part" -w '%{http_code}' "$url" 2>"$err") || rc=$?
        fi
        if [ $rc -ne 0 ]; then
            log "ERROR: $f: $(why $rc "$code") [curl $rc] <$url>"
            [ -s "$err" ] && sed 's/^/    /' "$err" | tee -a "$DL_LOG" >&2
        elif got=$(md5of "$f.part") && [ "$got" != "$want" ]; then
            log "ERROR: $f: downloaded, but checksum is wrong (got $got, expected $want): not the benchmark's file, or an error page <$url>"
        else
            mv "$f.part" "$f"; rm -f "$err"; echo "$f: OK"; return
        fi
        rm -f "$f.part"
    done
    rm -f "$err"
    log "ERROR: $f: no source worked"
    return 1
}
for c in curl md5sum; do command -v $c >/dev/null || { echo "ERROR: $c is not installed"; exit 1; }; done
mkdir -p "$ROOT/logs"
mkdir -p weights
failed=0
fetch RFdiffusion_Ab.pt "$IPD/RFdiffusion_Ab.pt" \
    https://huggingface.co/datasets/LevinHarness/rfantibody-assets/resolve/8a99f22f588eb78da47d28ff577fe336bbfded01/models/RFdiffusion_Ab.pt || failed=1
fetch ProteinMPNN_v48_noise_0.2.pt "$IPD/ProteinMPNN_v48_noise_0.2.pt" \
    https://github.com/dauparas/ProteinMPNN/raw/8907e6671bfbfc92303b5f79c4b5e6ce47cdef57/vanilla_model_weights/v_48_020.pt || failed=1
fetch RF2_ab.pt "$IPD/RF2_ab.pt" "${RF2_AB_URL:-}" || failed=1
if [ $failed -ne 0 ]; then
    echo "ERROR: RFantibody weights are incomplete; see the messages above (also in $DL_LOG)." >&2
    echo "       Put the missing file in $PWD/weights/ by hand, or (RF2_ab.pt) set RF2_AB_URL, then run this script again." >&2
    exit 1
fi
echo "RFantibody weights: checksums OK"
uv sync --frozen
uv run python -c "import torch, dgl; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'dgl', dgl.__version__)"
