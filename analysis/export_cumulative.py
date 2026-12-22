"""Cumulative designs over GPU-hours of the nine production runs, for Figure S2 of the manuscript.

    uv run --project analysis python analysis/export_cumulative.py [OUT.csv]     # default: analysis/figures/cumulative_designs.csv

One row per finished unit of work (mBER trajectory, BoltzGen or RFantibody chunk), plus a (0, 0) row at job start:
GPU-hours from job start when the unit finished, and the run's cumulative generated and filter-passing designs.
Same data as the "Cumulative designs vs GPU-hours" plot of benchmark_report.ipynb (bench_data.cumulative()).
Reads results/ (or $BENCH_RESULTS), like bench_data.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import bench_data as b

OUT = Path(__file__).parent / "figures" / "cumulative_designs.csv"
COLS = ["run_id", "tool", "seed", "gpu_h", "cum_generated", "cum_accepted"]


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    runs = b.discover(include_original=False, pattern="*_b8h_*")
    cum = b.cumulative(runs)
    cum["seed"] = cum.run_id.str.rsplit("_s", n=1).str[1].astype(int)
    cum = cum[COLS].astype({"cum_generated": int, "cum_accepted": int})
    out.parent.mkdir(parents=True, exist_ok=True)
    cum.to_csv(out, index=False, float_format="%.5f")
    last = cum.groupby(["tool", "run_id"]).last()[["gpu_h", "cum_generated", "cum_accepted"]]
    print(f"{len(cum)} rows -> {out}\n{last.round(3)}")


if __name__ == "__main__":
    main()
