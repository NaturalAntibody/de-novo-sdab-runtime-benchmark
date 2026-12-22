"""Build results/ (the published per-run results) from the raw run directories in logs/.

Copies the measurements only (timing, events, GPU trace, checks, per-unit tables and the table of all designs) and
leaves everything else in logs/ and outputs/ (console logs, structures, raw outputs, meta.txt): the repository stays a
few MB and a rerun regenerates the rest. From meta.txt it keeps only run.txt: start and end of the run, seed, budget
and the run's parameters (RUN_KEYS); host, GPU, environment and paths are left out. While copying it replaces the
repository path with <repo>, home directories with <home> and the host name with node01 (SUBS; site-specific
extras can be added). The 1 s GPU trace is gzipped (gpu.csv.gz).

Usage (from the repository root, after scripts/bench/collect_designs.py has run for each run):
    python3 scripts/bench/build_results.py [--runs '*_b8h_s*'] [--out results]
"""
import argparse
import gzip
import re
import shutil
import socket
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN_TOP = ["timing.tsv", "events.tsv", "gpu_summary.txt", "check.txt", "designs.tsv",
           "per_trajectory.tsv", "settings.yml", "filter_summary.txt", "steps_check.txt"]
HOST = socket.gethostname().split(".")[0]
SUBS = [
    (re.compile(re.escape(str(ROOT))), "<repo>"),
    (re.compile(r"/home/[A-Za-z0-9._-]+"), "<home>"),
    (re.compile(re.escape(HOST)), "node01"),
]
# meta.txt keys copied to run.txt (first occurrence of each, in this order)
RUN_KEYS = ["run_id", "start", "end", "seed", "budget_h", "budget_reached", "chunks", "elapsed_s", "last_chunk_s",
            "num_designs", "budget", "mode", "boltzgen", "layout", "hotspots", "max_traj", "num_accepted"]


def sanitize_text(s: str) -> str:
    for rx, rep in SUBS:
        s = rx.sub(rep, s)
    return s


def run_txt(meta: str) -> str:
    vals = {}
    for k, v in re.findall(r"(\w+)=(\S+)", meta):
        vals.setdefault(k, v)
    return sanitize_text("".join(f"{k}={vals[k]}\n" for k in RUN_KEYS if k in vals))


def copy_text(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(sanitize_text(src.read_text(errors="replace")))


def copy_gz_text(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(dst, "wb", compresslevel=9, mtime=0) as f:      # mtime=0: same input -> same bytes
        f.write(sanitize_text(src.read_text(errors="replace")).encode())


def build_run(d: Path, r: Path):
    for name in RUN_TOP:
        if (d / name).exists():
            copy_text(d / name, r / name)
    copy_gz_text(d / "gpu.csv", r / "gpu.csv.gz")
    (r / "run.txt").write_text(run_txt((d / "meta.txt").read_text(errors="replace")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="*_b8h_s*", help="glob of run directories under logs/")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    out = ROOT / a.out
    if out.exists():
        shutil.rmtree(out)
    runs = sorted(d for d in (ROOT / "logs").glob(a.runs) if d.is_dir())
    for d in runs:
        assert (d / "designs.tsv").exists(), f"{d}: run scripts/bench/collect_designs.py first"
        build_run(d, out / d.name)
    n = sum(1 for p in out.rglob("*") if p.is_file())
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{out.relative_to(ROOT)}/: {len(runs)} runs, {n} files, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
