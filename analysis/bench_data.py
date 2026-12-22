"""Load benchmark runs from logs/<run_id>/ into tables for analysis/benchmark_report.ipynb.

Every run directory holds run.txt (results/; meta.txt in a rerun's logs/), timing.tsv, gpu.csv and, for design tools,
events.tsv (scripts/bench/events.py). This module turns them into:

    runs_table(runs)       one row per run: tool, seed, wall time, GPU-hours, attempts / generated / accepted, VRAM, util
    stages_table(runs)     one row per run x stage (chunk prefixes c000_ ... merged), wall seconds
    cumulative(runs)       one row per finished unit: cumulative GPU-hours vs cumulative attempts/generated/accepted

GPU-hours = wall-clock hours of the job on its one exclusive GPU, from bench_init (job start, includes model loading
and compilation) to the end of each unit. Nothing is subtracted (docs/protocol.md §4).
"""
from __future__ import annotations

import csv
import re
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
# per-run result directories: $BENCH_RESULTS, else results/ (public repository), else logs/ (where the run scripts write)
LOGS = Path(os.environ.get("BENCH_RESULTS") or (ROOT / "results" if (ROOT / "results").is_dir() else ROOT / "logs"))

TOOLS = {"mber": "mBER", "rfab": "RFantibody", "bg": "BoltzGen"}
SKIP = {"original_mber_run_2026-03-26"}


@dataclass
class Run:
    run_id: str
    tool: str
    meta: dict
    timing: pd.DataFrame
    gpu: pd.DataFrame
    events: pd.DataFrame
    start_epoch: float
    end_epoch: float
    approx: bool = False          # True if unit times were reconstructed rather than measured
    notes: list = field(default_factory=list)


def _tool_of(run_id: str) -> str:
    return next((name for pre, name in TOOLS.items() if run_id.startswith(pre)), "other")


def _meta(path: Path) -> dict:
    meta = {}
    if not path.exists():
        return meta
    for line in path.read_text(errors="replace").splitlines():
        for k, v in re.findall(r"(\w+)=(\S+)", line):
            meta.setdefault(k, v)
    return meta


