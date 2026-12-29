#!/bin/bash
# Shared timing instrumentation for all benchmark runs (docs/protocol.md §4).
# Source it from a run script (scripts/run/), then:
#   bench_init <run_id>                  # creates logs/<run_id>/, writes meta.txt, starts GPU sampling (1 s)
#   bench_stage <stage> <cmd...>         # runs cmd under /usr/bin/time -v, logs stdout+stderr, appends a timing.tsv row
#   bench_check <mber|rfab|bg> <out_dir> # end-of-job consistency check (check_run.py) -> check.txt + meta.txt; rc 3 on mismatch
#   bench_finish                         # stops GPU sampling, writes gpu_summary.txt and end-of-run metadata
# Outputs in logs/<run_id>/:
#   meta.txt           host, CPUs available, GPU (index/uuid/name), other processes on that GPU, tool commits, env vars
#   timing.tsv         run_id stage start_iso end_iso start_epoch end_epoch wall_s exit_code max_rss_kb
#   <stage>.log        stdout+stderr of the stage
#   <stage>.time       /usr/bin/time -v report
#   gpu.csv            nvidia-smi samples (timestamp, memory.used MiB, utilization.gpu %)
#   gpu_summary.txt    peak memory, mean utilization
# GPU: the first device in CUDA_VISIBLE_DEVICES, which must be set (one GPU per run).

# timings are written and parsed with "." as the decimal separator, whatever the user's locale
export LC_NUMERIC=C

BENCH_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

_bench_gpu_index() {
    echo "${CUDA_VISIBLE_DEVICES:?set CUDA_VISIBLE_DEVICES to the GPU to use}" | cut -d, -f1
}

bench_init() {
    BENCH_RUN_ID="$1"
    BENCH_DIR="$BENCH_ROOT/logs/$BENCH_RUN_ID"
    mkdir -p "$BENCH_DIR"
    BENCH_GPU="$(_bench_gpu_index)"
    {
        echo "run_id=$BENCH_RUN_ID"
        echo "start=$(date -Iseconds)"
        echo "host=$(hostname)"
        echo "cuda_visible_devices=${CUDA_VISIBLE_DEVICES:-unset}"
        echo "cpus=$(nproc)"
        echo "## GPU"
        nvidia-smi -i "$BENCH_GPU" --query-gpu=index,uuid,name,driver_version,memory.total,memory.used,utilization.gpu --format=csv
        echo "## compute processes on this GPU at start (should be none besides ours)"
        local uuid; uuid=$(nvidia-smi -i "$BENCH_GPU" --query-gpu=uuid --format=csv,noheader)
        nvidia-smi --query-compute-apps=gpu_uuid,pid,used_memory,name --format=csv,noheader | grep "$uuid" \
            | while IFS=, read -r _ pid mem name; do echo "pid=$pid mem=$mem user=$(ps -o user= -p $pid 2>/dev/null) cmd=$name"; done
        echo "## uptime"; uptime
        echo "## tool commits"
        for t in mber-open RFantibody boltzgen; do
            [ -d "$BENCH_ROOT/tools/$t/.git" ] && echo "$t $(git -C "$BENCH_ROOT/tools/$t" rev-parse HEAD) dirty=$(git -C "$BENCH_ROOT/tools/$t" status --porcelain -uno | wc -l)"
        done
        echo "## env"
        echo "conda_env=${CONDA_DEFAULT_ENV:-none}"
        env | grep -E "^(XLA_|JAX_|HF_|UV_CACHE|BOLTZGEN|PROTENIX|PYTHONHASHSEED|CUDA_|TORCH|OMP_)" | sort
    } > "$BENCH_DIR/meta.txt" 2>&1
    printf "run_id\tstage\tstart_iso\tend_iso\tstart_epoch\tend_epoch\twall_s\texit_code\tmax_rss_kb\n" > "$BENCH_DIR/timing.tsv"
    nvidia-smi -i "$BENCH_GPU" --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,nounits -l 1 > "$BENCH_DIR/gpu.csv" &
    BENCH_GPU_PID=$!
    trap 'bench_finish' EXIT
    echo "[bench] run $BENCH_RUN_ID on GPU $BENCH_GPU -> $BENCH_DIR"
}

bench_stage() {
    local stage="$1"; shift
    local s_iso s_ep e_iso e_ep rc rss
    s_iso=$(date -Iseconds); s_ep=$(date +%s.%N)
    echo "[bench] $(date -Iseconds) START $stage: $*"
    /usr/bin/time -v -o "$BENCH_DIR/$stage.time" "$@" > "$BENCH_DIR/$stage.log" 2>&1
    rc=$?
    e_iso=$(date -Iseconds); e_ep=$(date +%s.%N)
    rss=$(awk -F: '/Maximum resident set size/{gsub(/ /,"",$2); print $2}' "$BENCH_DIR/$stage.time" 2>/dev/null)
    printf "%s\t%s\t%s\t%s\t%s\t%s\t%.3f\t%s\t%s\n" "$BENCH_RUN_ID" "$stage" "$s_iso" "$e_iso" "$s_ep" "$e_ep" \
        "$(echo "$e_ep - $s_ep" | bc)" "$rc" "${rss:-NA}" >> "$BENCH_DIR/timing.tsv"
    echo "[bench] $(date -Iseconds) END $stage rc=$rc wall=$(echo "$e_ep - $s_ep" | bc)s"
    return $rc
}

BENCH_LIB_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
bench_check() {
    local res rc
    res=$(python3 "$BENCH_LIB_DIR/check_run.py" "$1" "$BENCH_DIR" "$2"); rc=$?
    echo "$res" >> "$BENCH_DIR/meta.txt"; echo "[bench] $res"
    return $rc
}

bench_finish() {
    [ -n "${BENCH_FINISHED:-}" ] && return; BENCH_FINISHED=1
    [ -n "${BENCH_GPU_PID:-}" ] && kill "$BENCH_GPU_PID" 2>/dev/null
    awk -F', ' 'NR>1{m=$2+0; u=$3+0; n++; su+=u; if(m>mx)mx=m} END{printf "samples=%d peak_mem_mib=%d mean_util_pct=%.1f\n", n, mx, (n?su/n:0)}' \
        "$BENCH_DIR/gpu.csv" > "$BENCH_DIR/gpu_summary.txt"
    { echo "end=$(date -Iseconds)"; echo "## uptime at end"; uptime
      echo "## compute processes on GPU $BENCH_GPU at end"
      nvidia-smi --query-compute-apps=gpu_uuid,pid,used_memory,name --format=csv,noheader \
        | grep "$(nvidia-smi -i "$BENCH_GPU" --query-gpu=uuid --format=csv,noheader)"; } >> "$BENCH_DIR/meta.txt" 2>&1
    echo "[bench] finished $BENCH_RUN_ID: $(cat "$BENCH_DIR/gpu_summary.txt")"
}