def _gpu(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame(columns=["t_epoch", "mem_mib", "util_pct"])
    g = pd.read_csv(path, skipinitialspace=True)
    g.columns = ["timestamp", "mem_mib", "util_pct"]
    # nvidia-smi writes naive local time; .timestamp() reads naive as UTC, load_run() corrects by the job's UTC offset
    g["t_epoch"] = pd.to_datetime(g["timestamp"], format="%Y/%m/%d %H:%M:%S.%f").map(pd.Timestamp.timestamp)
    return g


def load_run(run_dir: Path) -> Run | None:
    run_dir = Path(run_dir)
    if not (run_dir / "timing.tsv").exists():
        return None
    timing = pd.read_csv(run_dir / "timing.tsv", sep="\t")
    if timing.empty:
        return None
    meta = _meta(run_dir / "run.txt") or _meta(run_dir / "meta.txt")   # results/: run.txt; a rerun's logs/: meta.txt
    start = pd.Timestamp(meta["start"]).timestamp() if "start" in meta else timing["start_epoch"].min()
    end = pd.Timestamp(meta["end"]).timestamp() if "end" in meta else timing["end_epoch"].max()
    ev_path = run_dir / "events.tsv"
    events = pd.read_csv(ev_path, sep="\t") if ev_path.exists() else pd.DataFrame()
    gpu = _gpu(run_dir / "gpu.csv" if (run_dir / "gpu.csv").exists() else run_dir / "gpu.csv.gz")   # results/: gzipped
    if "start" in meta and not gpu.empty:
        gpu["t_epoch"] -= pd.Timestamp(meta["start"]).utcoffset().total_seconds()
    run = Run(run_dir.name, _tool_of(run_dir.name), meta, timing, gpu, events, start, end)
    if events.empty and run.tool == "mBER" and (run_dir / "per_trajectory.tsv").exists():
        out = ROOT / "outputs" / run.run_id
        res = subprocess.run([sys.executable, str(ROOT / "scripts/bench/events.py"), "mber", str(out),
                              str(run_dir / "per_trajectory.tsv")], capture_output=True, text=True)
        rows = [l.split("\t") for l in res.stdout.splitlines() if l]
        run.events = pd.DataFrame(rows, columns=["t_epoch", "unit", "attempts", "generated", "accepted"])
        run.notes.append("events rebuilt from output file times")
    if not run.events.empty:
        run.events = run.events.astype({"t_epoch": float, "attempts": int, "generated": int, "accepted": int})
    return run


def load_original_mber() -> Run:
    """The manuscript's mBER run (2026-03-26, L40S, 100 accepted, 11:20:08). No timestamps survived the copy, so the
    end time of each trajectory is rebuilt from the per-step durations in its log, scaled so that the last
    trajectory ends at the measured total. Flagged approx=True; label it as reconstructed in any figure."""
    d = LOGS / "original_mber_run_2026-03-26"
    acc_dir = d / "output/vhh_pdl1_A56_backup" if (d / "output/vhh_pdl1_A56_backup").is_dir() else d  # results/: accepted.csv in d
    res = subprocess.run([sys.executable, str(ROOT / "scripts/bench/parse_mber_log.py"), str(d / "mber_logs.txt"),
                          str(acc_dir)], capture_output=True, text=True, check=True)
    pt = pd.read_csv(pd.io.common.StringIO(res.stdout), sep="\t")
    total = 11 * 3600 + 20 * 60 + 7.97          # "mber-vhh --settings ... 11:20:07.97 total" (time.txt / mber_elapsed.txt)
    dur = pt[["precompile_s", "design_s", "eval_s"]].fillna(0).sum(axis=1)
    t_end = dur.cumsum() * (total / dur.sum())
    ev = pd.DataFrame({"t_epoch": t_end, "unit": [f"traj{i:04d}" for i in pt["traj_index"]], "attempts": 1,
                       "generated": pt["n_seqs_evaluated"], "accepted": pt["n_accepted"]})
    r = Run("mber_original_2026-03-26", "mBER", {"seed": "unseeded", "gpu": "L40S"}, pd.DataFrame(),
            pd.DataFrame(), ev, 0.0, total, approx=True,
            notes=[f"scale factor measured/sum-of-steps = {total / dur.sum():.3f}"])
    return r


def discover(include_original: bool = True, pattern: str = "*") -> list[Run]:
    runs = []
    for d in sorted(LOGS.glob(pattern)):
        if d.is_dir() and d.name not in SKIP:
            r = load_run(d)
            if r is not None:
                runs.append(r)
    if include_original:
        runs.append(load_original_mber())
    return runs


def runs_table(runs: list[Run]) -> pd.DataFrame:
    rows = []
    for r in runs:
        ev = r.events
        att, gen, acc = (int(ev[c].sum()) if not ev.empty else 0 for c in ("attempts", "generated", "accepted"))
        wall = r.end_epoch - r.start_epoch
        rows.append({
            "run_id": r.run_id, "tool": r.tool, "seed": r.meta.get("seed", ""),
            "wall_h": wall / 3600, "gpu_h": wall / 3600, "units": len(ev), "attempts": att, "generated": gen,
            "accepted": acc, "accept_frac": acc / gen if gen else float("nan"),
            "gpu_h_per_accepted": wall / 3600 / acc if acc else float("nan"),
            "s_per_generated": wall / gen if gen else float("nan"),
            "peak_vram_gib": r.gpu["mem_mib"].max() / 1024 if not r.gpu.empty else float("nan"),
            "mean_util_pct": r.gpu["util_pct"].mean() if not r.gpu.empty else float("nan"),
            "budget_h": r.meta.get("budget_h", "none"), "budget_reached": r.meta.get("budget_reached", ""),
            "approx": r.approx,
        })
    return pd.DataFrame(rows)


def budget_table(runs: list[Run]) -> pd.DataFrame:
    """Budget accounting per run: how the job's wall time splits into finished units and the tail after the last one.

    tail_h = job time after the last finished unit: for mBER (killed at the budget) the unfinished trajectory, lost.
    unused_budget_h = budget minus job wall time: for chunked tools (BoltzGen, RFantibody), which stop before a chunk
    that would not fit, the part of the budget not used (the GPU is released).
    """
    rows = []
    for r in runs:
        ev = r.events.sort_values("t_epoch") if not r.events.empty else r.events
        wall = r.end_epoch - r.start_epoch
        last = (ev["t_epoch"].iat[-1] - r.start_epoch) if len(ev) else 0.0
        durs = ev["t_epoch"].diff().fillna(ev["t_epoch"].iat[0] - r.start_epoch) if len(ev) else pd.Series(dtype=float)
        rows.append({
            "run_id": r.run_id, "tool": r.tool, "budget_h": r.meta.get("budget_h", "none"),
            "wall_h": wall / 3600, "last_unit_end_h": last / 3600, "tail_h": (wall - last) / 3600,
            "unused_budget_h": (float(r.meta["budget_h"]) - wall / 3600) if r.meta.get("budget_h", "none") != "none"
            else float("nan"),
            "units": len(ev), "unit_min_mean": durs.mean() / 60 if len(durs) else float("nan"),
            "unit_min_first": durs.iat[0] / 60 if len(durs) else float("nan"),
            "unit_min_rest": durs.iloc[1:].mean() / 60 if len(durs) > 1 else float("nan"),
            "accepted": int(ev["accepted"].sum()) if len(ev) else 0,
            "accepted_per_unit": ev["accepted"].mean() if len(ev) else float("nan"),
            "approx": r.approx,
        })
    return pd.DataFrame(rows)


def stages_table(runs: list[Run]) -> pd.DataFrame:
    rows = []
    for r in runs:
        if r.timing.empty:
            continue
        t = r.timing.copy()
        t["stage"] = t["stage"].str.replace(r"^c\d{3}_", "", regex=True)
        g = t.groupby("stage", sort=False)["wall_s"].sum()
        overhead = (r.end_epoch - r.start_epoch) - g.sum()   # job time outside timed stages (setup, filters, I/O)
        for stage, s in g.items():
            rows.append({"run_id": r.run_id, "tool": r.tool, "stage": stage, "wall_s": s})
        rows.append({"run_id": r.run_id, "tool": r.tool, "stage": "outside stages", "wall_s": max(overhead, 0)})
    return pd.DataFrame(rows)


def cumulative(runs: list[Run]) -> pd.DataFrame:
    parts = []
    for r in runs:
        if r.events.empty:
            continue
        e = r.events.sort_values("t_epoch").copy()
        e["gpu_h"] = (e["t_epoch"] - r.start_epoch) / 3600
        for c in ("attempts", "generated", "accepted"):
            e[f"cum_{c}"] = e[c].cumsum()
        # anchor every curve at (0, 0): the job start
        zero = pd.DataFrame([{"gpu_h": 0.0, "cum_attempts": 0, "cum_generated": 0, "cum_accepted": 0}])
        e = pd.concat([zero, e], ignore_index=True)
        e["run_id"], e["tool"], e["seed"], e["approx"] = r.run_id, r.tool, r.meta.get("seed", ""), r.approx
        parts.append(e)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def time_to_k(cum: pd.DataFrame, k: int, col: str = "cum_accepted") -> pd.DataFrame:
    """GPU-hours at which each run reached k (NaN if it never did within its budget)."""
    out = []
    for rid, g in cum.groupby("run_id", sort=False):
        hit = g[g[col] >= k]
        out.append({"run_id": rid, "tool": g["tool"].iat[0], f"gpu_h_to_{k}": hit["gpu_h"].min() if len(hit) else float("nan")})
    return pd.DataFrame(out)
